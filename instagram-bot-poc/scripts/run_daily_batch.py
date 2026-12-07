"""Run one daily batch slot — 5-Division Strategy with content planner.

Divisions:
  Division 1 (Raw Clips): Raw anime clips, NO background music, original dialogue only
  Division 2 (Cards): Story/news cards with REAL anime OSTs (Bleach/Naruto/One Piece)
  Division 3 (Scene Packs): Scene packs with Brazilian phonk, 1/day
  Division 4 (Gaming): Gaming 1-2 posts after midnight (YouTube video or carousel)
  Division 5 (Bankai/TTS): Ad-hoc ONLY, NOT scheduled, NOT in planner

Flow:
  1. Refresh trending anime cache from AniList
  2. Auto-discover new scenes from recently aired episodes
  3. Content planner picks best scenes per slot -> daily_plan.json
  4. Read plan for this slot, inject scenes into SCENES dict
  5. Call publish_scene_reel.py to download + render + publish
  6. Clean up temp files immediately after each publish

Usage:
    .\.venv\Scripts\python.exe scripts\run_daily_batch.py morning
    .\.venv\Scripts\python.exe scripts\run_daily_batch.py afternoon
    .\.venv\Scripts\python.exe scripts\run_daily_batch.py evening
    .\.venv\Scripts\python.exe scripts\run_daily_batch.py late
"""
from __future__ import annotations

import json
import logging
import random
import subprocess
import sys
import time
from datetime import datetime, timedelta, timezone

IST = timezone(timedelta(hours=5, minutes=30))
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.batch_composer import SLOTS, RANDOM_DELAY_MINUTES, resolve_schedule
from src.content_reviewer import ContentReviewer, ReviewDecision, _anime_vs_gaming
from src.reel_checker import check_scene
from src.scene_pool import SCENES, Scene

_CATEGORY_DESCRIPTIONS = {
    "reveal": "This changes everything about {anime}. You need to see this.",
    "power_up": "The moment that broke the power scale. {anime} peaked here.",
    "fight": "This fight scene is why {anime} animation is unmatched. Every frame is art.",
    "comedy": "The timing in this {anime} scene is perfection. Comedy gold.",
    "sad": "This {anime} scene hits different every rewatch. Emotional damage.",
    "thriller": "The tension in this {anime} scene is unbearable. Masterclass in suspense.",
    "meta": "A scene that redefined what {anime} could be. Layers of meaning.",
    "misc": "The moment that made everyone pause. {anime} at its finest.",
}

# DM-share-focused captions — "Would someone send this to a friend?"
_CAPTION_TEMPLATES = [
    "Send this to someone who needs to see it 🔥\n\n{description}\n\nSave for later 📌",
    "Drop this in your group chat RIGHT NOW 💀\n\n{description}\n\nWhich {anime} moment hits hardest? 👇",
    "Tag someone who cried during this scene 😭\n\n{description}\n\nSave for later 📌",
    "Your friend NEEDS to see this. Send it. 🔥\n\n{description}\n\nWhat's your #1 {anime} moment?",
    "This scene lives rent free in my head 🧠\n\n{description}\n\nShare with a fellow {anime} fan 👇",
    "POV: You just witnessed the greatest {anime} moment ever 🔥\n\n{description}\n\nSave for later 📌",
    "If this doesn't give you chills, check your pulse 🥶\n\n{description}\n\nWhich moment surprised you most? 👇",
    "The animation in this scene is UNMATCHED 🎬\n\n{description}\n\nTag an {anime} fan who gets it 👇",
]

load_dotenv(ROOT / ".env")
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

_reviewer: ContentReviewer | None = None
DAILY_PLAN_PATH = ROOT / "output" / "daily_plan.json"
_FORCE_DUP = False


def _get_reviewer() -> ContentReviewer:
    global _reviewer
    if _reviewer is None:
        _reviewer = ContentReviewer()
    return _reviewer


def _inject_scene(slug: str, scene_data: dict) -> None:
    """Register a scene from the content plan into SCENES for publish_scene_reel.py."""
    if slug in SCENES:
        return
    anime = scene_data.get("anime", "Unknown")
    hook = scene_data.get("hook", slug.upper().replace("_", " "))
    anime_tag_raw = anime.lower().replace(" ", "_").replace(":", "").replace("'", "")
    anime_tag = f"#{anime_tag_raw}"
    import random as _rnd
    category = scene_data.get("category", "misc")
    description = _CATEGORY_DESCRIPTIONS.get(category, _CATEGORY_DESCRIPTIONS["misc"]).format(anime=anime)
    template = _rnd.choice(_CAPTION_TEMPLATES)
    generated_caption = template.format(description=description, anime=anime)

    SCENES[slug] = Scene(
        slug=slug,
        anime=anime,
        search_query=scene_data.get("search_query", ""),
        trim_start_s=scene_data.get("trim_start_s", 5),
        duration_s=scene_data.get("duration_s", 15),
        text_overlay=hook,
        caption=scene_data.get("caption", generated_caption),
        hashtags=scene_data.get("hashtags", ""),
        notes=scene_data.get("notes", "Planned by content_planner"),
        url_override=scene_data.get("url_override"),
        fallback_queries=scene_data.get("fallback_queries"),
        match_require=scene_data.get("match_require"),
        category=scene_data.get("category", "misc"),
    )


