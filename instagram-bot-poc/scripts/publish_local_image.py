"""Publish a local image file to Instagram (uploads via imgbb)."""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.client import InstagramAPIError, InstagramPublisher  # noqa: E402
from src.config import Settings  # noqa: E402
from src.media.hosting import upload_to_imgbb  # noqa: E402
from src.publish_pipeline import PublishMeta, SpoilerBlockedError, publish_with_guards  # noqa: E402


def load_image_bytes(path: Path) -> bytes:
    if path.suffix.lower() in {".jpg", ".jpeg"}:
        return path.read_bytes()
    img = Image.open(path).convert("RGB")
    from io import BytesIO

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish a local image to Instagram")
    parser.add_argument("image", type=Path, help="Path to image file")
    parser.add_argument("--caption", required=True, help="Post caption")
    parser.add_argument("--title", default="", help="Short title for post log")
    parser.add_argument("--force-spoilers", action="store_true", help="Publish even if spoiler check is HIGH")
    args = parser.parse_args()

    if not args.image.exists():
        print(f"ERROR: not found: {args.image}")
        return 1

    settings = Settings.from_env()
    if not settings.has_imgbb:
        print("ERROR: IMGBB_API_KEY required in .env to host custom images.")
        print("Get a free key at https://api.imgbb.com/ (works on your network).")
        return 1

    image_bytes = load_image_bytes(args.image)
    image_url = upload_to_imgbb(image_bytes, api_key=settings.imgbb_api_key, name=args.image.stem)
    logging.info("Hosted at %s", image_url)

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    try:
        result = publish_with_guards(
            publisher,
            caption=args.caption,
            image_url=image_url,
            meta=PublishMeta(
                post_type="local_image",
                title=args.title or args.image.stem,
                local_image=str(args.image),
            ),
            force_spoilers=args.force_spoilers,
        )
    except SpoilerBlockedError as exc:
        print(f"Blocked: {exc}")
        return 1
    except (InstagramAPIError, TimeoutError) as exc:
        print(f"Publish failed: {exc}")
        return 1

    print(f"Published! media_id={result.media_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
