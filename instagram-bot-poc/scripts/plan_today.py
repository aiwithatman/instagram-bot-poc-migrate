"""Plan today's full schedule — run once in the morning before the first batch.

Usage:
    .\.venv\Scripts\python.exe scripts\plan_today.py              # plan + preview
    .\.venv\Scripts\python.exe scripts\plan_today.py --publish     # plan + save + preview
"""
from __future__ import annotations

import json
import logging
import sys
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.auto_scene import AUTO_SCENES, discover_new_scenes
from src.batch_composer import SLOTS, append_batch, plan_batch
from src.scene_pool import SCENES

load_dotenv(ROOT / ".env")
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

DAILY_PLAN_PATH = ROOT / "output" / "daily_plan.json"


def _scene_anime(slug: str) -> str:
    src = SCENES.get(slug) or AUTO_SCENES.get(slug)
    return src.anime[:45] if src else "?"


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Plan today's full batch schedule")
    parser.add_argument("--publish", action="store_true", help="Save the plan (dry-run by default)")
    args = parser.parse_args()

    print("=" * 60)
    print("  TREND ANALYSIS & DAILY PLANNING")
    print("=" * 60)
    print()

    # 1 — Discover fresh scenes
    print("  Scanning AniList trending + recent episodes...")
    try:
        new = discover_new_scenes(limit=12)
        if new:
            print(f"\n  OK {len(new)} new scenes discovered:")
            for s in new:
                print(f"     * {s.slug:45s} {s.anime[:40]}")
        else:
            print("  No new scenes available (trending pool exhausted)")
    except Exception as exc:
        print(f"  Discovery failed: {exc}")

    # 2 — Build full scene pool
    available = list(SCENES.keys()) + list(AUTO_SCENES.keys())
    print(f"\n  Total scene pool: {len(available)} ({len(AUTO_SCENES)} auto + {len(SCENES)} manual)")

    # 3 — Plan all 4 slots (dedup across same run)
    rss_links_pool: list[str] | None = None
    plan: dict[str, dict] = {}
    chosen_this_run: set[str] = set()
    for slot in SLOTS:
        label = slot["label"]
        batch = plan_batch(available, rss_links_override=rss_links_pool, slot_label=label, exclude_slugs=chosen_this_run)
        plan[label] = batch
        # Track scene slugs chosen in earlier slots to avoid same-run repeats
        for item in batch.get("items", []):
            if item["type"] == "scene_reel":  # fmt: skip
                chosen_this_run.add(item.get("slug", ""))
        # Reuse same rss links across slots to avoid index shifts
        rss_item = next((it for it in batch["items"] if it["type"] == "news_post"), None)
        if rss_item and rss_item.get("article_links"):
            rss_links_pool = [a for it in batch["items"] if it.get("article_links") for a in it["article_links"]]

    # 4 — Preview
    print()
    print("=" * 60)
    print("  TODAY'S SCHEDULE")
    print("=" * 60)
    print()

    for slot in SLOTS:
        label = slot["label"]
        desc = slot["desc"]
        batch = plan.get(label, {})
        items = batch.get("items", [])
        scene_reels = [it for it in items if it["type"] == "scene_reel"]

        print(f"  >> {label.upper():12s}  {desc}")
        print(f"     Reels:")
        for it in scene_reels:
            anime = _scene_anime(it["slug"])
        print(f"       * {it['slug']:50s} {anime}")
        for it in items:
            if it["type"] == "news_post":
                print(f"     News:    RSS article (will pick latest)")
            elif it["type"] == "story":
                print(f"     Story:   {it.get('mode', 'card')}")
        print()

    # 5 — Save plan
    plan_data = {
        "date": datetime.now(IST).strftime("%Y-%m-%d"),
        "planned_at": datetime.now(IST).isoformat(),
        "total_scenes": len(available),
        "auto_scenes": len(AUTO_SCENES),
        "slots": plan,
    }

    if args.publish:
        DAILY_PLAN_PATH.write_text(json.dumps(plan_data, indent=2, ensure_ascii=False), encoding="utf-8")
        # Also append each batch to the batch log
        for label in plan:
            append_batch(plan[label])
        print(f"  OK Plan saved to {DAILY_PLAN_PATH}")
        print(f"  OK All 4 batches appended to batch_log.json")
    else:
        print(f"  Dry run - run with --publish to save this plan")
        print(f"  (batches will auto-discover at runtime if no plan exists)")

    print()
    print("=" * 60)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
