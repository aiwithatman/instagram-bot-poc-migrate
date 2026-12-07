"""Discover and download clips from trending anime. Run periodically to replenish the scene pool.

Usage:
    python scripts/run_scene_discovery.py              # discover 3 new scenes
    python scripts/run_scene_discovery.py --limit 5    # discover up to 5
    python scripts/run_scene_discovery.py --list       # list already discovered
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.auto_scene import AUTO_SCENES, discover_new_scenes

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
logger = logging.getLogger(__name__)


def main() -> int:
    parser = argparse.ArgumentParser(description="Auto-discover trending anime scenes")
    parser.add_argument("--limit", type=int, default=3, help="Max new scenes to discover")
    parser.add_argument("--list", action="store_true", help="List already discovered scenes")
    args = parser.parse_args()

    if args.list:
        if not AUTO_SCENES:
            print("No auto-discovered scenes yet.")
        else:
            print(f"Auto-discovered scenes ({len(AUTO_SCENES)}):")
            for slug, s in AUTO_SCENES.items():
                print(f"  {slug:45s}  {s.anime[:40]}")
        return 0

    print(f"Discovering up to {args.limit} new scenes from trending anime...")
    new = discover_new_scenes(limit=args.limit)

    if new:
        print(f"\nDiscovered {len(new)} new scenes:")
        for s in new:
            print(f"  {s.slug:45s}  {s.anime[:40]}")
    else:
        print("\nNo new scenes discovered. All trending anime already covered.")

    total = len(AUTO_SCENES)
    manual = 28
    print(f"\nTotal available scenes: {total} auto + {manual} manual = {total + manual}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
