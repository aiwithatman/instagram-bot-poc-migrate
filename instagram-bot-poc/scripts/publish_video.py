"""Publish a local MP4 as Instagram Reel or feed video."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.client import InstagramAPIError, InstagramPublisher  # noqa: E402
from src.config import Settings  # noqa: E402
from src.media.video_hosting import VideoHostingError, host_video_public  # noqa: E402
from src.publish_pipeline import PublishMeta, SpoilerBlockedError, publish_with_guards  # noqa: E402


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish local MP4 to Instagram")
    parser.add_argument("video", type=Path, help="Path to .mp4 file")
    parser.add_argument("--caption", required=True)
    parser.add_argument("--title", default="")
    parser.add_argument("--type", choices=["REELS", "VIDEO"], default="REELS")
    parser.add_argument("--video-url", help="Public HTTPS URL instead of resumable upload")
    parser.add_argument("--force-spoilers", action="store_true")
    args = parser.parse_args()

    if not args.video.exists():
        print(f"Not found: {args.video}")
        return 1

    video_bytes = args.video.read_bytes()
    print(f"Video: {args.video} ({len(video_bytes) // 1024} KB)")

    settings = Settings.from_env()
    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    try:
        if args.video_url:
            result = publish_with_guards(
                publisher,
                caption=args.caption,
                video_url=args.video_url,
                media_type=args.type,
                meta=PublishMeta(
                    post_type="video",
                    title=args.title or args.video.stem,
                    local_image=str(args.video),
                ),
                force_spoilers=args.force_spoilers,
            )
        else:
            with host_video_public(args.video, video_bytes=video_bytes) as video_url:
                print(f"Video URL: {video_url}")
                result = publish_with_guards(
                    publisher,
                    caption=args.caption,
                    video_url=video_url,
                    media_type=args.type,
                    meta=PublishMeta(
                        post_type="video",
                        title=args.title or args.video.stem,
                        local_image=str(args.video),
                    ),
                    force_spoilers=args.force_spoilers,
                )
    except SpoilerBlockedError as exc:
        print(exc)
        return 1
    except (InstagramAPIError, VideoHostingError, TimeoutError) as exc:
        print(f"Failed: {exc}")
        return 1

    print(f"Published! media_id={result.media_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
