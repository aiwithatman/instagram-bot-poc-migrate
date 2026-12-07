"""Restore popular_scenes.json from backup + add fresh 2026 research-driven scenes.

- Restores the 62-anime / 330-scene backup into data/popular_scenes.json
- Maps old 'type' field -> planner's 'category' field
- Adds fresh Summer-2026 threshold-crossing scenes from research
- Merges unused scene_pool entries (division 1) so the planner has fresh material
"""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BACKUP = ROOT / "data" / "popular_scenes_backup.json"
OUT = ROOT / "data" / "popular_scenes.json"

CATEGORY_MAP = {
    "fight": "fight",
    "power_up": "power_up",
    "transformation": "power_up",
    "thriller": "thriller",
    "reveal": "reveal",
    "sad": "sad",
    "comedy": "comedy",
    "meta": "meta",
    "hype": "power_up",
    "dramatic": "reveal",
    "misc": "misc",
}

FRESH_SCENES: dict[str, list[dict]] = {
    "Bleach: Thousand-Year Blood War - The Calamity": [
        {
            "slug": "yoruichi_thunder_cat_form",
            "title": "Yoruichi Thunder Cat Form",
            "search_query": "yoruichi thunder cat form bleach tybw calamity english dub",
            "duration_s": 15,
            "trim_start_s": 5,
            "hook": "YORUICHI'S THUNDER CAT FORM — PART 4 IS HERE",
            "type": "power_up",
            "category": "power_up",
            "notes": "TYBW Part 4 'The Calamity' Ep 1 (Jul 25 2026). Yoruichi Thunder Cat form reveal. Biggest anime moment of Summer 2026.",
            "metrics": {"views": 0, "likes": 0, "comments": 0, "reposts": 0, "last_updated": None},
            "caption": "YORUICHI'S THUNDER CAT FORM — PART 4 IS HERE\n\nTYBW Part 4 'The Calamity' is out on Hulu/Disney+. The hype is REAL.\n\nWhich reveal shocked you most? Drop it below!\n",
            "hashtags": "#bleach #tybw #anime #animeedits #yoruichi",
        },
        {
            "slug": "uryu_vs_haschwalth",
            "title": "Uryu vs Haschwalth",
            "search_query": "uryu vs haschwalth bleach tybw calamity english dub",
            "duration_s": 18,
            "trim_start_s": 5,
            "hook": "URYU VS HASCHWALTH — WHO'S TAKING IT?",
            "type": "fight",
            "category": "fight",
            "notes": "TYBW Part 4 'The Calamity'. Uryu Ishida vs Jugram Haschwalth confrontation teased in trailer. Fresh 2026 content.",
            "metrics": {"views": 0, "likes": 0, "comments": 0, "reposts": 0, "last_updated": None},
            "caption": "URYU VS HASCHWALTH — WHO'S TAKING IT?\n\nTYBW Part 4 'The Calamity' is finally airing. This matchup has been building for YEARS.\n\nTeam Uryu or Team Jugram? Comment below!\n",
            "hashtags": "#bleach #tybw #uryu #haschwalth #anime",
        },
        {
            "slug": "aizen_kenpachi_urahara_tease",
            "title": "Aizen Kenpachi Urahara Tease",
            "search_query": "aizen kenpachi urahara bleach tybw part 4 teaser",
            "duration_s": 15,
            "trim_start_s": 5,
            "hook": "AIZEN + KENPACHI + URAHARA — THE FINAL WAR",
            "type": "reveal",
            "category": "reveal",
            "notes": "TYBW Part 4 trailer teases Aizen, Kenpachi and Urahara. Threshold-crossing reveal for the biggest franchise moment of 2026.",
            "metrics": {"views": 0, "likes": 0, "comments": 0, "reposts": 0, "last_updated": None},
            "caption": "AIZEN + KENPACHI + URAHARA — THE FINAL WAR\n\nTYBW Part 4 'The Calamity' dropped Jul 25. This is the endgame.\n\nWho carries the final arc? Comment your pick!\n",
            "hashtags": "#bleach #aizen #kenpachi #tybw #anime",
        },
    ],
    "Witch Hat Atelier": [
        {
            "slug": "witch_hat_ep5_fight",
            "title": "Witch Hat Atelier Ep 5 Fight",
            "search_query": "witch hat atelier episode 5 fight scene",
            "duration_s": 15,
            "trim_start_s": 5,
            "hook": "WITCH HAT EP 5 — MOVIE-LEVEL ANIMATION",
            "type": "fight",
            "category": "fight",
            "notes": "Summer 2026. Ep 5 fight scene rivaling movie animation per anime news. Underrated seasonal hype pick.",
            "metrics": {"views": 0, "likes": 0, "comments": 0, "reposts": 0, "last_updated": None},
            "caption": "WITCH HAT EP 5 — MOVIE-LEVEL ANIMATION\n\nStudio BONES went absolutely insane on this one.\n\nAre you watching this season? Tell us below!\n",
            "hashtags": "#witchhatatelier #anime #summer2026 #animeedits #newanime",
        },
    ],
    "Mushoku Tensei: Jobless Reincarnation Season 3": [
        {
            "slug": "mushoku_s3_hype",
            "title": "Mushoku Tensei S3 Hype",
            "search_query": "mushoku tensei season 3 best moments",
            "duration_s": 15,
            "trim_start_s": 5,
            "hook": "MUSHOKU TENSEI S3 — #4 IN SUMMER POLL",
            "type": "power_up",
            "category": "power_up",
            "notes": "Summer 2026 poll #4 (Anime Corner Week 3). Huge franchise returning, threshold-crossing potential.",
            "metrics": {"views": 0, "likes": 0, "comments": 0, "reposts": 0, "last_updated": None},
            "caption": "MUSHOKU TENSEI S3 — THE COMEBACK SEASON\n\nRanked #4 in the Summer 2026 fan poll. This season is different.\n\nWhat moment broke you this week? Drop it below!\n",
            "hashtags": "#mushokutensei #mushoku #anime #summer2026 #isekai",
        },
    ],
    "Saga of Tanya the Evil II": [
        {
            "slug": "tanya_s2_top_poll",
            "title": "Saga of Tanya II Top Poll",
            "search_query": "saga of tanya the evil season 2 best moments",
            "duration_s": 15,
            "trim_start_s": 5,
            "hook": "TANYA II — #1 IN SUMMER 2026 POLL",
            "type": "fight",
            "category": "fight",
            "notes": "Summer 2026 Anime Corner poll #1 (5.78%). Threshold-crossing: the #1 fan-voted anime of the season.",
            "metrics": {"views": 0, "likes": 0, "comments": 0, "reposts": 0, "last_updated": None},
            "caption": "TANYA II — #1 IN THE SUMMER 2026 POLL\n\nNothing beats watching Tanya outsmart an entire army.\n\nBest Tanya moment this season? Comment below!\n",
            "hashtags": "#tanyatheetilevil #anime #summer2026 #youjosenki #animeedits",
        },
    ],
}

