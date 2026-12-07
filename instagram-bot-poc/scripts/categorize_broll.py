"""Smart b-roll categorizer using filename heuristics + character rules.
No API dependency — works instantly on all 399 clips.

Usage:
    python scripts/categorize_broll.py              # Show report
    python scripts/categorize_broll.py --apply      # Move clips to correct folders
"""
from __future__ import annotations

import json
import os
import sys
from collections import defaultdict
from pathlib import Path
sys.stdout = open(sys.stdout.fileno(), mode='w', encoding='utf8', buffering=1)

ROOT = Path(__file__).resolve().parents[1]
BROLL = ROOT / "data" / "broll"

# Character → default category mapping
CHARACTER_CATEGORY = {
    # One Piece
    "nami": "fights",
    "luffy": "fights",
    "zoro": "swordsmen",
    "sanji": "fights",
    "robin": "fights",
    "jinbe": "fights",
    "ussop": "comedy",
    "kumadori": "comedy",
    "fukuro": "comedy",
    "gorosei": "reveals",
    "blackbeard": "fights",
    "law": "fights",
    "kizaru": "fights",
    "lucci": "fights",
    # JJK
    "gojo": "fights",
    "nanami": "sad_moments",
    "yuji": "fights",
    "megumi": "fights",
    "nobara": "fights",
    "toji": "fights",
    "maki": "fights",
    "sukuna": "fights",
    "mahito": "fights",
    "geto": "fights",
    # Dragon Ball
    "goku": "fights",
    "vegeta": "fights",
    "gohan": "power_ups",
    "gogeta": "fights",
    "vegito": "fights",
    "freeza": "fights",
    "cell": "fights",
    "majin": "fights",
    # Naruto
    "naruto": "fights",
    "sasuke": "fights",
    "kakashi": "fights",
    "itachi": "fights",
    "madara": "fights",
    "obito": "fights",
    "pain": "fights",
    "minato": "fights",
    "hinata": "fights",
    "sakura": "fights",
    "rocklee": "fights",
    # Bleach
    "ichigo": "swordsmen",
    "renji": "swordsmen",
    "rukia": "swordsmen",
    "byakuya": "swordsmen",
    "toshiro": "swordsmen",
    "kenpachi": "swordsmen",
    "aizen": "swordsmen",
    "ulquiorra": "fights",
    "yoruichi": "fights",
    "yammamoto": "swordsmen",
    "shunsui": "swordsmen",
    # Hell's Paradise
    "yuzuriha": "swordsmen",
    "gabimaru": "fights",
    # Demon Slayer
    "tanjiro": "swordsmen",
    "nezuko": "fights",
    "zenitsu": "swordsmen",
    "giyuu": "swordsmen",
    "rengoku": "swordsmen",
    "shinobu": "swordsmen",
    "muichiro": "swordsmen",
    # Attack on Titan
    "eren": "fights",
    "levi": "swordsmen",
    "mikasa": "swordsmen",
    # Fate
    "saber": "swordsmen",
    "gilgamesh": "fights",
    # Misc
    "yuji": "fights",
    "kafka": "fights",
    "jinwoo": "fights",
    "igris": "fights",
    "lelouch": "fights",
    "suzaku": "fights",
    "mustang": "fights",
    "edward": "fights",
    "noelle": "fights",
    "asta": "fights",
    "kumadori": "comedy",
    "fukuro": "comedy",
    "chibi": "comedy",
}

# Default by anime keywords
ANIME_CATEGORY_OVERRIDES: dict[str, str] = {
    "jjk": "fights",
    "onepiece": "fights",
    "naruto": "fights",
    "bleach": "swordsmen",
    "ds": "swordsmen",  # demon slayer
    "aot": "fights",
    "opm": "fights",
    "mha": "fights",
    "hxh": "fights",
}

# Category fallback order
CATEGORY_PRIORITY = ["fights", "swordsmen", "power_ups", "reveals", "heavy_flex", "sad_moments", "comedy"]

VALID_CATEGORIES = set(CATEGORY_PRIORITY)


def extract_character(filename: str) -> str:
    """Extract character name from filename like nami_cc_scene001.mp4."""
    name = filename.rsplit(".", 1)[0].lower()
    # Remove trailing _sceneXXX, -sceneXXX patterns
    import re
    name = re.sub(r"[_\-\.]?(scene|clip|part|chunk)\d*$", "", name)
    name = re.sub(r"[_\-\.]?(cc|nocc|hd|4k|60fps)$", "", name)
    # Take first segment as character name
    parts = name.split("_")
    if parts:
        return parts[0]
    return name


def classify_clip(filename: str, current_category: str) -> dict:
    """Classify a clip based on filename heuristics."""
    char = extract_character(filename)
    name_lower = filename.lower()

    # Direct character match
    suggested = CHARACTER_CATEGORY.get(char)
    if suggested:
        return {
            "character": char.title(),
            "anime": _anime_for_character(char),
            "best_category": suggested,
            "method": "character_rule",
            "confidence": "high" if char != "broll" else "low",
        }

    # Anime keyword match in filename
    for keyword, cat in ANIME_CATEGORY_OVERRIDES.items():
        if keyword in name_lower:
            return {
                "character": char.title(),
                "anime": keyword.title(),
                "best_category": cat,
                "method": "anime_keyword",
                "confidence": "medium",
            }

    # Generic: trust current category if it's valid
    if current_category in VALID_CATEGORIES:
        return {
            "character": char.title(),
            "anime": "unknown",
            "best_category": current_category,
            "method": "trust_current",
            "confidence": "low",
        }

    return {
        "character": char.title(),
        "anime": "unknown",
        "best_category": "fights",
        "method": "fallback",
        "confidence": "low",
    }


