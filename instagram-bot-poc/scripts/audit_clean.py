#!/usr/bin/env python3
"""Audit & clean — check duplicates, repeated captions, content mismatch, clean old videos.

Usage:
    python scripts/audit_clean.py                  Full audit report
    python scripts/audit_clean.py --clean-videos    Delete old raw reel videos
    python scripts/audit_clean.py --check-scenes    Check all scenes for issues
    python scripts/audit_clean.py --check-captions  Check for repeated captions
    python scripts/audit_clean.py --full            Run all checks + clean
"""

from __future__ import annotations

import json
import logging
import os
import re
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

# Wrap stdout for Windows Unicode support
if hasattr(sys.stdout, 'buffer'):
    sys.stdout = open(sys.stdout.fileno(), mode='w', encoding='utf-8', buffering=1, closefd=False, errors='replace')

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.scene_pool import SCENES
from src.reel_log import list_reels
from src.post_log import PostLog

IST = timezone(timedelta(hours=5, minutes=30))
logger = logging.getLogger(__name__)


def _load_video_used_log() -> list[dict]:
    """Load the video tracking log."""
    path = ROOT / "data" / "video_used.jsonl"
    if not path.exists():
        return []
    entries: list[dict] = []
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line:
            try:
                entries.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return entries


def _normalize(text: str) -> str:
    t = text.lower().strip()
    t = re.sub(r"[^\w\s]", "", t)
    t = re.sub(r"\s+", " ", t)
    return t.strip()


def check_duplicate_scenes() -> list[dict]:
    """Check for duplicate content across scene_pool + auto_scenes + reel history."""
    issues: list[dict] = []

    # Check scene pool for duplicate anime entries
    anime_counts: Counter = Counter()
    for slug, scene in SCENES.items():
        anime_counts[scene.anime.lower().strip()] += 1
    for anime, count in anime_counts.items():
        if count > 1:
            slugs = [s for s, sc in SCENES.items() if sc.anime.lower().strip() == anime]
            issues.append({
                "type": "multiple_scenes_same_anime",
                "anime": anime,
                "count": count,
                "slugs": slugs,
                "severity": "info",
            })

    # Check reel log for scenes that were already published
    published_reels = list_reels()
    published_titles = {_normalize(r.get("title", "")) for r in published_reels}

    for slug, scene in SCENES.items():
        scene_title_norm = _normalize(scene.text_overlay)
        scene_anime_norm = _normalize(scene.anime)
        for pub_title_norm in published_titles:
            # If the scene overlay or anime name matches a published reel title
            if scene_title_norm and scene_title_norm == pub_title_norm:
                issues.append({
                    "type": "scene_already_published",
                    "slug": slug,
                    "anime": scene.anime,
                    "published_title": next(
                        (r.get("title", "") for r in published_reels
                         if _normalize(r.get("title", "")) == pub_title_norm),
                        "",
                    ),
                    "severity": "warning",
                })
                break
            if scene_anime_norm and scene_anime_norm == pub_title_norm:
                issues.append({
                    "type": "scene_anime_already_published",
                    "slug": slug,
                    "anime": scene.anime,
                    "published_title": next(
                        (r.get("title", "") for r in published_reels
                         if _normalize(r.get("title", "")) == pub_title_norm),
                        "",
                    ),
                    "severity": "info",
                })
                break

    return issues


