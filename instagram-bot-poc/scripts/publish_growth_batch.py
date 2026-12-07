"""Analytics-driven growth batch: reels + feed posts + stories."""

from __future__ import annotations

import argparse
import logging
import os
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

load_dotenv(ROOT / ".env")


def _run(cmd: list[str], *, label: str) -> bool:
    print(f"\n{'=' * 60}\n▶ {label}\n{'=' * 60}")
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        print(f"✗ Failed: {label}")
        return False
    print(f"✓ Done: {label}")
    return True


def _print_analytics() -> None:
    subprocess.run([sys.executable, str(ROOT / "scripts" / "account_analytics.py")], cwd=ROOT, check=False)


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
    parser = argparse.ArgumentParser(description="Publish traction batch from analytics")
    parser.add_argument("--delay", type=int, default=50, help="Seconds between publishes")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--skip-analytics", action="store_true")
    args = parser.parse_args()

    py = sys.executable
    dry = ["--dry-run"] if args.dry_run else []

    print("\n📊 GROWTH STRATEGY (from account analytics)")
    print("  • One Piece rare spoilers → highest reach (Elbaph reel: 55)")
    print("  • Video reels (B-roll + card) outperform static image reels")
    print("  • Trending shonen (JJK, Dandadan) for discovery hashtags")
    print("  • Stories with music teasers drive profile visits")
    print("  • Music: royalty-free epic/emotional tracks (anime vibe, not copyrighted OP/ED)\n")

    if not args.skip_analytics:
        try:
            _print_analytics()
        except Exception as exc:
            print(f"(Analytics skipped: {exc})")

    plan: list[tuple[str, list[str]]] = [
        ("Video reel — Elbaph spoiler + epic B-roll", [py, "scripts/publish_reel.py", "--preset", "elbaph", *dry]),
        ("Video reel — Brook rare spoiler + emotional music", [py, "scripts/publish_reel.py", "--preset", "brook", *dry]),
        ("Video reel — JJK hype + neon city B-roll", [py, "scripts/publish_reel.py", "--preset", "jjk", *dry]),
        ("Feed — One Piece trending debate", [py, "scripts/publish_trending.py", "--only", "3", *dry]),
        ("Feed — Dandadan trending", [py, "scripts/publish_trending.py", "--only", "5", *dry]),
        ("Story — OP spoiler teaser + music", [py, "scripts/publish_story.py", "--preset", "spoiler_teaser", "--with-music", *dry]),
        ("Story — JJK hype + music", [py, "scripts/publish_story.py", "--preset", "jjk_hype", "--with-music", *dry]),
    ]

    ok = 0
    for i, (label, cmd) in enumerate(plan):
        if _run(cmd, label=label):
            ok += 1
        elif not args.dry_run:
            print("Stopping batch after failure.")
            break
        if not args.dry_run and i < len(plan) - 1:
            print(f"Waiting {args.delay}s before next publish…")
            time.sleep(args.delay)

    print(f"\nBatch complete: {ok}/{len(plan)} succeeded.")
    return 0 if ok == len(plan) else 1


if __name__ == "__main__":
    raise SystemExit(main())