def _anime_for_character(char: str) -> str:
    mapping = {
        "nami": "One Piece", "luffy": "One Piece", "zoro": "One Piece",
        "sanji": "One Piece", "robin": "One Piece", "kumadori": "One Piece",
        "fukuro": "One Piece", "gorosei": "One Piece", "blackbeard": "One Piece",
        "law": "One Piece", "kizaru": "One Piece", "lucci": "One Piece",
        "gojo": "Jujutsu Kaisen", "nanami": "Jujutsu Kaisen",
        "yuji": "Jujutsu Kaisen", "megumi": "Jujutsu Kaisen",
        "nobara": "Jujutsu Kaisen", "toji": "Jujutsu Kaisen",
        "maki": "Jujutsu Kaisen", "sukuna": "Jujutsu Kaisen",
        "mahito": "Jujutsu Kaisen", "geto": "Jujutsu Kaisen",
        "goku": "Dragon Ball", "vegeta": "Dragon Ball",
        "gohan": "Dragon Ball", "gogeta": "Dragon Ball",
        "vegito": "Dragon Ball",
        "naruto": "Naruto", "sasuke": "Naruto",
        "kakashi": "Naruto", "itachi": "Naruto",
        "ichigo": "Bleach", "renji": "Bleach", "rukia": "Bleach",
        "byakuya": "Bleach", "toshiro": "Bleach", "kenpachi": "Bleach",
        "aizen": "Bleach",
        "tanjiro": "Demon Slayer", "nezuko": "Demon Slayer",
        "zenitsu": "Demon Slayer", "giyuu": "Demon Slayer",
        "yuzuriha": "Hell's Paradise", "gabimaru": "Hell's Paradise",
        "eren": "Attack on Titan", "levi": "Attack on Titan",
        "mikasa": "Attack on Titan",
    }
    return mapping.get(char, "Unknown")


def main():
    apply = "--apply" in sys.argv or "-a" in sys.argv

    # Collect all clips with their current category
    clips: list[dict] = []
    for cat_dir in sorted(BROLL.iterdir()):
        if cat_dir.is_dir():
            for f in sorted(cat_dir.glob("*.mp4")):
                clips.append({
                    "path": f.relative_to(BROLL),
                    "filename": f.name,
                    "current": cat_dir.name,
                })

    # Classify each
    misplaced = []
    category_stats = defaultdict(lambda: {"total": 0, "by_char": defaultdict(int)})
    char_counts = defaultdict(int)

    for c in clips:
        result = classify_clip(c["filename"], c["current"])
        suggested = result["best_category"]
        char = result["character"]
        anime = result["anime"]

        c["character"] = char
        c["anime"] = anime
        c["suggested"] = suggested
        c["confidence"] = result["confidence"]

        category_stats[c["current"]]["total"] += 1
        category_stats[c["current"]]["by_char"][char] += 1
        char_counts[char] += 1

        if suggested != c["current"]:
            misplaced.append(c)

    # === REPORT ===
    print(f"\n{'='*60}")
    print(f"  B-ROLL CATEGORIZATION REPORT")
    print(f"{'='*60}")
    print(f"\n  Total clips: {len(clips)}")
    print(f"  Misplaced:   {len(misplaced)} ({len(misplaced)/len(clips)*100:.0f}%)")

    print(f"\n  Per category:")
    for cat in CATEGORY_PRIORITY:
        if cat in category_stats:
            d = category_stats[cat]
            chars = ", ".join(f"{k}({v})" for k, v in sorted(d["by_char"].items(), key=lambda x: -x[1])[:5])
            print(f"    {cat:15s}  {d['total']:3d} clips  — {chars}")

    print(f"\n  Characters: {', '.join(f'{k}({v})' for k, v in sorted(char_counts.items(), key=lambda x: -x[1]) if v > 2)}")

    if misplaced:
        print(f"\n  MISPLACED CLIPS:")
        for cat in CATEGORY_PRIORITY:
            cat_mis = [m for m in misplaced if m["current"] == cat]
            if cat_mis:
                print(f"\n    {cat} → should move:")
                for m in cat_mis[:10]:
                    print(f"      {str(m['path']):40s} → {m['suggested']:15s} ({m['character']})")
                if len(cat_mis) > 10:
                    print(f"      ... and {len(cat_mis)-10} more")

        print(f"\n  QUICK FIX SUMMARY:")
        for m in misplaced[:5]:
            print(f"    move \"{m['current']}\\{m['path'].name}\" → {m['suggested']}\\")

    if apply and misplaced:
        print(f"\n  APPLYING MOVES...")
        moved = 0
        for m in misplaced:
            src = BROLL / m["current"] / m["path"].name
            dst_dir = BROLL / m["suggested"]
            dst_dir.mkdir(parents=True, exist_ok=True)
            dst = dst_dir / m["path"].name
            if dst.exists():
                stem = src.stem
                dst = dst_dir / f"{stem}_{m['current']}{src.suffix}"
            src.rename(dst)
            moved += 1
            if moved >= 50:
                print(f"  Moved {moved} clips (safety limit). Re-run --apply to move more.")
                break
        print(f"\n  Moved {moved} clips.")
    elif not apply:
        print(f"\n  Run with --apply to move all misplaced clips.")

    # Save report
    report_path = ROOT / "output" / "broll_categorization.json"
    report_path.write_text(json.dumps({
        "total": len(clips),
        "misplaced": len(misplaced),
        "misplaced_list": [{"clip": str(m["path"]), "from": m["current"], "to": m["suggested"], "char": m["character"], "anime": m["anime"]} for m in misplaced],
    }, indent=2), encoding="utf-8")
    print(f"\n  Report saved: output/broll_categorization.json")


if __name__ == "__main__":
    main()
