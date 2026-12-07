"""New Big 3 batch — JJK, MHA, Dandadan video reels with full production."""
from __future__ import annotations

import argparse
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.growth.duplicate_check import recently_used_keys

NEW_BIG3: list[tuple[str, list[str], str]] = [
    ("JJK — Domain expansions & cursed energy", ["--preset", "jjk"], "reel:jjk"),
    ("MHA — Deku's journey Plus Ultra", ["--preset", "mha"], "reel:mha"),
    ("Dandadan — Breakout of 2026", ["--preset", "dandadan"], "reel:dandadan"),
]

BASE_FLAGS = [
    "--video-layout", "split",
    "--with-tts", "--tts-voice", "guy", "--tts-rate", "+30%",
    "--duration", "30",
]


def main() -> int:
    parser = argparse.ArgumentParser(description="New Big 3 batch: JJK, MHA, Dandadan")
    parser.add_argument("--delay", type=int, default=300, help="Seconds between posts (default 5 min)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args()

    py = sys.executable
    dry = ["--dry-run"] if args.dry_run else []
    used = recently_used_keys(hours=96)

    plan: list[tuple[str, list[str]]] = []
    for label, preset_args, key in NEW_BIG3:
        if key in used:
            print(f"Skipping {label} — cooldown (key={key})")
            continue
        cmd = [
            py,
            str(ROOT / "scripts" / "publish_reel.py"),
            *preset_args,
            *BASE_FLAGS,
            *dry,
        ]
        plan.append((label, cmd))

    if not plan:
        print("All Big 3 items on cooldown — nothing to post.")
        return 0

    print(f"\nNEW BIG 3 BATCH — {len(plan)} reels")
    for label, _ in plan:
        print(f"  {label}")

    ok = 0
    for i, (label, cmd) in enumerate(plan):
        print(f"\n{'=' * 60}\n▶ {label}\n{'=' * 60}")
        result = subprocess.run(cmd, cwd=ROOT)
        if result.returncode == 0:
            ok += 1
        else:
            print(f"Failed: {label}")
            if not args.dry_run:
                break
        if not args.dry_run and i < len(plan) - 1:
            print(f"Waiting {args.delay}s...")
            time.sleep(args.delay)

    print(f"\nBatch: {ok}/{len(plan)} succeeded.")
    return 0 if ok == len(plan) else 1


if __name__ == "__main__":
    raise SystemExit(main())
