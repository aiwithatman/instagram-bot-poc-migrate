#!/usr/bin/env python3
"""Unified publish CLI -- one script to rule all content types.

Usage:
    python publish.py scene <slug>           Scene reel (fight clip)
    python publish.py preset <name>          B-roll preset reel
    python publish.py gaming <slug>          Gaming spotlight post
    python publish.py story <subcommand>     Story post
    python publish.py batch <plan>           Batch publish (daily/big3/growth/smart)
    python publish.py list                   List available content
    python publish.py review <slug>          Review-only, don't publish

Flags (all subcommands):
    --no-review    Skip AI content review
    --dry-run      Print what would be done
    --json         Output as JSON
"""

from __future__ import annotations

import argparse
import importlib
import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

# Wrap stdout for Windows Unicode support
if hasattr(sys.stdout, 'buffer'):
    sys.stdout = open(sys.stdout.fileno(), mode='w', encoding='utf-8', buffering=1, closefd=False, errors='replace')

from dotenv import load_dotenv

from src.content_reviewer import ContentReviewer, ReviewReport
from src.scene_pool import SCENES
import src.growth.duplicate_check as _dc

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
logger = logging.getLogger(__name__)

load_dotenv(ROOT / ".env")

OWL = r"""
          /\_ /\
         (  O O  )
          \  V  /
          /_____\
        """


def _print_report(report: ReviewReport) -> None:
    print(OWL)
    status = "[PASS]" if report.passed else "[FAIL]"
    print(f"  {status}  |  Score: {report.score}/10")
    print(f"  {report.verdict}")
    if report.ai_notes:
        print(f"\n  AI: {report.ai_notes}")
    if report.details.get("technical_notes"):
        notes = report.details["technical_notes"]
        print(f"  Tech: {' | '.join(notes)}")
    if report.technical.get("file_size_mb"):
        t = report.technical
        print(f"  {t.get('width', '?')}x{t.get('height', '?')}  "
              f"|  {t.get('duration_s', 0):.0f}s  |  "
              f"{t.get('file_size_mb', 0)}MB")


def _run_script(name: str, extra_args: list[str] | None = None) -> int:
    script = ROOT / "scripts" / name
    if not script.exists():
        logger.error("Script not found: %s", script)
        return 1
    cmd = [sys.executable, str(script), *(extra_args or [])]
    logger.info("Running: %s", " ".join(str(c) for c in cmd))
    return subprocess.run(cmd, cwd=ROOT).returncode


def _check_cooldown(key: str, hours: int = 96) -> bool:
    used = _dc.recently_used_keys(hours=hours)
    if key in used:
        logger.info("Cooldown active for %s -- skipping (last used <%sh ago)", key, hours)
        return False
    return True


def _load_presets() -> dict:
    try:
        pr = importlib.import_module("scripts.publish_reel")
        return getattr(pr, "PRESETS", {})
    except Exception:
        return {}


def _load_gaming() -> dict:
    try:
        pg = importlib.import_module("scripts.publish_gaming_spotlight")
        return getattr(pg, "GAMING", {})
    except Exception:
        return {}


def _review_scene(reviewer: ContentReviewer, scene, video_path: str | None = None) -> ReviewReport:
    return reviewer.review_scene(
        scene_anime=scene.anime,
        scene_title=scene.text_overlay,
        search_query=scene.search_query,
        video_path=video_path,
    )


def cmd_list(args: argparse.Namespace) -> int:
    """List all available content."""
    print("\nSCENE REELS (fight clips)")
    print(f"{'Slug':<30} {'Anime':<25} {'Scene':<40}")
    print("-" * 95)
    for slug, scene in sorted(SCENES.items()):
        print(f"{slug:<30} {scene.anime:<25} {scene.text_overlay:<40}")

    print("\nPRESET REELS (B-roll cards)")
    presets = _load_presets()
    for name, p in sorted(presets.items()):
        print(f"  {name:<25} {p['title'][:60]}")

    print("\nGAMING SPOTLIGHTS")
    gaming = _load_gaming()
    for slug, entry in sorted(gaming.items()):
        print(f"  {slug:<30} {entry['title'][:60]}")

    print("\nBATCH PLANS: daily | big3 | growth | smart | focused")
    return 0