EXTRA_BACKUP_KEYS = {}


def main() -> None:
    if not BACKUP.exists():
        sys.exit(f"Backup not found: {BACKUP}")

    data = json.loads(BACKUP.read_text(encoding="utf-8"))

    # Map old 'type' -> 'category' and ensure every scene has both
    for anime, scenes in data.items():
        for sc in scenes:
            sc["category"] = CATEGORY_MAP.get(sc.get("type", "misc"), "misc")
            if not sc.get("hook"):
                sc["hook"] = sc.get("title", "").upper()

    # Merge fresh 2026 research scenes (skip if slug already exists)
    merged_any = False
    for anime, scenes in FRESH_SCENES.items():
        target = data.setdefault(anime, [])
        existing = {sc.get("slug") for sc in target}
        for sc in scenes:
            if sc["slug"] not in existing:
                target.append(sc)
                existing.add(sc["slug"])
                merged_any = True

    # Merge in unused scene_pool scenes so planner has fresh Div 1 material
    sys.path.insert(0, str(ROOT))
    try:
        from src.scene_pool import SCENES
    except Exception:
        SCENES = {}
    pool_anime_map = {"Bleach": "Bleach", "One Piece": "One Piece"}
    added_pool = 0
    for slug, scene in SCENES.items():
        anime = scene.anime
        if anime not in data:
            data[anime] = []
        if any(sc.get("slug") == slug for sc in data[anime]):
            continue
        data[anime].append({
            "slug": slug,
            "title": scene.text_overlay or slug,
            "search_query": scene.search_query if hasattr(scene, "search_query") else slug,
            "duration_s": scene.duration_s if hasattr(scene, "duration_s") else 15,
            "trim_start_s": getattr(scene, "trim_start_s", 5),
            "hook": scene.text_overlay or slug,
            "type": getattr(scene, "category", "misc"),
            "category": getattr(scene, "category", "misc"),
            "notes": getattr(scene, "notes", ""),
            "metrics": {"views": 0, "likes": 0, "comments": 0, "reposts": 0, "last_updated": None},
            "caption": (scene.text_overlay or slug) + "\n\nWhich moment is your favorite? Drop it below!\n",
            "hashtags": f"#{anime.lower().replace(' ','')} #anime #animeedit",
        })
        added_pool += 1

    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")

    total = sum(len(v) for v in data.values())
    print(f"Restored {len(data)} anime / {total} scenes -> {OUT}")
    print(f"  merged fresh research scenes: {merged_any}")
    print(f"  merged unused scene_pool scenes: {added_pool}")
    fresh_backup = sum(1 for v in data.values() for s in v if s.get("category") in ("fight", "power_up", "reveal"))
    print(f"  category count (fight/power_up/reveal): {fresh_backup}")


if __name__ == "__main__":
    main()
