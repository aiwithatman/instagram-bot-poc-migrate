"""Publish with spoiler checks + post history logging."""

from __future__ import annotations

import logging
import os
from dataclasses import dataclass

from src.client import InstagramPublisher, PublishResult
from src.content.spoiler_check import (
    SpoilerLevel,
    SpoilerReport,
    analyze_spoilers,
    apply_spoiler_label,
    format_report,
)
from src.growth.duplicate_check import DuplicateContentError, assert_fresh_content
from src.media.image_reuse import record_used_images
from src.post_log import PostLog, PostRecord
from src.reel_log import log_reel as log_reel_to_file

logger = logging.getLogger(__name__)


class DuplicateBlockedError(Exception):
    """Raised when duplicate checker finds this content already posted."""

    def __init__(self, message: str):
        super().__init__(message)


class SpoilerBlockedError(Exception):
    """Raised when spoiler score is too high and --force-spoilers was not used."""

    def __init__(self, report_text: str):
        super().__init__(report_text)
        self.report_text = report_text


@dataclass(frozen=True)
class PublishMeta:
    """Metadata for a publish operation."""

    post_type: str = "custom"
    title: str = ""
    local_image: str = ""
    source_link: str = ""
    hero_source: str = ""
    hero_label: str = ""
    batch_key: str = ""
    image_ids: tuple[str, ...] = ()
    slug: str = ""
    anime: str = ""


def _spoiler_checks_enabled() -> bool:
    return os.getenv("SPOILER_CHECK_ENABLED", "true").strip().lower() in {"1", "true", "yes"}


def prepare_caption(
    caption: str,
    *,
    title: str = "",
    force_spoilers: bool = False,
) -> tuple[str, SpoilerReport]:
    """Check caption for spoiler risk and apply label if needed.

    Args:
        caption: Post caption.
        title: Post title for context.
        force_spoilers: Skip spoiler blocking.

    Returns:
        Tuple of (final_caption, spoiler_report).
    """
    if not _spoiler_checks_enabled():
        return caption, SpoilerReport(level=SpoilerLevel.NONE, score=0)

    report = analyze_spoilers(caption, title=title)
    print(format_report(report))

    if report.blocks_publish and not force_spoilers:
        raise SpoilerBlockedError(
            f"{format_report(report)}\n\nPublish blocked. "
            "Review caption, add ⚠️ SPOILERS if intentional, or pass --force-spoilers."
        )

    final_caption = apply_spoiler_label(caption, report)
    if final_caption != caption:
        logger.info("Spoiler label added to caption")
    return final_caption, report


def publish_with_guards(
    publisher: InstagramPublisher,
    *,
    caption: str,
    image_url: str | None = None,
    video_url: str | None = None,
    video_bytes: bytes | None = None,
    media_type: str = "IMAGE",
    meta: PublishMeta | None = None,
    force_spoilers: bool = False,
    force_duplicate: bool = False,
    post_log: PostLog | None = None,
    audio_configuration: dict | None = None,
) -> PublishResult:
    """Publish content with spoiler checks, duplicate checks, and logging.

    Args:
        publisher: InstagramPublisher instance.
        caption: Post caption.
        image_url: Public image URL.
        video_url: Public video URL.
        video_bytes: Raw video bytes.
        media_type: IMAGE, VIDEO, REELS, or STORIES.
        meta: Publish metadata.
        force_spoilers: Skip spoiler blocking.
        force_duplicate: Skip duplicate check.
        post_log: PostLog instance.
        audio_configuration: Audio config for reels.

    Returns:
        PublishResult with container and media IDs.
    """
    meta = meta or PublishMeta()
    final_caption, report = prepare_caption(
        caption, title=meta.title, force_spoilers=force_spoilers
    )

    try:
        assert_fresh_content(
            title=meta.title,
            caption=final_caption,
            batch_key=meta.batch_key,
            force=force_duplicate,
        )
    except DuplicateContentError as exc:
        raise DuplicateBlockedError(str(exc)) from exc

    result = publisher.publish_post(
        caption=final_caption,
        image_url=image_url,
        video_url=video_url,
        video_bytes=video_bytes,
        media_type=media_type,
        audio_configuration=audio_configuration,
    )

    log = post_log or PostLog()
    extra: dict = {}
    if meta.hero_source:
        extra["hero_source"] = meta.hero_source
    if meta.hero_label:
        extra["hero_label"] = meta.hero_label
    if meta.batch_key:
        extra["batch_key"] = meta.batch_key
    if meta.image_ids:
        extra["image_ids"] = list(meta.image_ids)

    if meta.image_ids:
        record_used_images(
            list(meta.image_ids),
            label=meta.hero_label or meta.title,
            batch_key=meta.batch_key,
            source=meta.hero_source,
        )

    log.append(
        PostRecord.now(
            media_id=result.media_id,
            container_id=result.container_id,
            post_type=meta.post_type,
            title=meta.title,
            caption=final_caption,
            image_url=image_url or video_url or "",
            spoiler_level=report.level.value,
            spoiler_score=report.score,
            local_image=meta.local_image,
            source_link=meta.source_link,
            **extra,
        )
    )
    logger.info("Logged post %s to %s", result.media_id, log.path)

    if media_type in ("REELS", "VIDEO") and meta.title:
        log_reel_to_file(
            media_id=result.media_id,
            slug=meta.slug or meta.batch_key,
            anime=meta.anime,
            title=meta.title,
            caption=final_caption,
            duration_s=0,  # unknown at publish time
            text_overlay=None,
        )

    return result