def cmd_review(args: argparse.Namespace) -> int:
    """Review content without publishing."""
    reviewer = ContentReviewer()

    if args.type == "scene":
        scene = SCENES.get(args.slug)
        if not scene:
            logger.error("Unknown scene: %s", args.slug)
            return 1
        report = _review_scene(reviewer, scene, getattr(args, 'video', None))
    elif args.type == "gaming":
        GAMING = _load_gaming()
        entry = GAMING.get(args.slug)
        if not entry:
            logger.error("Unknown gaming: %s", args.slug)
            return 1
        report = reviewer.review_gaming(
            game=args.slug,
            title=entry.get("title", ""),
            summary=entry.get("summary", ""),
            video_path=getattr(args, 'video', None),
        )
    else:
        logger.error("Review type must be 'scene' or 'gaming'")
        return 1

    _print_report(report)
    if args.json:
        print(json.dumps({
            "passed": report.passed, "score": report.score, "verdict": report.verdict,
        }))
    return 0 if report.passed else 1


def cmd_scene(args: argparse.Namespace) -> int:
    """Publish a scene reel with review."""
    slug = args.slug
    scene = SCENES.get(slug)
    if not scene:
        logger.error("Unknown scene slug: %s", slug)
        return 1

    if not args.no_cooldown and not _check_cooldown(f"scene:{slug}"):
        return 0

    print(f"\nScene: {scene.anime} -- {scene.text_overlay}")

    script_args = [slug]
    if args.dry_run:
        script_args.append("--dry-run")
    if getattr(args, 'keep_video', False):
        script_args.append("--keep-video")
    if getattr(args, 'music', None):
        script_args.extend(["--music", args.music])
    if getattr(args, 'tts', False):
        script_args.append("--tts")
    if getattr(args, 'hook', None):
        script_args.extend(["--hook", args.hook])

    # Review step: download -> review -> publish (if pass)
    if not args.dry_run and not getattr(args, 'no_review', False):
        reviewer = ContentReviewer()
        video_path = getattr(args, 'video', None)

        if video_path and Path(video_path).exists():
            print("  Reviewing existing video...")
            report = _review_scene(reviewer, scene, video_path)
        else:
            tmpdir = Path(tempfile.mkdtemp(prefix="review_"))
            try:
                psr = importlib.import_module("scripts.publish_scene_reel")
                print("  Downloading for review...")
                dl_path = psr.download_scene(scene, tmpdir)
                print("  Reviewing downloaded video...")
                report = _review_scene(reviewer, scene, str(dl_path))
            finally:
                shutil.rmtree(tmpdir, ignore_errors=True)

        _print_report(report)
        if not report.passed:
            logger.warning("Content review FAILED -- aborting publish")
            return 1
        logger.info("Content review passed -- proceeding")

    return _run_script("publish_scene_reel.py", script_args)


def cmd_preset(args: argparse.Namespace) -> int:
    """Publish a preset B-roll reel."""
    PRESETS = _load_presets()
    name = args.name
    if name not in PRESETS:
        logger.error("Unknown preset: %s", name)
        return 1

    if not args.no_cooldown and not _check_cooldown(f"preset:{name}"):
        return 0

    preset = PRESETS[name]
    print(f"\nPreset: {preset['title']}")

    if not args.dry_run and not args.no_review:
        reviewer = ContentReviewer()
        report = reviewer.review_scene(
            scene_anime=name,
            scene_title=preset.get("title", ""),
            search_query=preset.get("search", ""),
        )
        _print_report(report)
        if not report.passed:
            logger.warning("Content review FAILED -- aborting")
            return 1
        logger.info("Content review passed")

    return _run_script("publish_reel.py", ["--preset", name] + (["--dry-run"] if args.dry_run else []))


def cmd_gaming(args: argparse.Namespace) -> int:
    """Publish a gaming spotlight post."""
    GAMING = _load_gaming()
    slug = args.slug
    if slug not in GAMING:
        logger.error("Unknown gaming slug: %s", slug)
        return 1

    entry = GAMING[slug]
    print(f"\nGaming: {entry['title']}")

    if not args.dry_run and not args.no_review:
        reviewer = ContentReviewer()
        report = reviewer.review_gaming(
            game=slug,
            title=entry.get("title", ""),
            summary=entry.get("summary", ""),
        )
        _print_report(report)
        if not report.passed:
            logger.warning("Content review FAILED -- aborting")
            return 1
        logger.info("Content review passed")

    return _run_script("publish_gaming_spotlight.py", ["--slug", slug] + (["--dry-run"] if args.dry_run else []))