def check_repeated_captions() -> list[dict]:
    """Check if scene captions are too similar or repeated."""
    issues: list[dict] = []

    # Compare scene pool captions with each other
    seen_captions: dict[str, list[str]] = {}
    for slug, scene in SCENES.items():
        norm = _normalize(scene.caption[:80])
        if norm in seen_captions:
            seen_captions[norm].append(slug)
        else:
            seen_captions[norm] = [slug]

    for caption_norm, slugs in seen_captions.items():
        if len(slugs) > 1:
            issues.append({
                "type": "duplicate_caption",
                "count": len(slugs),
                "slugs": slugs,
                "caption_preview": SCENES[slugs[0]].caption[:60] if slugs[0] in SCENES else "",
                "severity": "warning",
            })

    # Check scene pool vs published reel captions
    published_reels = list_reels()
    for slug, scene in SCENES.items():
        scene_cap_norm = _normalize(scene.caption[:100])
        for reel in published_reels:
            reel_cap_norm = _normalize(reel.get("caption_preview", "")[:100])
            if scene_cap_norm and reel_cap_norm and scene_cap_norm == reel_cap_norm:
                issues.append({
                    "type": "caption_matches_published_reel",
                    "slug": slug,
                    "anime": scene.anime,
                    "reel_title": reel.get("title", ""),
                    "severity": "warning",
                })
                break

    # Check auto-generated scene captions against each other
    try:
        from src.auto_scene import AUTO_SCENES
        auto_captions: dict[str, list[str]] = {}
        for slug, scene in AUTO_SCENES.items():
            norm = _normalize(scene.caption[:80])
            if norm in auto_captions:
                auto_captions[norm].append(slug)
            else:
                auto_captions[norm] = [slug]
        for caption_norm, slugs in auto_captions.items():
            if len(slugs) > 1:
                issues.append({
                    "type": "duplicate_auto_caption",
                    "count": len(slugs),
                    "slugs": slugs,
                    "severity": "info",
                })
    except ImportError:
        pass

    # Check trend registry captions for repeats
    trend_registry = ROOT / "data" / "trend_scenes.json"
    if trend_registry.exists():
        try:
            trend_data = json.loads(trend_registry.read_text(encoding="utf-8"))
            trend_caps: dict[str, list[str]] = {}
            for slug, entry in trend_data.items():
                cap = entry.get("caption", "")
                if cap:
                    norm = _normalize(cap[:80])
                    if norm in trend_caps:
                        trend_caps[norm].append(slug)
                    else:
                        trend_caps[norm] = [slug]
            for caption_norm, slugs in trend_caps.items():
                if len(slugs) > 1:
                    issues.append({
                        "type": "duplicate_trend_caption",
                        "count": len(slugs),
                        "slugs": slugs,
                        "severity": "info",
                    })
        except (json.JSONDecodeError, Exception):
            pass

    return issues


def check_content_match() -> list[dict]:
    """Check if scenes actually match their anime (based on search query quality)."""
    issues: list[dict] = []

    NON_ANIME_KEYWORDS = [
        "gameplay", "walkthrough", "let's play", "full game", "no commentary",
        "minecraft", "fortnite", "valorant", "gta", "call of duty", "cod",
    ]

    for slug, scene in SCENES.items():
        query = scene.search_query.lower()

        # Skip false positives: "cod" is part of "code geass" etc.
        anime_lower = scene.anime.lower()
        skip_checks = []
        if "code" in anime_lower:
            skip_checks.append("cod")

        # Check if search query might return gaming/non-anime content
        for kw in NON_ANIME_KEYWORDS:
            if kw in skip_checks:
                continue
            if kw in query:
                issues.append({
                    "type": "query_maybe_non_anime",
                    "slug": slug,
                    "anime": scene.anime,
                    "query": scene.search_query,
                    "keyword": kw,
                    "severity": "error",
                })

        # Check for missing "english dub" in query (poor match quality)
        eng_dub_terms = ["english dub", "dub", "english dubbed"]
        has_dub = any(term in query for term in eng_dub_terms)
        has_clip = "clip" in query
        if not has_dub and not has_clip:
            issues.append({
                "type": "query_missing_content_type",
                "slug": slug,
                "anime": scene.anime,
                "query": scene.search_query,
                "note": "No 'english dub' or 'clip' in search query",
                "severity": "info",
            })

    return issues


def get_file_size_mb(path: Path) -> float:
    try:
        return round(path.stat().st_size / 1_048_576, 1)
    except OSError:
        return 0.0


