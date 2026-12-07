"""Check if a post topic is fresh before publishing."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.growth.duplicate_check import format_audit_report, recently_used_keys  # noqa: E402
from src.growth.smart_batch import BATCH_POOL  # noqa: E402


def main() -> int:
    parser = argparse.ArgumentParser(description="Verify content is not a duplicate")
    parser.add_argument("--title", help="Post title / headline")
    parser.add_argument("--caption", help="Full caption (or hook line)")
    parser.add_argument("--batch-key", help="e.g. reel:jjk, feed:genjutsu")
    parser.add_argument("--preset", help="Shorthand: maps to reel:{preset}")
    parser.add_argument("--cooldown-hours", type=int, default=96)
    parser.add_argument("--list-blocked", action="store_true", help="Show blocked keys in cooldown")
    args = parser.parse_args()

    if args.list_blocked:
        used = recently_used_keys(hours=args.cooldown_hours)
        print(f"\nBlocked keys (last {args.cooldown_hours}h):\n")
        for key in sorted(used):
            label = next((i["label"] for i in BATCH_POOL if i["key"] == key), key)
            print(f"  • {key} — {label}")
        print()
        return 0

    batch_key = args.batch_key or (f"reel:{args.preset}" if args.preset else "")
    title = args.title or ""
    caption = args.caption or title

    if not title and not batch_key:
        parser.error("Provide --title, --caption, --batch-key, or --preset")
        return 1

    print(format_audit_report(
        title=title,
        caption=caption,
        batch_key=batch_key,
        cooldown_hours=args.cooldown_hours,
    ))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