def cmd_story(args: argparse.Namespace) -> int:
    """Publish a story post."""
    print("Publishing story...")
    script_args = []
    if args.preset:
        script_args.extend(["--preset", args.preset])
    elif args.rss_index is not None:
        script_args.extend(["--rss-index", str(args.rss_index)])
    elif args.gaming_slug:
        script_args.extend(["--gaming-slug", args.gaming_slug])
    elif args.image:
        script_args.extend(["--image", args.image])
    if args.with_music:
        script_args.append("--with-music")
    if args.dry_run:
        script_args.append("--dry-run")
    return _run_script("publish_story.py", script_args)


def cmd_batch(args: argparse.Namespace) -> int:
    """Run a batch publish plan."""
    plan = args.plan
    script_map = {
        "daily": "run_daily_batch.py",
        "big3": "publish_new_big3_batch.py",
        "growth": "publish_growth_batch.py",
        "smart": "publish_smart_batch.py",
        "focused": "publish_focused_batch.py",
    }
    script = script_map.get(plan)
    if not script:
        logger.error("Unknown batch plan: %s", plan)
        return 1

    print(f"\nBatch plan: {plan}")
    script_args = ["--dry-run"] if args.dry_run else []
    if plan == "big3" and getattr(args, 'delay', None):
        script_args.extend(["--delay", str(args.delay)])
    return _run_script(script, script_args)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Unified publish CLI",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog=__doc__,
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_list = sub.add_parser("list", help="List all available content")

    p_scene = sub.add_parser("scene", help="Publish a scene reel")
    p_scene.add_argument("slug")
    p_scene.add_argument("--video")
    p_scene.add_argument("--music")
    p_scene.add_argument("--tts", action="store_true")
    p_scene.add_argument("--hook")
    p_scene.add_argument("--keep-video", action="store_true")
    p_scene.add_argument("--no-review", action="store_true")
    p_scene.add_argument("--no-cooldown", action="store_true")
    p_scene.add_argument("--dry-run", action="store_true")
    p_scene.add_argument("--json", action="store_true")

    p_preset = sub.add_parser("preset", help="Publish a B-roll preset reel")
    p_preset.add_argument("name")
    p_preset.add_argument("--no-review", action="store_true")
    p_preset.add_argument("--no-cooldown", action="store_true")
    p_preset.add_argument("--dry-run", action="store_true")

    p_gaming = sub.add_parser("gaming", help="Publish a gaming spotlight post")
    p_gaming.add_argument("slug")
    p_gaming.add_argument("--no-review", action="store_true")
    p_gaming.add_argument("--dry-run", action="store_true")

    p_story = sub.add_parser("story", help="Publish a story post")
    p_story.add_argument("--preset")
    p_story.add_argument("--rss-index", type=int)
    p_story.add_argument("--gaming-slug")
    p_story.add_argument("--image")
    p_story.add_argument("--with-music", action="store_true")
    p_story.add_argument("--dry-run", action="store_true")

    p_batch = sub.add_parser("batch", help="Run a batch publish plan")
    p_batch.add_argument("plan", choices=["daily", "big3", "growth", "smart", "focused"])
    p_batch.add_argument("--delay", type=int, default=300)
    p_batch.add_argument("--dry-run", action="store_true")

    p_review = sub.add_parser("review", help="Review content without publishing")
    p_review.add_argument("type", choices=["scene", "gaming"])
    p_review.add_argument("slug")
    p_review.add_argument("--video")
    p_review.add_argument("--json", action="store_true")

    args = parser.parse_args()

    cmd_map = {
        "list": cmd_list, "scene": cmd_scene, "preset": cmd_preset,
        "gaming": cmd_gaming, "story": cmd_story, "batch": cmd_batch,
        "review": cmd_review,
    }

    handler = cmd_map.get(args.command)
    if not handler:
        parser.print_help()
        return 1

    try:
        return handler(args)
    except KeyboardInterrupt:
        logger.info("Interrupted")
        return 130
    except Exception as e:
        logger.error("Unhandled error: %s", e, exc_info=True)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
