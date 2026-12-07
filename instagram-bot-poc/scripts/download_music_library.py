"""Download royalty-free studio tracks into assets/music/ for local reel audio."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.media.mixkit_music import download_mixkit_mp3, load_catalog


def main() -> int:
    parser = argparse.ArgumentParser(description="Download Mixkit tracks to assets/music/")
    parser.add_argument("--per-tag", type=int, default=4, help="Tracks per mood folder")
    parser.add_argument("--tags", nargs="*", help="Only these tags (default: all in catalog)")
    args = parser.parse_args()

    catalog = load_catalog()
    tag_map = catalog.get("tags", {})
    tags = args.tags or sorted(tag_map.keys())

    assets = ROOT / "assets" / "music"
    assets.mkdir(parents=True, exist_ok=True)
    downloaded = 0
    seen_ids: set[str] = set()

    for tag in tags:
        ids = tag_map.get(tag, [])[: args.per_tag]
        tag_dir = assets / tag
        tag_dir.mkdir(parents=True, exist_ok=True)
        for track_id in ids:
            if track_id in seen_ids:
                continue
            seen_ids.add(track_id)
            dest = tag_dir / f"mixkit_{track_id}.mp3"
            if dest.is_file() and dest.stat().st_size > 10_000:
                print(f"  skip {tag}/mixkit_{track_id}.mp3 (exists)")
                continue
            try:
                path = download_mixkit_mp3(track_id, cache_dir=tag_dir)
                # download_mixkit_mp3 names mixkit_{id}.mp3 in cache_dir — good
                print(f"  ✓ {path.relative_to(ROOT)} ({path.stat().st_size // 1024} KB)")
                downloaded += 1
            except Exception as exc:
                print(f"  ✗ {tag}/{track_id}: {exc}")

    manifest = {
        "source": catalog.get("source", "mixkit.co"),
        "license": catalog.get("license", ""),
        "track_count": sum(1 for _ in assets.rglob("*.mp3")),
        "tags": tags,
    }
    (assets / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"\nDone — downloaded {downloaded} new tracks. Library: {manifest['track_count']} total.")
    print(f"Folder: {assets}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
