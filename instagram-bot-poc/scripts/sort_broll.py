"""Organize anime B-Roll clips into categorized folders for the listicle pipeline.

Usage:
  python scripts/sort_broll.py --source data/raw_broll --tag fights
  python scripts/sort_broll.py --source clip.mp4 --tag power_ups
  python scripts/sort_broll.py --list-tags

Folder structure created:
  data/broll/
    fights/       # Battle scenes, combat, clashes
    swordsmen/    # Characters with swords, blade clashes
    power_ups/    # Transformations, aura, power reveals
    sad_moments/  # Emotional scenes, crying, tragedy
    heavy_flex/   # Cool entrances, poses, walking away
"""

from __future__ import annotations

import argparse
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BROLL_ROOT = ROOT / "data" / "broll"

CATEGORIES = {
    "fights": "Battle scenes, combat, clashes",
    "swordsmen": "Characters with swords, blade clashes",
    "power_ups": "Transformations, aura, power reveals",
    "sad_moments": "Emotional scenes, crying, tragedy",
    "heavy_flex": "Cool entrances, poses, walking away",
}

TAG_RULES = {
    "fights": ["fight", "clash", "battle", "punch", "kick", "vs", "combat"],
    "swordsmen": ["sword", "blade", "katan", "zoro", "mihawk", "ichigo", "shinigami"],
    "power_ups": ["transform", "power up", "aura", "bankai", "gear", "super saiyan", "mode"],
    "sad_moments": ["sad", "cry", "death", "emotional", "tears", "goodbye"],
    "heavy_flex": ["entrance", "reveal", "cold", "walk", "pose", "badass", "menacing"],
}


def ensure_folders() -> None:
    for tag in CATEGORIES:
        (BROLL_ROOT / tag).mkdir(parents=True, exist_ok=True)


def list_tags() -> None:
    print("Available B-Roll categories:")
    for tag, desc in CATEGORIES.items():
        folder = BROLL_ROOT / tag
        count = len(list(folder.glob("*.mp4")) + list(folder.glob("*.mov")))
        print(f"  {tag:15s}  ({count} clips)  — {desc}")
    total = sum(
        len(list((BROLL_ROOT / t).glob("*.mp4")) + list((BROLL_ROOT / t).glob("*.mov")))
        for t in CATEGORIES
    )
    print(f"\nTotal clips organized: {total}")


def sort_source(source: str, tag: str | None = None) -> None:
    src = Path(source)
    if not src.exists():
        print(f"Source not found: {src}")
        return

    if tag:
        if tag not in CATEGORIES:
            print(f"Unknown tag: {tag}. Use --list-tags to see available categories.")
            return
        dst = BROLL_ROOT / tag / src.name
        shutil.copy2(str(src), str(dst))
        print(f"  Copied {src.name} → {dst}")
        return

    # Auto-tag based on filename rules
    name_lower = src.stem.lower()
    matched = False
    for tag, keywords in TAG_RULES.items():
        if any(kw in name_lower for kw in keywords):
            dst = BROLL_ROOT / tag / src.name
            shutil.copy2(str(src), str(dst))
            print(f"  Auto-tagged: {src.name} → {tag}/")
            matched = True
            break
    if not matched:
        print(f"  Could not auto-tag: {src.name}. Use --tag to specify.")


def main() -> int:
    parser = argparse.ArgumentParser(description="Sort anime clips into categorized B-Roll folders")
    parser.add_argument("--source", help="Source file or directory of clips to sort")
    parser.add_argument("--tag", help="Category tag to assign (overrides auto-detection)")
    parser.add_argument("--list-tags", action="store_true", help="List available categories and counts")
    args = parser.parse_args()

    ensure_folders()

    if args.list_tags:
        list_tags()
        return 0

    if not args.source:
        parser.print_help()
        return 1

    src = Path(args.source)
    if src.is_dir():
        files = list(src.glob("*.mp4")) + list(src.glob("*.mov"))
        if not files:
            print(f"No MP4/MOV files found in {src}")
            return 1
        for f in files:
            sort_source(str(f), tag=args.tag)
    else:
        sort_source(args.source, tag=args.tag)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
