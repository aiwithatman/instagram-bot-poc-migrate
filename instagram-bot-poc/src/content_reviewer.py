"""AI-powered content reviewer that validates anime scene & gaming content before publishing.

Uses Gemini to verify:
- Scene reels: actual anime footage, major fight/power reveal, shonen epicness
- Gaming: legit RPG moment, pro-gamer perspective, quality
- Technical: resolution, audio, duration via ffprobe

Usage:
    reviewer = ContentReviewer()
    report = reviewer.review_scene("ichigo_bankai")
    report = reviewer.review_gaming("elden_ring")
    decision = reviewer.review_and_decide(report)  # "approve" | "reject" | "manual"
"""

from __future__ import annotations

import json
import logging
import os
import re
import subprocess
import sys
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.gemini_client import _call as gemini_call, configure as gemini_configure
from src.config import Settings


_SHONEN_SERIES = {
    "one piece", "naruto", "bleach", "dragon ball", "jujutsu kaisen", "demon slayer",
    "my hero academia", "attack on titan", "black clover", "hunter x hunter",
    "one punch man", "mob psycho 100", "chainsaw man", "dandadan", "solo leveling",
    "kaiju no 8", "mashle", "frieren", "dr stone", "rezero", "vinland saga",
    "death note", "fullmetal alchemist", "code geass", "gurren lagann",
    "kimetsu no yaiba", "boruto", "tensura", "classroom of the elite",
}

_RPG_GAMES = {
    "elden ring", "dark souls", "bloodborne", "sekiro", "demon souls", "lies of p",
    "baldurs gate", "divinity original sin", "the witcher", "skyrim", "fallout",
    "cyberpunk 2077", "red dead redemption", "god of war", "zelda", "final fantasy",
    "dragon quest", "persona", "metaphor refantazio", "black myth wukong",
    "ghost of tsushima", "starfield", "kingdom come", "mass effect", "dragon age",
    "nier automata", "nier replicant", "nier", "octopath traveler", "sea of stars",
    "chrono trigger", "xenoblade", "fire emblem", "palworld", "hogwarts legacy",
    "alan wake", "control", "grand theft auto", "gta", "uncharted", "spider man",
    "spiderman", "ac shadows", "assassins creed shadows", "ghost of tsushima",
}


@dataclass
class ReviewReport:
    passed: bool
    score: float
    verdict: str
    details: dict[str, Any] = field(default_factory=dict)
    technical: dict[str, Any] = field(default_factory=dict)
    ai_notes: str = ""


class ReviewDecision(Enum):
    APPROVE = "approve"
    REJECT = "reject"
    MANUAL = "manual"


def _get_settings() -> Settings:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
    return Settings.from_env()


def _ffprobe(path: str) -> dict[str, Any]:
    info: dict[str, Any] = {"file_size_mb": round(Path(path).stat().st_size / 1_048_576, 1)}
    try:
        import imageio_ffmpeg
        ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
        ffprobe = ffmpeg.replace("ffmpeg", "ffprobe")
    except Exception:
        ffprobe = "ffprobe"
    try:
        result = subprocess.run(
            [ffprobe, "-v", "quiet", "-print_format", "json", "-show_format", "-show_streams", path],
            capture_output=True, text=True, timeout=30,
        )
        data = json.loads(result.stdout)
        fmt = data.get("format", {})
        info["duration_s"] = float(fmt.get("duration", 0))
        info["bitrate_kbps"] = round(int(fmt.get("bit_rate", 0)) / 1000, 1)
        for s in data.get("streams", []):
            if s["codec_type"] == "video":
                info["width"] = s.get("width", 0)
                info["height"] = s.get("height", 0)
                info["codec"] = s.get("codec_name", "")
                info["fps"] = eval(s.get("r_frame_rate", "0/1"))
                info["pixel_format"] = s.get("pix_fmt", "")
            elif s["codec_type"] == "audio":
                info["audio_codec"] = s.get("codec_name", "")
                info["audio_channels"] = s.get("channels", 0)
                info["sample_rate"] = s.get("sample_rate", 0)
    except Exception as e:
        logger.warning("ffprobe failed: %s", e)
    return info


def _check_resolution(info: dict) -> tuple[float, str]:
    w, h = info.get("width", 0), info.get("height", 0)
    if w == 0 or h == 0:
        return 0.0, "could not detect resolution"
    aspect = max(w, h) / min(w, h) if min(w, h) > 0 else 0
    if h >= 720 and 1.5 <= aspect <= 2.0:
        return 1.0, f"{w}x{h} OK"
    if h >= 480:
        return 0.5, f"{w}x{h} acceptable"
    return 0.0, f"{w}x{h} too low"


