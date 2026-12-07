"""Publish Elden Ring + Black Myth Wukong + Naruto news with fresh images."""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.media.image_reuse import count_prior_posts  # noqa: E402

STEPS: list[tuple[str, list[str], str]] = [
    (
        "Elden Ring spotlight",
        [sys.executable, "scripts/publish_gaming_spotlight.py", "--slug", "elden_ring"],
        "gaming:elden_ring",
    ),
    (
        "Black Myth Wukong spotlight",
        [sys.executable, "scripts/publish_gaming_spotlight.py", "--slug", "black_myth_wukong"],
        "gaming:black_myth_wukong",
    ),
    (
        "Naruto news — 20th anniversary specials",
        [sys.executable, "scripts/publish_naruto_news.py"],
        "news:naruto_20th",
    ),
]


def main() -> int:
    parser = argparse.ArgumentParser(description="Elden Ring + Wukong + Naruto batch")
    parser.add_argument("--delay", type=int, default=120, help="Seconds between posts")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    ok = 0
    for label, cmd, batch_key in STEPS:
        prior = count_prior_posts(batch_key)
        print(f"\n{'=' * 60}")
        print(f"▶ {label}")
        print(f"  batch_key={batch_key}  prior_posts={prior}")
        print(f"  {datetime.now(timezone.utc).strftime('%H:%M:%S')} UTC")
        print("=" * 60)

        run_cmd = cmd + (["--dry-run"] if args.dry_run else [])
        result = subprocess.run(run_cmd, cwd=ROOT)
        if result.returncode != 0:
            print(f"✗ Failed: {label}")
            return 1
        ok += 1
        print(f"✓ Done: {label}")

        if ok < len(STEPS) and not args.dry_run:
            print(f"Waiting {args.delay}s before next post…")
            time.sleep(args.delay)

    print(f"\nBatch complete — {ok}/{len(STEPS)} published.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