def find_old_reel_videos(min_days_old: int = 3) -> list[dict]:
    """Find raw downloaded reel videos in output/ that are old and can be cleaned."""
    output_dir = ROOT / "output"
    if not output_dir.exists():
        return []

    # Get published reel slugs from reel_log
    published_reels = list_reels()
    published_slugs: set[str] = set()
    for r in published_reels:
        title = r.get("title", "").lower().strip()
        if title:
            published_slugs.add(title)

    # Also get all slugs from scene_pool + auto_scenes
    all_slugs: set[str] = set(SCENES.keys())
    try:
        from src.auto_scene import AUTO_SCENES
        all_slugs.update(AUTO_SCENES.keys())
    except ImportError:
        pass

    files: list[dict] = []
    now = datetime.now().timestamp()

    for f in sorted(output_dir.iterdir()):
        if not f.is_file():
            continue
        # Match *_raw.mp4 files and *_reel.mp4 files
        if not re.search(r"(raw|reel)\.mp4$", f.name):
            continue

        # Extract slug from filename
        slug_match = re.match(r"(.+?)_(?:raw|reel)\.", f.name)
        slug = slug_match.group(1) if slug_match else f.stem
        age_days = (now - f.stat().st_mtime) / 86400
        size_mb = get_file_size_mb(f)

        # Determine if video is for an already-published reel
        is_published = False
        for pub_title in published_slugs:
            pub_slug = pub_title.replace(" ", "_").replace("-", "_").lower()
            if slug.lower() in pub_slug or pub_slug in slug.lower():
                is_published = True
                break

        files.append({
            "path": str(f),
            "name": f.name,
            "slug": slug,
            "age_days": round(age_days, 1),
            "size_mb": size_mb,
            "is_published": is_published,
            "is_old": age_days >= min_days_old,
            "in_scene_pool": slug in all_slugs,
        })

    return files


def clean_old_videos(min_days_old: int = 3, dry_run: bool = True) -> list[dict]:
    """Delete old raw reel video files, keeping logs intact."""
    files = find_old_reel_videos(min_days_old=min_days_old)
    deleted: list[dict] = []

    for f in files:
        # Delete if:
        # 1. It's a _raw.mp4 that's old AND either published or not in scene pool
        # 2. It's a _reel.mp4 that's old AND published (keeps the log but removes the file)
        should_delete = False

        if "_raw.mp4" in f["name"] and f["is_old"]:
            should_delete = True
        elif "_reel.mp4" in f["name"] and f["is_old"] and f["is_published"]:
            should_delete = True

        if should_delete:
            path = Path(f["path"])
            if not dry_run:
                try:
                    size = path.stat().st_size
                    path.unlink()
                    deleted.append({
                        "file": f["name"],
                        "size_mb": f["size_mb"],
                        "age_days": f["age_days"],
                        "slug": f["slug"],
                        "published": f["is_published"],
                        "freed_bytes": size,
                    })
                except OSError as e:
                    logger.warning("Failed to delete %s: %s", f["name"], e)
            else:
                deleted.append({
                    "file": f["name"],
                    "size_mb": f["size_mb"],
                    "age_days": f["age_days"],
                    "slug": f["slug"],
                    "published": f["is_published"],
                    "freed_bytes": 0,
                })

    return deleted


def log_audit_entry(issue: dict) -> None:
    """Write audit issue to persistent log."""
    log_path = ROOT / "data" / "audit_log.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    entry = {
        "timestamp": datetime.now(IST).isoformat(),
        **issue,
    }
    with log_path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")


def run_full_audit() -> dict[str, Any]:
    """Run all audit checks and return structured report."""
    report: dict[str, Any] = {
        "timestamp": datetime.now(IST).isoformat(),
        "summary": {
            "total_scenes": len(SCENES),
            "published_reels": len(list_reels()),
        },
        "issues": [],
        "cleanup": [],
    }

    issues = []
    issues.extend(check_duplicate_scenes())
    issues.extend(check_repeated_captions())
    issues.extend(check_content_match())

    # Categorize
    errors = [i for i in issues if i.get("severity") == "error"]
    warnings = [i for i in issues if i.get("severity") == "warning"]
    infos = [i for i in issues if i.get("severity") == "info"]

    report["issues"] = issues
    report["summary"]["errors"] = len(errors)
    report["summary"]["warnings"] = len(warnings)
    report["summary"]["infos"] = len(infos)

    # Log all errors and warnings
    for issue in issues:
        if issue["severity"] in ("error", "warning"):
            log_audit_entry(issue)

    return report