def _check_duration(info: dict) -> tuple[float, str]:
    dur = info.get("duration_s", 0)
    if 15 <= dur <= 90:
        return 1.0, f"{dur:.0f}s OK"
    if 5 <= dur <= 120:
        return 0.5, f"{dur:.0f}s borderline"
    return 0.0, f"{dur:.0f}s bad duration"


def _check_audio(info: dict) -> tuple[float, str]:
    if info.get("audio_codec"):
        return 1.0, f"audio present ({info['audio_codec']})"
    return 0.0, "no audio stream"


def _anime_vs_gaming(label: str) -> str:
    """Determine if a label refers to anime or gaming content."""
    lower = label.lower()
    for game in _RPG_GAMES:
        if game in lower:
            return "gaming"
    return "anime"


class ContentReviewer:
    """Validates content authenticity and quality before publishing."""

    def __init__(self) -> None:
        self.settings = _get_settings()
        self._gemini_configured = False
        self._setup_gemini()

    def _setup_gemini(self) -> bool:
        key = os.environ.get("GEMINI_API_KEY", "") or ""
        if key:
            try:
                gemini_configure(key)
                self._gemini_configured = True
                return True
            except Exception as e:
                logger.warning("Gemini config failed: %s", e)
        return False

    def _probe_video(self, video_path: str) -> dict[str, Any]:
        return _ffprobe(video_path)

    def _technical_score(self, info: dict) -> tuple[float, list[str]]:
        checks = [_check_resolution, _check_duration, _check_audio]
        scores = []
        notes = []
        for check in checks:
            score, note = check(info)
            scores.append(score)
            notes.append(note)
        total = sum(scores) / len(scores) if scores else 0
        return total, notes

    def _ai_review_scene(
        self, anime: str, scene_title: str, search_query: str, video_title: str = "", video_desc: str = ""
    ) -> ReviewReport:
        """Use Gemini to validate this scene is authentic anime content."""
        prompt = f"""You are a 30-year anime veteran who has watched thousands of episodes. Your job is to verify an Instagram reel BEFORE it gets posted.

ANIME: {anime}
SCENE: {scene_title}
SEARCH QUERY USED: {search_query}
VIDEO TITLE: {video_title or "(unknown)"}
VIDEO DESCRIPTION: {video_desc[:500] if video_desc else "(unknown)"}

Rate this content on a scale of 0-10 where:
- 10 = Perfect authentic anime fight/power reveal clip from the actual show
- 7-9 = Good, authentic clip but minor quality concerns
- 5-6 = Acceptable but might not be the best representation
- 3-4 = Questionable — might be AMV, fan-made, reaction, or wrong scene
- 0-2 = FAIL — wrong anime, AMV, reaction video, gameplay, or non-canon content

Key checks:
1. Is the video ACTUALLY from this anime? (look at video title/description)
2. Is it a major FIGHT or POWER REVEAL? (not a slice-of-life scene, not an opening/ending)
3. Is it SHONEN? (battle shonen or seinen with action)
4. Would a long-time anime fan appreciate this?

Return ONLY a JSON object with no markdown formatting:
{{"score": <int 0-10>, "passed": <true/false>, "verdict": "<one-line verdict>", "notes": "<brief reasoning>"}}"""
        return self._call_gemini(prompt)

    def _ai_review_gaming(
        self, game: str, title: str, summary: str
    ) -> ReviewReport:
        """Use Gemini to validate gaming content from a pro-gamer perspective."""
        prompt = f"""You are a professional gamer who has completed every major RPG since the 1990s. Your job is to validate gaming content BEFORE it gets posted.

GAME: {game}
POST TITLE: {title}
SUMMARY: {summary}

Rate this content on a scale of 0-10 where:
- 10 = Perfect — real RPG fans will love this, accurate game knowledge
- 7-9 = Good content but might miss some niche details
- 5-6 = Decent but generic
- 3-4 = Has inaccuracies or feels like surface-level research
- 0-2 = FAIL — wrong facts, doesn't understand the game

Key checks:
1. Is this actually about {game}? (no spoofs/fan games)
2. Are the facts/references accurate?
3. Would a real RPG fan find this interesting?
4. Is it a significant game moment/feature?

Return ONLY a JSON object with no markdown formatting:
{{"score": <int 0-10>, "passed": <true/false>, "verdict": "<one-line verdict>", "notes": "<brief reasoning>"}}"""
        return self._call_gemini(prompt)

    def _call_gemini(self, prompt: str) -> ReviewReport:
        if not self._gemini_configured:
            return ReviewReport(
                passed=True, score=5.0, verdict="SKIP (Gemini not configured)",
                details={"note": "Gemini API key missing — auto-passed"},
            )
        try:
            raw = gemini_call(prompt)
            raw = raw.strip().removeprefix("```json").removeprefix("```").removesuffix("```").strip()
            data = json.loads(raw)
            return ReviewReport(
                passed=data.get("passed", False),
                score=data.get("score", 5),
                verdict=data.get("verdict", "AI review unavailable"),
                details=data,
                ai_notes=data.get("notes", ""),
            )
        except Exception as e:
            logger.warning("Gemini review call failed: %s", e)
            return ReviewReport(
                passed=True, score=5.0, verdict=f"REVIEW FAILED ({e})",
                details={"error": str(e)},
            )

    def _scene_is_shonen(self, anime: str) -> tuple[bool, str]:
        lower = anime.lower()
        for series in _SHONEN_SERIES:
            if series in lower or lower in series:
                return True, f"shonen: {series}"
        return False, f"non-shonen or unknown: {anime}"

    def review_scene(
        self,
        scene_anime: str,
        scene_title: str,
        search_query: str,
        video_path: str | None = None,
        video_title: str = "",
        video_desc: str = "",
        category: str = "misc",
    ) -> ReviewReport:
        """Full review pipeline for a scene reel, category-aware."""
        tech_info = self._probe_video(video_path) if video_path else {}
        tech_score, tech_notes = self._technical_score(tech_info)

        is_shonen, shonen_note = self._scene_is_shonen(scene_anime)

        ai_report = self._ai_review_scene(scene_anime, scene_title, search_query, video_title, video_desc)

        combined_score = (ai_report.score * 0.5) + (tech_score * 10 * 0.3) + (5 * 0.2)
        if not is_shonen:
            combined_score *= 0.85

        passed = combined_score >= 5.0 and ai_report.passed

        return ReviewReport(
            passed=passed,
            score=round(combined_score, 1),
            verdict=f"{'PASS' if passed else 'FAIL'} ({combined_score:.1f}/10) — {ai_report.verdict}",
            details={
                "ai_score": ai_report.score,
                "tech_score": round(tech_score * 10, 1),
                "shonen": is_shonen,
                "shonen_note": shonen_note,
                "ai_verdict": ai_report.verdict,
                "ai_notes": ai_report.ai_notes,
                "technical_notes": tech_notes,
                "video_info": tech_info,
                "category": category,
            },
            technical=tech_info,
            ai_notes=ai_report.ai_notes,
        )

    def review_and_decide(
        self,
        report: ReviewReport,
        is_shonen: bool | None = None,
    ) -> tuple[ReviewDecision, str]:
        """Make auto-approve / auto-reject / manual-review decision from a review report.

        Args:
            report: The ReviewReport from review_scene() or review_gaming().
            is_shonen: Whether the content is shonen (only relevant for scenes).

        Returns:
            Tuple of (ReviewDecision, reason string).
        """
        ai_score = float(report.details.get("ai_score", 0) or 0)
        tech_score = float(report.details.get("tech_score", 0) or 0)
        combined = report.score
        category = report.details.get("category", "misc")

        reasons: list[str] = []

        # Auto-approve when AI reviewer is unavailable (Gemini down / not configured)
        if "REVIEW FAILED" in report.verdict or report.verdict.startswith("SKIP"):
            reasons.append(f"ai_unavailable: {report.verdict}")
            return ReviewDecision.APPROVE, "; ".join(reasons)

        # Category-specific auto-approve thresholds
        CATEGORY_THRESHOLDS = {
            "fight":     {"ai": 7, "tech": 6, "combined": 6.5},
            "power_up":  {"ai": 7, "tech": 6, "combined": 6.5},
            "reveal":    {"ai": 6, "tech": 5, "combined": 6.0},
            "sad":       {"ai": 6, "tech": 5, "combined": 5.5},
            "comedy":    {"ai": 5, "tech": 4, "combined": 5.0},
            "thriller":  {"ai": 7, "tech": 6, "combined": 6.5},
            "meta":      {"ai": 5, "tech": 4, "combined": 5.0},
            "misc":      {"ai": 6, "tech": 5, "combined": 5.5},
        }
        t = CATEGORY_THRESHOLDS.get(category, {"ai": 6, "tech": 5, "combined": 5.5})

        if ai_score >= t["ai"] and tech_score >= t["tech"] and combined >= t["combined"]:
            if is_shonen is None or is_shonen:
                reasons.append(f"ai={ai_score} tech={tech_score} combined={combined} cat={category}")
                return ReviewDecision.APPROVE, "; ".join(reasons)

        if not report.passed or combined < 4.0 or ai_score < 3:
            reasons.append("failed review")
            if not report.passed:
                reasons.append(f"report.passed=False")
            if combined < 4.0:
                reasons.append(f"combined={combined} < 4.0")
            if ai_score < 3:
                reasons.append(f"ai_score={ai_score} < 3")
            return ReviewDecision.REJECT, "; ".join(reasons)

        if is_shonen is not None and not is_shonen:
            reasons.append("non-shonen content flagged for review")

        reasons.append(f"ai={ai_score} tech={tech_score} combined={combined} cat={category} needs eyes")
        return ReviewDecision.MANUAL, "; ".join(reasons)

    def review_gaming(
        self,
        game: str,
        title: str,
        summary: str,
        video_path: str | None = None,
    ) -> ReviewReport:
        """Full review pipeline for a gaming post."""
        tech_info = self._probe_video(video_path) if video_path else {}
        tech_score, tech_notes = self._technical_score(tech_info)

        ai_report = self._ai_review_gaming(game, title, summary)

        combined_score = (ai_report.score * 0.6) + (tech_score * 10 * 0.4)

        passed = combined_score >= 5.0 and ai_report.passed

        return ReviewReport(
            passed=passed,
            score=round(combined_score, 1),
            verdict=f"{'PASS' if passed else 'FAIL'} ({combined_score:.1f}/10) — {ai_report.verdict}",
            details={
                "ai_score": ai_report.score,
                "tech_score": round(tech_score * 10, 1),
                "ai_verdict": ai_report.verdict,
                "ai_notes": ai_report.ai_notes,
                "technical_notes": tech_notes,
                "video_info": tech_info,
            },
            technical=tech_info,
            ai_notes=ai_report.ai_notes,
        )