def _quality_check_reel(slug: str, scene) -> bool:
    result = check_scene(scene)
    print(f"  [CHECK] Quality check for '{slug}':")
    print(result.summary())
    if not result.passed:
        print(f"  [CHECK] {slug} FAILED — skipping")
        return False
    return True


def _review_before_publish(slug: str, scene) -> bool:
    reviewer = _get_reviewer()
    is_gaming = _anime_vs_gaming(scene.anime) == "gaming"
    if is_gaming:
        report = reviewer.review_gaming(game=scene.anime, title=scene.text_overlay, summary=scene.caption)
        decision, reason = reviewer.review_and_decide(report, is_shonen=False)
    else:
        report = reviewer.review_scene(
            scene_anime=scene.anime,
            scene_title=scene.text_overlay,
            search_query=scene.search_query,
            category=getattr(scene, 'category', 'misc'),
        )
        decision, reason = reviewer.review_and_decide(report, is_shonen=True)
    status = {ReviewDecision.APPROVE: "APPROVE", ReviewDecision.REJECT: "REJECT", ReviewDecision.MANUAL: "MANUAL"}.get(decision, "MANUAL")
    print(f"  [REVIEW] {slug}: {status} ({reason})")
    return decision != ReviewDecision.REJECT


def _run_script(script_name: str, *args: str) -> bool:
    python = str(ROOT / ".venv" / "Scripts" / "python.exe")
    script = str(ROOT / "scripts" / script_name)
    cmd = [python, script, *args]
    print(f"  Running: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=False)
    if result.returncode != 0:
        print(f"  FAILED (exit={result.returncode})")
        return False
    return True


def _cleanup_scene_files(slug: str) -> None:
    """Remove all temp files for this scene immediately after publish."""
    deleted = 0
    for pattern in [f"output/{slug}_raw.*", f"output/{slug}_reel.mp4",
                    f"output/{slug}_tts.*", f"output/{slug}_subs.*"]:
        for f in ROOT.glob(pattern):
            f.unlink(missing_ok=True)
            deleted += 1
    if deleted:
        print(f"  Cleaned up {deleted} temp file(s) for '{slug}'")


def _publish_reel(slug: str, order_time: str | None = None) -> bool:
    """Division 2: Download, render, publish, cleanup."""
    scene = SCENES.get(slug)
    if not scene:
        print(f"  [REEL] Scene '{slug}' not found — skipping")
        return False

    if not _quality_check_reel(slug, scene):
        return False
    if not _review_before_publish(slug, scene):
        return False

    # Download and render at schedule time
    ok = _run_script("publish_scene_reel.py", slug)
    if not ok and _FORCE_DUP:
        print(f"  Retrying {slug} with --force-duplicate...")
        ok = _run_script("publish_scene_reel.py", slug, "--force-duplicate")
    if ok:
        _log_reel_publish(slug, scene, order_time=order_time)

    # Cleanup immediately after
    _cleanup_scene_files(slug)

    return ok


def _log_reel_publish(slug: str, scene, order_time: str | None = None) -> None:
    # Already logged by publish_scene_reel.py -> log_reel() with slug + media_id
    pass


def _publish_viral_reel(video_path: Path, category: str) -> bool:
    """Publish a viral pipeline video as a Reel."""
    try:
        from src.client import InstagramPublisher
        from src.config import Settings
        from src.publish_pipeline import PublishMeta, publish_with_guards
        from src.reel_log import log_reel

        settings = Settings.from_env()
        publisher = InstagramPublisher(
            access_token=settings.meta_access_token,
            ig_user_id=settings.ig_user_id,
            api_version=settings.graph_api_version,
        )

        cat_label = category.replace("_", " ").title()
        caption = (
            f"Best {cat_label} moments in anime 🔥\n\n"
            f"Which anime has the hardest {cat_label}? Drop your pick below 👇\n\n"
            f"Save for later 📌\n\n"
            f"#anime #animeedit #fyp #animecompilation"
        )

        from src.media.video_hosting import host_video_public
        video_bytes = video_path.read_bytes()
        container_id = ""
        media_id = ""

        if not settings.meta_access_token.startswith("IGA"):
            result = publisher.publish_reel_resumable(
                caption=caption, video_bytes=video_bytes, media_type="REELS"
            )
            container_id = result.container_id
            media_id = result.media_id
        else:
            with host_video_public(video_path, video_bytes=video_bytes, name=video_path.stem) as video_url:
                container_id = publisher.create_media_container(
                    caption=caption, video_url=video_url, media_type="REELS"
                )
                publisher.wait_for_container(container_id, timeout_seconds=120)
                media_id = publisher.publish_container(container_id)

        import subprocess as _sp
        _dur = 15
        try:
            _ffprobe_r = _sp.run(["ffprobe", "-i", str(video_path), "-show_entries", "format=duration", "-v", "quiet", "-print_format", "json"], capture_output=True, text=True)
            _dur = int(float(json.loads(_ffprobe_r.stdout)["format"]["duration"]))
        except Exception:
            pass
        log_reel(media_id=media_id, slug=f"viral_{category}", anime="Compilation", title=f"Viral {cat_label}", caption=caption, duration_s=_dur)
        video_path.unlink(missing_ok=True)
        print(f"  Viral reel published! media_id={media_id}")
        return True
    except Exception as exc:
        print(f"  [WARN] Viral publish failed: {exc}")
        return False


def _refresh_trending_cache() -> None:
    try:
        from src.content.anilist import fetch_trending_anime
        trending = fetch_trending_anime()
        titles = [a["title"] for a in trending if a.get("title")]
        (ROOT / "data" / "trending_anime_cache.json").write_text(
            json.dumps({"trending": titles, "updated": datetime.now(IST).isoformat()}, indent=2), encoding="utf-8")
        print(f"  Trending cache: {len(titles)} anime")
    except Exception as exc:
        print(f"  Trending cache refresh skipped: {exc}")


def _run_auto_discovery() -> None:
    try:
        from src.content_planner import run_auto_discovery
        result = run_auto_discovery()
        recent = result.get("recent_episode_scenes", [])
        new_anime = result.get("new_trending_anime", [])
        if recent or new_anime:
            print(f"  Auto-discovered: {len(recent)} new scenes, {len(new_anime)} new anime")
    except Exception as exc:
        print(f"  Auto-discovery skipped: {exc}")


def main() -> int:
    valid = {s["label"] for s in SLOTS}
    global _FORCE_DUP
    _FORCE_DUP = "--force-duplicate" in sys.argv
    args = [a for a in sys.argv[1:] if a not in ("--force-duplicate", "--no-delay")]
    if not args or args[0] not in valid:
        print(f"Usage: {sys.argv[0]} morning|afternoon|evening|late [--force-duplicate] [--dry-run] [--no-delay]")
        return 1
    no_delay = "--no-delay" in args

    slot_label = args[0]
    dry_run = "--dry-run" in args

    if not dry_run and not no_delay:
        max_delay = RANDOM_DELAY_MINUTES.get(slot_label, 90)
        delay_s = random.randint(0, max_delay * 60)
        if delay_s > 10:
            scheduled_time = resolve_schedule(slot_label)
            print(f"  Random delay: {delay_s // 60}m{delay_s % 60}s (up to {max_delay}m)")
            print(f"  Scheduled for: {scheduled_time.strftime('%H:%M')}")
            time.sleep(delay_s)

    # ---- PHASE 0: TOKEN VALIDATION + METRICS ----------------------------
    if not dry_run:
        try:
            from src.config import Settings
            import urllib.request as _urllib
            _s = Settings.from_env()
            _probe = _urllib.urlopen(
                f"https://graph.facebook.com/{_s.graph_api_version}/me?fields=id&access_token={_s.meta_access_token}",
                timeout=10,
            )
            if _probe.status != 200:
                raise RuntimeError("Token probe returned non-200")
            print("  Token validated OK")
        except Exception as _te:
            print(f"  [FATAL] Meta access token is INVALID: {_te}")
            print(f"  Update META_ACCESS_TOKEN in .env and retry")
            return 1

    if not dry_run:
        try:
            from src.scene_scorer import update_scene_metrics
            update_scene_metrics()
        except Exception as exc:
            print(f"  Metrics update skipped: {exc}")

    # ---- PHASE 1: RESEARCH + PLAN ---------------------------------------
    _refresh_trending_cache()
    _run_auto_discovery()

    from src.content_planner import plan_daily_content, load_used_slugs
    plan = plan_daily_content()
    slots = plan.get("slots", {})
    scenes = slots.get(slot_label, [])
    today = plan.get("date", "?")
    print(f"\n  Plan: {today} — {slot_label}: {len(scenes)} scene(s)")

    # NOTE: bankai fallback removed — bankai content is Div 5 ONLY (ad-hoc)
    # Div 1/2/3 must never auto-queue bankai scenes
    if not scenes:
        print(f"  No scenes from planner for '{slot_label}' — skipping")

    # ── PHASE 2: INJECT SCENES ────────────────────────────────────────
    for sc in scenes:
        _inject_scene(sc["slug"], sc)

    if dry_run:
        print(f"\n{'='*60}")
        print(f"  DRY RUN — skipping publish for all divisions")
        print(f"{'='*60}")
        print(f"  Would run {len(scenes)} reel(s) in DIVISION 1 (raw clips)")
        for sc in scenes:
            print(f"    - {sc['slug']} ({sc.get('anime', '?')})")
        from src.batch_composer import SLOT_CARD_COUNTS
        cc = SLOT_CARD_COUNTS.get(slot_label, 0)
        if cc:
            print(f"  Would run DIVISION 2: updates card (x{cc})")
        try:
            from src.scene_pack import get_random_pack_scene
            from src.content_planner import load_used_slugs as _pu
            pack = get_random_pack_scene(exclude_slugs=_pu())
            if pack:
                print(f"  Would run DIVISION 3: scene pack — {pack.title} ({pack.anime})")
        except Exception:
            pass
        print(f"\n[v] Dry-run '{slot_label}' complete")
        return 0

    # ── PHASE 3: EXECUTE ──────────────────────────────────────────────
    published_count = 0
    print(f"\n{'='*60}")
    print(f"  DIVISION 1 — RAW CLIPS: {slot_label}")
    print(f"{'='*60}\n")

    for sc in scenes:
        slug = sc["slug"]
        order_time = sc.get("order_time")
        print(f"\n--- REEL: {slug} ---")
        if not _publish_reel(slug, order_time=order_time):
            print(f"  [WARN] Reel '{slug}' failed, continuing")
            continue
        published_count += 1

    # ── DIVISION 2: UPDATES CARD (with anime OSTs) ────────────────────
    from src.batch_composer import SLOT_CARD_COUNTS
    card_count = SLOT_CARD_COUNTS.get(slot_label, 0)
    if card_count > 0:
        print(f"\n{'='*60}")
        print(f"  DIVISION 2 — UPDATES CARD: {slot_label}")
        print(f"{'='*60}\n")
        try:
            dedup_file = ROOT / "data" / "used_card_titles.json"
            print(f"\n--- Generating & publishing updates card with music ---")
            if dedup_file.exists():
                used = json.loads(dedup_file.read_text(encoding="utf-8"))
                print(f"  All-time dedup: {len(used)} titles used previously")
            args_list = [f"--exclude-file={dedup_file}"]
            if dry_run:
                args_list.append("--dry-run")
            ok = _run_script("publish_updates_card.py", *args_list)
            if ok:
                published_count += 1
            else:
                print(f"  [WARN] Updates card failed, continuing")
        except Exception as exc:
            print(f"  [WARN] Updates card phase failed: {exc}")

    # ── DIVISION 3: SCENE PACK REEL ────────────────────────────────
    try:
        from src.scene_pack import get_random_pack_scene
        from src.content_planner import load_used_slugs as _pack_used
        used = _pack_used()
        pack_scene = get_random_pack_scene(exclude_slugs=used)
        if pack_scene:
            print(f"\n{'='*60}")
            print(f"  DIVISION 3 — SCENE PACK: {pack_scene.title} ({pack_scene.anime})")
            print(f"{'='*60}")
            if not dry_run:
                result = subprocess.run(
                    [sys.executable, str(ROOT / "scripts" / "publish_scene_pack.py"),
                     "--slug", pack_scene.slug],
                    capture_output=True, text=True, timeout=600,
                )
                print(result.stdout[-500:] if result.stdout else "")
                if result.returncode != 0:
                    print(f"  [WARN] Scene pack publish failed: {(result.stderr or '')[-300:]}")
                else:
                    published_count += 1
            else:
                print(f"  Would publish scene pack: {pack_scene.title}")
        else:
            print(f"\n  DIVISION 3 — skipped (all scene pack scenes used)")
    except Exception as exc:
        print(f"  [WARN] Division 3 failed: {exc}")

    if not dry_run:
        import time as _time
        cutoff = _time.time() - (7 * 86400)
        cleaned = 0
        for pattern in ["output/*_reel.mp4", "output/story_*.jpg", "output/story_*.mp4", "output/news_*.jpg"]:
            for f in ROOT.glob(pattern):
                if f.stat().st_mtime < cutoff:
                    f.unlink(missing_ok=True)
                    cleaned += 1
        if cleaned:
            print(f"  Cleaned up {cleaned} old file(s)")

    print(f"\n[v] Batch '{slot_label}' complete — {published_count} post(s) published")
    if published_count == 0 and scenes:
        print(f"  [ERROR] All {len(scenes)} planned post(s) failed — check logs above")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())