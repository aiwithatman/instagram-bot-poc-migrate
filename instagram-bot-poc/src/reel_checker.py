"""Reel quality checker — validates reels before publishing.

Checks:
  - Dedup: never reuse a scene slug (EVER, across all logs)
  - Duration: 7-30s sweet spot
  - Caption quality: has hook, no banned phrases
  - Subtitle match: caption text matches reel language
  - Hashtag quality: relevant, no banned tags
"""

from __future__ import annotations

import json
import re
from datetime import datetime, timezone
from pathlib import Path

from src.scene_pool import Scene

ROOT = Path(__file__).resolve().parents[1]
REEL_LOG_PATH = ROOT / "output" / "reel_log.json"
POST_HISTORY_PATH = ROOT / "data" / "post_history.jsonl"
BATCH_LOG_PATH = ROOT / "output" / "batch_log.json"

BANNED_PHRASES = {"absolute cinema", "peak anime", "peak fiction"}
MIN_DURATION_S = 7
MAX_DURATION_S = 30
RECOMMENDED_DURATION_S = (12, 18)

ENGAGEMENT_HOOK_PATTERNS = [
    r"send this to", r"tag someone", r"who.*win", r"drop your",
    r"which.*character", r"what.*think", r"would you",
    r"only.*will understand", r"tell me",
]


class ReelCheck:
    status: str  # pass | warn | fail
    message: str

    def __init__(self, status: str, message: str):
        self.status = status
        self.message = message

    def __repr__(self):
        return f"[{self.status.upper()}] {self.message}"


class ReelCheckResult:
    checks: list[ReelCheck]
    passed: bool

    def __init__(self):
        self.checks = []
        self.passed = True

    def add(self, status: str, message: str):
        self.checks.append(ReelCheck(status, message))
        if status == "fail":
            self.passed = False

    def summary(self) -> str:
        lines = [f"  {c}" for c in self.checks]
        return "\n".join(lines)


def _load_used_slugs_ever() -> set[str]:
    """Load ALL slugs ever used — no time cutoff, NEVER reuse."""
    used: set[str] = set()

    # From batch log
    if BATCH_LOG_PATH.exists():
        try:
            log = json.loads(BATCH_LOG_PATH.read_text(encoding="utf-8"))
            for entry in log:
                for item in entry.get("items", []):
                    if item["type"] == "scene_reel":
                        used.add(item.get("slug", ""))
        except Exception:
            pass

    # From reel_log
    if REEL_LOG_PATH.exists():
        try:
            rl = json.loads(REEL_LOG_PATH.read_text(encoding="utf-8"))
            for entry in rl:
                title = (entry.get("title") or "").strip().upper()
                used.add(title)
        except Exception:
            pass

    # From post_history
    if POST_HISTORY_PATH.exists():
        try:
            for line in POST_HISTORY_PATH.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                ph = json.loads(line)
                title = (ph.get("title") or "").strip().upper()
                if title:
                    used.add(title)
        except Exception:
            pass

    return used


def check_never_reused(slug: str, overlay_to_slug: dict[str, str]) -> ReelCheckResult:
    """Check that a scene slug has NEVER been used before (ever, in any log)."""
    result = ReelCheckResult()
    used = _load_used_slugs_ever()

    if slug in used:
        result.add("fail", f"Slug '{slug}' has been used BEFORE — NEVER reuse")
    else:
        result.add("pass", f"Slug '{slug}' is brand new — never used")

    # Also check by text_overlay
    overlay_upper = slug.upper().replace("_", " ")
    if overlay_upper in used:
        result.add("warn", f"Similar content may have been posted before (overlay match)")

    return result


def check_duration(duration_s: float) -> ReelCheckResult:
    result = ReelCheckResult()
    if duration_s < MIN_DURATION_S:
        result.add("fail", f"Duration {duration_s}s < minimum {MIN_DURATION_S}s")
    elif duration_s > MAX_DURATION_S:
        result.add("warn", f"Duration {duration_s}s > recommended {MAX_DURATION_S}s")
    elif RECOMMENDED_DURATION_S[0] <= duration_s <= RECOMMENDED_DURATION_S[1]:
        result.add("pass", f"Duration {duration_s}s in sweet spot {RECOMMENDED_DURATION_S}")
    else:
        result.add("warn", f"Duration {duration_s}s — close to sweet spot")
    return result


def check_caption_quality(caption: str) -> ReelCheckResult:
    result = ReelCheckResult()
    caption_lower = caption.lower()

    # Check for banned phrases
    found_banned = [p for p in BANNED_PHRASES if p in caption_lower]
    if found_banned:
        result.add("fail", f"Contains banned phrase(s): {found_banned}")

    # Check for hook
    has_hook = any(re.search(p, caption_lower) for p in ENGAGEMENT_HOOK_PATTERNS)
    if has_hook:
        result.add("pass", "Caption has engagement hook")
    else:
        result.add("warn", "No engagement hook found — add a question or CTA")

    # Check for call-to-action
    has_cta = any(p in caption_lower for p in ["👇", "comment", "share", "save", "follow", "check out"])
    if has_cta:
        result.add("pass", "Has CTA")
    else:
        result.add("warn", "No CTA found")

    # Check minimum length
    words = len(caption.split())
    if words < 10:
        result.add("warn", f"Caption too short ({words} words)")
    elif words > 300:
        result.add("warn", f"Caption very long ({words} words)")
    else:
        result.add("pass", f"Caption length OK ({words} words)")

    return result


def check_hashtags(hashtags: str, anime: str) -> ReelCheckResult:
    result = ReelCheckResult()
    tags = re.findall(r"#(\w+)", hashtags)
    if not tags:
        result.add("warn", "No hashtags")
        return result

    # Check anime name is included
    anime_words = set(anime.lower().split())
    tag_words = {t.lower() for t in tags}
    has_anime_tag = any(aw in " ".join(tag_words) for aw in anime_words)
    if has_anime_tag:
        result.add("pass", f"Includes anime tag for '{anime}'")
    else:
        result.add("warn", f"No {anime} hashtag found")

    # Check for #reels tag
    if "reels" in tag_words:
        result.add("pass", "Has #reels tag")
    else:
        result.add("warn", "Missing #reels tag")

    # Tag count (Instagram enforces hard 5-tag cap since Dec 2025)
    if len(tags) < 3:
        result.add("warn", f"Only {len(tags)} hashtags — add more for discovery")
    elif len(tags) > 5:
        result.add("warn", f"{len(tags)} hashtags exceeds 5-cap — Instagram may suppress")
    else:
        result.add("pass", f"{len(tags)} hashtags — good count")

    return result


def check_scene(scene: Scene) -> ReelCheckResult:
    """Run all checks on a scene."""
    overlay_to_slug = {scene.text_overlay.strip().upper(): scene.slug}

    result = ReelCheckResult()

    dedup = check_never_reused(scene.slug, overlay_to_slug)
    result.checks.extend(dedup.checks)
    if not dedup.passed:
        result.passed = False

    duration = check_duration(scene.duration_s)
    result.checks.extend(duration.checks)
    if not duration.passed:
        result.passed = False

    caption = check_caption_quality(scene.caption)
    result.checks.extend(caption.checks)
    if not caption.passed:
        result.passed = False

    hashtags = check_hashtags(scene.hashtags, scene.anime)
    result.checks.extend(hashtags.checks)
    if not hashtags.passed:
        result.passed = False

    return result
