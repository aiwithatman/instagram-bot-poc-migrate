"""Pre-publish guardrail — forces review for popular content before posting.

Run before publish to:
  - Show caption, overlay, anime name for manual approval
  - Check if content was already posted (slug/anime match)
  - Verify search query won't pull wrong content
  - Flag repeated captions

Usage:
    from review_guard import guard_review
    if not guard_review("madara_vs_hashirama"):
        print("Blocked by review")
        sys.exit(1)
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

if hasattr(sys.stdout, 'buffer'):
    sys.stdout = open(sys.stdout.fileno(), mode='w', encoding='utf-8', buffering=1, closefd=False, errors='replace')

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.scene_pool import SCENES
from src.reel_log import list_reels
from src.post_log import PostLog

IST = timezone(timedelta(hours=5, minutes=30))


def _normalize(text: str) -> str:
    t = text.lower().strip()
    t = re.sub(r"[^\w\s]", "", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def check_already_posted(slug: str, anime: str, overlay: str) -> str | None:
    """Check if this scene was already published. Returns reason or None."""
    published = list_reels()
    overlay_norm = _normalize(overlay)
    anime_norm = _normalize(anime)

    for entry in published:
        title_norm = _normalize(entry.get("title", ""))
        # Direct title match (same overlay text = same scene)
        if overlay_norm and overlay_norm == title_norm:
            return f"SAME SCENE already posted: '{entry.get('title', '')}' on {entry.get('published_at', '')[:19]}"
        # Scene slug match
        slug_guess = slug.replace("_", " ").lower()
        entry_title_lower = entry.get("title", "").lower()
        if slug_guess and slug_guess in entry_title_lower:
            return f"Slug matches published reel: '{entry.get('title', '')}'"

    return None


def check_caption_repeated(caption: str) -> str | None:
    """Check if this exact caption (or very similar) was used before."""
    cap_norm = _normalize(caption[:100])
    published = list_reels()
    for entry in published:
        entry_cap = _normalize((entry.get("caption_preview") or "")[:100])
        if cap_norm and entry_cap and cap_norm == entry_cap:
            return f"Caption already used in: '{entry.get('title', '')}'"
        # Partial overlap (first 60 chars)
        if len(cap_norm) > 60 and len(entry_cap) > 60 and cap_norm[:60] == entry_cap[:60]:
            return f"Caption start matches: '{entry.get('title', '')}'"
    return None


def check_query_quality(search_query: str) -> list[str]:
    """Flag potential issues with the search query."""
    issues = []
    if not search_query:
        issues.append("Empty search query")
    if "english dub" not in search_query.lower() and "dub" not in search_query.lower():
        issues.append("No 'english dub' in search query — may get subbed content")
    if "clip" not in search_query.lower() and "scene" not in search_query.lower():
        issues.append("No 'clip' or 'scene' in search — may get full episodes")
    for kw in ["gameplay", "walkthrough", "minecraft", "fortnite", "gta"]:
        if kw in search_query.lower():
            issues.append(f"Search query may return gaming content ('{kw}')")
    return issues


def guard_review(slug: str, auto_approve: bool = False) -> bool:
    """Interactive review guard. Returns True if approved."""
    scene = SCENES.get(slug)
    if not scene:
        try:
            from src.auto_scene import AUTO_SCENES
            scene = AUTO_SCENES.get(slug)
        except ImportError:
            pass
    if not scene:
        try:
            registry_path = ROOT / "data" / "trend_scenes.json"
            if registry_path.exists():
                reg = json.loads(registry_path.read_text(encoding="utf-8"))
                if slug in reg:
                    from src.scene_pool import Scene
                    s = reg[slug]
                    scene = Scene(
                        slug=s["slug"], anime=s["anime"],
                        search_query=s.get("search_query", ""),
                        trim_start_s=s.get("trim_start_s", 30),
                        duration_s=s.get("duration_s", 35),
                        text_overlay=s.get("text_overlay", s["anime"].upper()),
                        caption=s.get("caption", ""),
                        hashtags=s.get("hashtags", ""),
                        notes=s.get("notes", ""),
                    )
        except Exception:
            pass

    if not scene:
        print(f"[REVIEW] Unknown scene: {slug}")
        return auto_approve

    # Check for issues
    issues: list[str] = []

    posted = check_already_posted(slug, scene.anime, scene.text_overlay)
    if posted:
        issues.append(f"ALREADY POSTED: {posted}")

    cap_repeat = check_caption_repeated(scene.caption)
    if cap_repeat:
        issues.append(f"CAPTION REPEATED: {cap_repeat}")

    query_issues = check_query_quality(scene.search_query)
    issues.extend(f"QUERY: {q}" for q in query_issues)

    # Check if anime is blocked
    blocked = {"attack on titan", "eren"}
    if any(b in scene.anime.lower() for b in blocked):
        issues.append(f"BLOCKED ANIME: {scene.anime} is in blocked list")

    # Display
    sep = "=" * 50
    print(f"""
{sep}
  PRE-PUBLISH REVIEW
{sep}
  Slug:     {slug}
  Anime:    {scene.anime}
  Overlay:  {scene.text_overlay}
  Search:   {scene.search_query}
  Trim:     {scene.trim_start_s}s | Duration: {scene.duration_s}s

  Caption:
  {scene.caption[:200]}{'...' if len(scene.caption) > 200 else ''}

  Issues: {len(issues)}
{sep}""")

    if issues:
        print("  ISSUES FOUND:")
        for i, issue in enumerate(issues, 1):
            print(f"    {i}. {issue}")
        print()

    # Check for reel file
    reel_path = ROOT / "output" / f"{slug}_reel.mp4"
    raw_path = ROOT / "output" / f"{slug}_raw.mp4"
    if reel_path.exists():
        print(f"  Reel file: {reel_path.name} ({reel_path.stat().st_size // 1024} KB)")
    elif raw_path.exists():
        print(f"  Raw file:  {raw_path.name} ({raw_path.stat().st_size // 1024} KB)")
    else:
        print(f"  No video file found — must download first")

    print(f"\n{sep}")

    if auto_approve:
        approved = len(issues) == 0
        print(f"  Auto-approve: {'YES' if approved else 'NO (has issues)'}")
        return approved

    # Interactive
    while True:
        try:
            choice = input("  Approve? [y/n/v(iew caption full)/q(uit)]: ").strip().lower()
            if choice == "y":
                return True
            elif choice == "n":
                print("  REJECTED by reviewer")
                return False
            elif choice == "v":
                print(f"\n  FULL CAPTION:\n{scene.caption}\n")
                continue
            elif choice == "q":
                print("  Quit")
                return False
            else:
                print("  y = approve, n = reject, v = view full caption, q = quit")
        except (EOFError, KeyboardInterrupt):
            print()
            return False


def main() -> int:
    """CLI: python -m src.review_guard <slug>"""
    import argparse
    parser = argparse.ArgumentParser(description="Review a scene before publishing")
    parser.add_argument("slug", help="Scene slug to review")
    parser.add_argument("--auto", action="store_true", help="Non-interactive mode")
    parser.add_argument("--json", action="store_true", help="JSON output")
    args = parser.parse_args()

    result = guard_review(args.slug, auto_approve=args.auto)

    if args.json:
        print(json.dumps({"approved": result, "slug": args.slug}))
    else:
        print(f"\n  Result: {'APPROVED' if result else 'REJECTED'}")

    return 0 if result else 1


if __name__ == "__main__":
    raise SystemExit(main())
