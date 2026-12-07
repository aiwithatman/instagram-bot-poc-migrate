"""Block republishing content that already exists locally or on Instagram."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone

from src.growth.analytics import fetch_media_insights, load_post_history


class DuplicateContentError(Exception):
    """Raised when this title/topic was already posted recently."""

    def __init__(self, message: str, *, match: DuplicateMatch):
        super().__init__(message)
        self.match = match


@dataclass(frozen=True)
class DuplicateMatch:
    source: str  # local | instagram
    media_id: str
    title: str
    published_at: str
    reason: str
    batch_key: str = ""


def _enabled() -> bool:
    return os.getenv("DUPLICATE_CHECK_ENABLED", "true").strip().lower() in {"1", "true", "yes"}


def normalize_text(text: str) -> str:
    """Normalize text for comparison by lowercasing and stripping punctuation.

    Args:
        text: Input text.

    Returns:
        Normalized text.
    """
    t = text.lower().strip()
    t = re.sub(r"[^\w\s]", " ", t)
    t = re.sub(r"\s+", " ", t)
    return t


def headline_from_caption(caption: str) -> str:
    """Extract the first non-empty, non-hashtag line as the headline.

    Args:
        caption: The full caption.

    Returns:
        The headline text.
    """
    for line in caption.splitlines():
        line = line.strip()
        if line and not line.startswith("#") and not line.startswith("—"):
            return line
    return ""


def caption_signature(caption: str, *, max_len: int = 80) -> str:
    """Stable fingerprint from the opening hook line."""
    head = headline_from_caption(caption)
    return normalize_text(head)[:max_len]


def title_signature(title: str) -> str:
    """Return a normalized fingerprint for a title.

    Args:
        title: The title.

    Returns:
        Normalized title string.
    """
    return normalize_text(title)


# Maps title hints → canonical batch_key (mirrors smart_batch BATCH_POOL)
_HINT_TO_KEY: list[tuple[str, str]] = [
    ("elbaph", "reel:elbaph"),
    ("giant kingdom", "reel:elbaph"),
    ("brook", "reel:brook"),
    ("rumbar", "reel:brook"),
    ("jujutsu", "reel:jjk"),
    ("jjk", "reel:jjk"),
    ("gojo", "reel:jjk"),
    ("sukuna", "reel:jjk"),
    ("dandadan", "reel:dandadan"),
    ("boruto", "reel:boruto"),
    ("kaiju", "reel:kaiju"),
    ("frieren", "reel:frieren"),
    ("big 3", "reel:big3"),
    ("genjutsu", "feed:genjutsu"),
    ("lee", "feed:debate"),
    ("gaara", "feed:debate"),
    ("debate", "feed:debate"),
    ("elden ring", "gaming:elden_ring"),
    ("wukong", "gaming:black_myth_wukong"),
    ("black myth", "gaming:black_myth_wukong"),
    ("god of war", "gaming:god_of_war_laufey"),
    ("laufey", "gaming:god_of_war_laufey"),
    ("assassins creed", "gaming:assassins_creed_shadows"),
    ("ac shadows", "gaming:assassins_creed_shadows"),
    ("clair obscur", "gaming:clair_obscur"),
    ("expedition 33", "gaming:clair_obscur"),
    ("trending #1", "feed:trending_jjk"),
    ("trending 1", "feed:trending_jjk"),
    ("trending #3", "feed:trending_op"),
    ("trending 3", "feed:trending_op"),
]


def canonical_batch_key(*, title: str = "", batch_key: str = "", post_type: str = "") -> str:
    """Resolve explicit batch_key or infer a stable pool key from title."""
    if batch_key:
        return batch_key.strip()
    t = (title or "").lower()
    for hint, key in _HINT_TO_KEY:
        if hint in t:
            return key
    if post_type == "reel" and "—" in (title or ""):
        return f"reel:{normalize_text(title.split('—')[0])}"
    if title:
        return f"{post_type or 'post'}:{normalize_text(title)}"
    return ""


def _history_batch_key(hist: dict) -> str:
    extra = hist.get("extra") or {}
    return canonical_batch_key(
        title=hist.get("title", ""),
        batch_key=str(extra.get("batch_key") or ""),
        post_type=hist.get("post_type", ""),
    )


def recently_used_keys(*, hours: int = 96) -> set[str]:
    """Return batch keys used within the given window.

    Args:
        hours: Lookback window in hours.

    Returns:
        Set of used batch keys.
    """
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    used: set[str] = set()
    for hist in load_post_history():
        try:
            ts = datetime.fromisoformat(hist.get("published_at", ""))
        except ValueError:
            continue
        if ts < cutoff:
            continue
        key = _history_batch_key(hist)
        if key:
            used.add(key)
    return used


def _match_local(
    *,
    title: str,
    caption: str,
    batch_key: str,
    cooldown_hours: int,
) -> DuplicateMatch | None:
    cutoff = datetime.now(timezone.utc) - timedelta(hours=cooldown_hours)
    title_sig = title_signature(title)
    cap_sig = caption_signature(caption)

    for hist in load_post_history():
        try:
            ts = datetime.fromisoformat(hist.get("published_at", ""))
        except ValueError:
            continue
        if ts < cutoff:
            continue

        hist_key = _history_batch_key(hist)
        target_key = canonical_batch_key(title=title, batch_key=batch_key)
        if target_key and hist_key == target_key:
            return DuplicateMatch(
                source="local",
                media_id=str(hist.get("media_id", "")),
                title=hist.get("title", ""),
                published_at=hist.get("published_at", ""),
                reason=f"same batch_key '{target_key}'",
                batch_key=hist_key,
            )

        hist_title_sig = title_signature(hist.get("title", ""))
        if title_sig and hist_title_sig and title_sig == hist_title_sig:
            return DuplicateMatch(
                source="local",
                media_id=str(hist.get("media_id", "")),
                title=hist.get("title", ""),
                published_at=hist.get("published_at", ""),
                reason="same title",
                batch_key=hist_key,
            )

        hist_cap = caption_signature(hist.get("caption", ""))
        if cap_sig and hist_cap and cap_sig == hist_cap:
            return DuplicateMatch(
                source="local",
                media_id=str(hist.get("media_id", "")),
                title=hist.get("title", ""),
                published_at=hist.get("published_at", ""),
                reason="same caption hook",
                batch_key=hist_key,
            )

    return None


def _match_instagram(
    *,
    title: str,
    caption: str,
    batch_key: str,
    limit: int = 40,
) -> DuplicateMatch | None:
    title_sig = title_signature(title)
    cap_sig = caption_signature(caption)

    try:
        rows = fetch_media_insights(limit=limit)
    except Exception:
        return None

    for row in rows:
        ig_caption = row.get("caption", "")
        ig_cap_sig = caption_signature(ig_caption)
        ig_title_guess = headline_from_caption(ig_caption)
        ig_title_sig = title_signature(ig_title_guess)

        if cap_sig and ig_cap_sig and cap_sig == ig_cap_sig:
            return DuplicateMatch(
                source="instagram",
                media_id=row["id"],
                title=ig_title_guess,
                published_at="",
                reason="caption hook already on profile",
                batch_key=batch_key,
            )

        if title_sig and ig_title_sig and (
            title_sig == ig_title_sig
            or title_sig in ig_cap_sig
            or ig_title_sig in title_sig
        ):
            return DuplicateMatch(
                source="instagram",
                media_id=row["id"],
                title=ig_title_guess or row.get("caption", "")[:60],
                published_at="",
                reason="title/topic already on profile",
                batch_key=batch_key,
            )

    return None


def find_duplicate(
    *,
    title: str,
    caption: str,
    batch_key: str = "",
    cooldown_hours: int = 96,
    check_instagram: bool = True,
) -> DuplicateMatch | None:
    local = _match_local(
        title=title,
        caption=caption,
        batch_key=batch_key,
        cooldown_hours=cooldown_hours,
    )
    if local:
        return local
    if check_instagram:
        return _match_instagram(title=title, caption=caption, batch_key=batch_key)
    return None


def assert_fresh_content(
    *,
    title: str,
    caption: str,
    batch_key: str = "",
    cooldown_hours: int | None = None,
    check_instagram: bool = True,
    force: bool = False,
) -> None:
    if force or not _enabled():
        return

    hours = cooldown_hours or int(os.getenv("DUPLICATE_COOLDOWN_HOURS", "96"))
    match = find_duplicate(
        title=title,
        caption=caption,
        batch_key=batch_key,
        cooldown_hours=hours,
        check_instagram=check_instagram,
    )
    if match:
        raise DuplicateContentError(
            f"Duplicate blocked ({match.source}): {match.reason}\n"
            f"  Existing: {match.title}\n"
            f"  media_id={match.media_id}  published={match.published_at or 'on profile'}\n"
            f"  batch_key={match.batch_key or batch_key}",
            match=match,
        )


def format_audit_report(
    *,
    title: str,
    caption: str,
    batch_key: str = "",
    cooldown_hours: int = 96,
) -> str:
    match = find_duplicate(
        title=title,
        caption=caption,
        batch_key=batch_key,
        cooldown_hours=cooldown_hours,
        check_instagram=True,
    )
    if match:
        return (
            f"❌ DUPLICATE — would block publish\n"
            f"   Reason: {match.reason} ({match.source})\n"
            f"   Existing: {match.title}\n"
            f"   media_id: {match.media_id}"
        )
    return f"✅ FRESH — '{title or batch_key}' not found in last {cooldown_hours}h (local) or on recent profile"
