"""Rank Instagram posts by available insights (reach, saves, shares, engagement)."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.growth.analytics import fetch_media_insights, load_post_history


def _load_post_history_by_id() -> dict[str, dict]:
    return {str(h.get("media_id")): h for h in load_post_history() if h.get("media_id")}


def fetch_ranked_media(*, limit: int = 30) -> list[dict]:
    load_dotenv(ROOT / ".env")
    rows = fetch_media_insights(limit=limit)
    for row in rows:
        row["caption"] = row["caption"][:70]
    rows.sort(key=lambda r: (r["reach"], r["interactions"], r["likes"]), reverse=True)
    return rows


def _sort_key(sort: str) -> str:
    return {"reach": "reach", "saved": "saved", "shares": "shares", "comments": "comments"}.get(
        sort, "reach"
    )


def print_report(*, limit: int = 15, sort: str = "reach") -> None:
    rows = fetch_ranked_media(limit=limit)
    history = _load_post_history_by_id()
    key = _sort_key(sort)
    rows.sort(key=lambda r: (r.get(key, 0), r["reach"], r["interactions"]), reverse=True)

    print(f"\nTop posts by **{sort}** (n={len(rows)}):\n")
    print(f"{'#':>2}  {'Reach':>5}  {'Save':>4}  {'Share':>5}  {'Cmt':>4}  {'Type':<6}  Caption")
    print("-" * 88)
    for i, row in enumerate(rows[:limit], 1):
        hist = history.get(row["id"], {})
        ptype = hist.get("post_type", row["type"][:6])
        print(
            f"{i:>2}  {row['reach']:>5}  {row['saved']:>4}  {row['shares']:>5}  "
            f"{row['comments']:>4}  {ptype:<6}  {row['caption']}"
        )
        print(f"     id={row['id']}")

    # Pattern summary
    top = rows[:5]
    types: dict[str, int] = {}
    for r in top:
        ptype = history.get(r["id"], {}).get("post_type", r["type"])
        types[ptype] = types.get(ptype, 0) + 1

    reels = [r for r in rows if r["type"] in {"VIDEO", "REELS"}]
    images = [r for r in rows if r["type"] == "IMAGE"]
    if reels:
        avg_reel = sum(r["reach"] for r in reels) / len(reels)
        avg_img = sum(r["reach"] for r in images) / max(len(images), 1)
        print(f"\nAvg reach — reels/video: {avg_reel:.1f} | images: {avg_img:.1f}")

    if types:
        print(f"Top-{len(top)} post types: {', '.join(f'{k}({v})' for k, v in types.items())}")

    total_saves = sum(r["saved"] for r in rows)
    total_shares = sum(r["shares"] for r in rows)
    print(f"Total saves: {total_saves} | total shares: {total_shares} (last {len(rows)} posts)")

    print("\n── Playbook (from data/brand_config.json) ──")
    cfg_path = ROOT / "data" / "brand_config.json"
    if cfg_path.is_file():
        cfg = json.loads(cfg_path.read_text(encoding="utf-8"))
        for line in cfg.get("winning_patterns_from_analytics", [])[:4]:
            print(f"  • {line}")
    print("  • Run: python scripts/account_analytics.py --sort saved")
    print("  • Run: python scripts/account_analytics.py --sort shares")


def main() -> int:
    parser = argparse.ArgumentParser(description="Account post analytics")
    parser.add_argument("--limit", type=int, default=20)
    parser.add_argument(
        "--sort",
        choices=["reach", "saved", "shares", "comments"],
        default="reach",
        help="Rank posts by this metric",
    )
    args = parser.parse_args()
    print_report(limit=args.limit, sort=args.sort)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
