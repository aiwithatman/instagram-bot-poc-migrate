"""Publish a batch of B-roll video reels (analytics-driven presets)."""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    parser = argparse.ArgumentParser(description="Publish multiple video reels with B-roll")
    parser.add_argument("--delay", type=int, default=55, help="Seconds between publishes")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--presets",
        nargs="*",
        default=["elbaph", "jjk", "boruto", "dandadan", "brook"],
        help="Preset keys from publish_reel.py",
    )
    args = parser.parse_args()

    py = sys.executable
    dry = ["--dry-run"] if args.dry_run else []
    ok = 0

    print("\n🎬 VIDEO REEL BATCH — stock B-roll + news card + local music\n")
    for i, preset in enumerate(args.presets):
        label = f"Video reel — {preset}"
        print(f"\n{'=' * 60}\n▶ {label}\n{'=' * 60}")
        cmd = [
            py,
            str(ROOT / "scripts" / "publish_reel.py"),
            "--preset",
            preset,
            "--video-layout",
            "split",
            *dry,
        ]
        result = subprocess.run(cmd, cwd=ROOT)
        if result.returncode == 0:
            ok += 1
            print(f"✓ {label}")
        else:
            print(f"✗ Failed: {label}")
            if not args.dry_run:
                break
        if not args.dry_run and i < len(args.presets) - 1:
            print(f"Waiting {args.delay}s…")
            time.sleep(args.delay)

    print(f"\nDone: {ok}/{len(args.presets)} video reels.")
    return 0 if ok == len(args.presets) else 1


if __name__ == "__main__":
    raise SystemExit(main())