def review_video_file(video_path: str, content_type: str = "anime", **kwargs) -> ReviewReport:
    """Quick one-shot review of a video file."""
    reviewer = ContentReviewer()
    if content_type == "gaming":
        return reviewer.review_gaming(
            game=kwargs.get("game", ""),
            title=kwargs.get("title", ""),
            summary=kwargs.get("summary", ""),
            video_path=video_path,
        )
    return reviewer.review_scene(
        scene_anime=kwargs.get("anime", ""),
        scene_title=kwargs.get("scene_title", ""),
        search_query=kwargs.get("search_query", ""),
        video_path=video_path,
        video_title=kwargs.get("video_title", ""),
        video_desc=kwargs.get("video_desc", ""),
    )


def main() -> int:
    """CLI: python -m src.content_reviewer scene <slug> [--video path]"""
    import argparse
    parser = argparse.ArgumentParser(description="Review content before publishing")
    parser.add_argument("type", choices=["scene", "gaming"])
    parser.add_argument("identifier", help="Scene slug or gaming key")
    parser.add_argument("--video", help="Path to downloaded video file")
    parser.add_argument("--json", action="store_true", help="Output as JSON")
    args = parser.parse_args()

    from src.scene_pool import SCENES
    from scripts.publish_gaming_spotlight import GAMING

    reviewer = ContentReviewer()

    if args.type == "scene":
        scene = SCENES.get(args.identifier)
        if not scene:
            print(f"Unknown scene: {args.identifier}")
            return 1
        report = reviewer.review_scene(
            scene_anime=scene.anime,
            scene_title=scene.text_overlay,
            search_query=scene.search_query,
            video_path=args.video,
        )
    else:
        entry = GAMING.get(args.identifier)
        if not entry:
            print(f"Unknown gaming entry: {args.identifier}")
            return 1
        report = reviewer.review_gaming(
            game=args.identifier,
            title=entry.get("title", ""),
            summary=entry.get("summary", ""),
            video_path=args.video,
        )

    if args.json:
        import json as _json
        print(_json.dumps({
            "passed": report.passed,
            "score": report.score,
            "verdict": report.verdict,
            "details": report.details,
        }, indent=2))
    else:
        owl = r"""
          /\_ /\
         (  O O  )
          \  V  /
          /_____\   CONTENT REVIEW
        """

        print(owl)
        print(f"  {'PASS' if report.passed else 'FAIL'}  |  Score: {report.score}/10")
        print(f"  {report.verdict}")
        if report.ai_notes:
            print(f"\n  AI Notes: {report.ai_notes}")
        if report.details.get("technical_notes"):
            print(f"\n  Technical: {' | '.join(report.details['technical_notes'])}")
        if report.technical.get("file_size_mb"):
            t = report.technical
            print(f"\n  {t.get('width', '?')}x{t.get('height', '?')}  "
                  f"|  {t.get('duration_s', 0):.0f}s  |  "
                  f"{t.get('file_size_mb', 0)}MB  |  "
                  f"{t.get('bitrate_kbps', 0)}kbps")

    return 0 if report.passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