def print_report(report: dict[str, Any]) -> None:
    """Pretty-print the audit report."""
    s = report["summary"]
    sep = "=" * 55

    print(f"""
{sep}
  AUDIT REPORT — {report['timestamp'][:19].replace('T', ' ')}
{sep}
  Scenes in pool: {s['total_scenes']}
  Published reels: {s['published_reels']}

  Issues found:
    ERRORS:   {s.get('errors', 0)}
    WARNINGS: {s.get('warnings', 0)}
    INFO:     {s.get('infos', 0)}
{sep}
""")

    for issue in report["issues"]:
        sev = issue["severity"].upper()
        prefix = {"error": "[ERROR]", "warning": "[WARN]", "info": "[INFO]"}.get(issue["severity"], "[*]")
        print(f"  {prefix} [{sev}] {issue['type']}")
        if issue["type"] == "multiple_scenes_same_anime":
            print(f"       Anime: {issue['anime']} ({issue['count']} scenes)")
            print(f"       Slugs: {', '.join(issue['slugs'])}")
        elif issue["type"] in ("scene_already_published", "scene_anime_already_published"):
            print(f"       Slug: {issue['slug']} | Anime: {issue['anime']}")
            print(f"       Published as: {issue.get('published_title', '?')}")
        elif issue["type"] in ("duplicate_caption", "duplicate_auto_caption", "duplicate_trend_caption"):
            print(f"       {issue['count']} captions match")
            print(f"       Slugs: {', '.join(issue['slugs'][:5])}")
        elif issue["type"] == "caption_matches_published_reel":
            print(f"       Slug: {issue['slug']} | Anime: {issue['anime']}")
            print(f"       Matches reel: {issue.get('reel_title', '?')}")
        elif issue["type"] == "query_maybe_non_anime":
            print(f"       Slug: {issue['slug']} | Query: {issue['query']}")
            print(f"       Non-anime keyword: {issue.get('keyword', '?')}")
        elif issue["type"] == "query_missing_content_type":
            print(f"       Slug: {issue['slug']} | Anime: {issue['anime']}")
        print()

    if report.get("cleanup"):
        print(f"{sep}\n  CLEANUP\n{sep}")
        for c in report["cleanup"]:
            status = "DELETED" if c["freed_bytes"] > 0 else "WOULD DELETE"
            print(f"  {status} {c['file']} ({c['size_mb']}MB, {c['age_days']} days old)")
            print(f"         Slug: {c['slug']} | Published: {c['published']}")


def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Audit and clean content")
    parser.add_argument("--clean-videos", action="store_true", help="Delete old raw reel videos")
    parser.add_argument("--check-scenes", action="store_true", help="Check all scenes for issues")
    parser.add_argument("--check-captions", action="store_true", help="Check for repeated captions")
    parser.add_argument("--full", action="store_true", help="Run all checks + clean")
    parser.add_argument("--dry-run", action="store_true", default=True,
                        help="Dry-run mode (default: on). Use --no-dry-run to actually delete")
    parser.add_argument("--min-days", type=int, default=3, help="Minimum video age in days (default: 3)")
    parser.add_argument("--no-dry-run", action="store_false", dest="dry_run", help="Actually delete files")
    parser.add_argument("--json", action="store_true", help="Output as JSON")

    args = parser.parse_args()
    logging.basicConfig(level=logging.WARNING, format="%(levelname)s %(message)s")

    if args.clean_videos:
        deleted = clean_old_videos(min_days_old=args.min_days, dry_run=args.dry_run)
        if args.json:
            print(json.dumps(deleted, indent=2))
        else:
            if not deleted:
                print("No old videos to clean.")
                return 0
            action = "Would delete" if args.dry_run else "Deleted"
            total_mb = sum(d["size_mb"] for d in deleted)
            print(f"{action} {len(deleted)} files ({total_mb} MB total)")
            for d in deleted:
                print(f"  {d['file']} ({d['size_mb']}MB, {d['age_days']}d old)")
                if d.get("freed_bytes", 0) > 0:
                    print(f"    Freed: {d['freed_bytes'] / 1_048_576:.1f} MB")
        return 0

    report = run_full_audit()

    if args.clean_videos or args.full:
        cleanup = clean_old_videos(min_days_old=args.min_days, dry_run=args.dry_run)
        report["cleanup"] = cleanup

    if args.json:
        print(json.dumps(report, indent=2, default=str))
    else:
        print_report(report)

    return 1 if report["summary"].get("errors", 0) > 0 else 0


if __name__ == "__main__":
    raise SystemExit(main())
