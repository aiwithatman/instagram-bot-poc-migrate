"""Today's mixed batch: anime reels + gaming posts at fixed intervals.

Checks recently-used keys before posting to avoid repeats.
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.growth.duplicate_check import recently_used_keys  # noqa: E402

REEL_PRESETS: list[tuple[str, list[str], str]] = [
    ("🎬 Reel — JJK hype (AniList B-roll + music)", ["scripts/publish_reel.py", "--preset", "jjk"], "reel:jjk"),
    ("🎬 Reel — Dandadan breakout energy", ["scripts/publish_reel.py", "--preset", "dandadan"], "reel:dandadan"),
    ("🎬 Reel — Elbaph spoiler (top reach format)", ["scripts/publish_reel.py", "--preset", "elbaph"], "reel:elbaph"),
    ("🎬 Reel — Boruto underrated take", ["scripts/publish_reel.py", "--preset", "boruto"], "reel:boruto"),
]

FEED_PLAN: list[tuple[str, list[str], str]] = [
    ("⚔️ Feed — Elden Ring spotlight", ["scripts/publish_gaming_spotlight.py", "--slug", "elden_ring"], "gaming:elden_ring"),
    ("🐵 Feed — Black Myth: Wukong spotlight", ["scripts/publish_gaming_spotlight.py", "--slug", "black_myth_wukong"], "gaming:black_myth_wukong"),
    ("🔥 Feed — Frieren trending spotlight", ["scripts/publish_trending.py", "--only", "4"], "trending:4"),
    ("🔥 Feed — JJK trending card", ["scripts/publish_trending.py", "--only", "1"], "trending:1"),
]


def _run(cmd: list[str], *, label: str) -> bool:
    print(f"\n{'=' * 60}\n▶ {label}\n   {datetime.now(timezone.utc).strftime('%H:%M:%S')} UTC\n{'=' * 60}")
    result = subprocess.run(cmd, cwd=ROOT)
    if result.returncode != 0:
        print(f"✗ Failed: {label}")
        return False
    print(f"✓ Done: {label}")
    return True


def _build_plan(dry: list[str]) -> list[tuple[str, list[str]]]:
    """Build plan, skipping presets on cooldown to avoid repeats."""
    used = recently_used_keys(hours=96)
    plan: list[tuple[str, list[str]]] = []
    for label, cmd_base, key in REEL_PRESETS + FEED_PLAN:
        if key in used:
            print(f"⏭ Skipping {label} — already posted (key={key} in cooldown)")
            continue
        plan.append((label, cmd_base + dry))
    return plan


def main() -> int:
    parser = argparse.ArgumentParser(description="Anime + gaming batch with intervals")
    parser.add_argument("--delay", type=int, default=300, help="Seconds between posts (default 5 min)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    py = sys.executable
    dry = ["--dry-run"] if args.dry_run else []

    plan = _build_plan(dry)

    if not plan:
        print("\nAll items on cooldown — nothing to post today.")
        return 0

    print(f"\n📅 TODAY'S BATCH — {len(plan)} posts/reels (others on cooldown)")
    print(f"   Interval: {args.delay}s ({args.delay // 60} min) between each")
    est_min = (len(plan) - 1) * args.delay // 60
    print(f"   Est. runtime: ~{est_min} min (+ publish time)\n")

    ok = 0
    for i, (label, cmd) in enumerate(plan):
        cmd_with_py = [py] + cmd if cmd[0].endswith(".py") else cmd
        if _run(cmd_with_py, label=label):
            ok += 1
        elif not args.dry_run:
            print("Stopping batch after failure.")
            break
        if i < len(plan) - 1:
            if args.dry_run:
                print(f"(dry-run — skipping {args.delay}s wait)")
            else:
                print(f"\n⏳ Waiting {args.delay}s ({args.delay // 60} min) before next post…")
                time.sleep(args.delay)

    print(f"\nBatch complete: {ok}/{len(plan)} succeeded.")
    return 0 if ok == len(plan) else 1


if __name__ == "__main__":
    raise SystemExit(main())
