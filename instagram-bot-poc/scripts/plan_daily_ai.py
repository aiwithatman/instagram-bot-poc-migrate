"""Gemini AI Daily Planner — single source of truth for ALL pipelines.

Every day, Gemini analyzes:
- What's trending on AniList (anime)
- What's trending on YouTube (scenes, fights, reveals)
- What was recently posted (rolling dedup, no blocklists)
- What performed well recently (engagement data)

And decides what to post for each pipeline division.
"""
from __future__ import annotations

import json
import logging
import os
import sys
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
from src.gemini_client import configure, _call

logger = logging.getLogger(__name__)

IST = timezone(timedelta(hours=5, minutes=30))
PLAN_PATH = ROOT / "output" / "ai_daily_plan.json"


# ── Context Gatherers ──────────────────────────────────────────────────────

def _trending_context() -> str:
    """What anime are hot right now (AniList + seasonal poll rankings)."""
    lines = []
    cache = ROOT / "data" / "trending_anime_cache.json"
    if cache.exists():
        try:
            data = json.loads(cache.read_text(encoding="utf-8"))
            trending = data.get("trending", []) if isinstance(data, dict) else data
            titles = [t.get("title", t) if isinstance(t, dict) else t for t in trending[:15]]
            titles = [t for t in titles if t]
            if titles:
                lines.append("Currently trending on AniList: " + ", ".join(titles))
        except Exception:
            pass

    polls = ROOT / "data" / "seasonal_poll_cache.json"
    if polls.exists():
        try:
            pdata = json.loads(polls.read_text(encoding="utf-8"))
            ranks = pdata.get("rankings", [])[:15]
            if ranks:
                lines.append("Fan-poll top anime right now (Summer 2026): " + ", ".join(ranks))
        except Exception:
            pass

    if not lines:
        return "Trending data unavailable — use your knowledge of current anime trends."
    return "\n".join(lines)


def _recently_posted() -> str:
    """What was posted recently (rolling dedup)."""
    # Check reel log
    log_path = ROOT / "output" / "reel_log.json"
    recent_slugs = []
    if log_path.exists():
        try:
            entries = json.loads(log_path.read_text(encoding="utf-8"))
            # Last 7 days
            cutoff = datetime.now(timezone.utc) - timedelta(days=7)
            for e in entries:
                try:
                    pub = datetime.fromisoformat(e["published_at"])
                    if pub.tzinfo is None:
                        pub = pub.replace(tzinfo=timezone.utc)
                    if pub > cutoff:
                        slug = e.get("slug", "")
                        if slug:
                            recent_slugs.append(slug)
                except Exception:
                    continue
        except Exception:
            pass

    # Check post history for gaming
    ph_path = ROOT / "data" / "post_history.jsonl"
    gaming_recent = []
    if ph_path.exists():
        try:
            for line in ph_path.read_text(encoding="utf-8").splitlines():
                if not line.strip():
                    continue
                try:
                    rec = json.loads(line)
                    if "gaming" in rec.get("batch_key", ""):
                        gaming_recent.append(rec.get("batch_key", "").split(":")[1] if ":" in rec.get("batch_key", "") else "")
                except Exception:
                    continue
        except Exception:
            pass

    lines = []
    if recent_slugs:
        lines.append(f"Recently posted scenes (last 7 days): {', '.join(recent_slugs)}")
    if gaming_recent:
        lines.append(f"Recently posted gaming: {', '.join(gaming_recent[:10])}")
    if not lines:
        return "Nothing posted recently — fresh start!"
    return "\n".join(lines)


def _performance_context() -> str:
    """What performed well recently."""
    log_path = ROOT / "output" / "reel_log.json"
    if not log_path.exists():
        return "No performance data available."
    try:
        entries = json.loads(log_path.read_text(encoding="utf-8"))
        recent = entries[-15:] if len(entries) > 15 else entries
        lines = []
        for e in recent:
            slug = e.get("slug", "?")
            title = e.get("title", "?")
            lines.append(f"  - {slug}: {title}")
        return "Recent published reels:\n" + "\n".join(lines)
    except Exception:
        return "Performance data unavailable."


# ── Pipeline Planners ──────────────────────────────────────────────────────

def plan_main_reel(trending: str, posted: str, perf: str) -> dict:
    """Division 1: Pick the BEST anime scene for a raw clip today (no music, original dialogue)."""
    prompt = f"""You are an Instagram anime content strategist for @animenewsdaily.

{trending}

{posted}

{perf}

TASK: Pick 1 BEST anime scene to publish as an Instagram reel today. This is a RAW CLIP with NO background music — only original anime dialogue.

RULES:
- Pick a HIGH-IMPACT moment: fight scene, power-up, bankai, domain expansion, transformation
- MUST match what's currently TRENDING (higher priority for trending anime)
- Do NOT pick anything similar to recently posted content
- The scene must be visually stunning in 15-30 seconds
- Pick a scene you can find on YouTube by searching
- Do NOT pick ended anime (Samurai Champloo, Cowboy Bebop, Death Note, etc.)
- Focus on ONGOING or recently aired anime

Return JSON:
{{
  "anime": "anime name",
  "scene": "specific scene description (what happens, which characters)",
  "youtube_search": "YouTube search query to find this scene (be specific, e.g. 'ichigo bankai english dub bleach tybw')",
  "text_overlay": "2-5 word hook text for the opening",
  "caption": "Instagram caption with hashtags (info/educational style, NOT 'Do You Remember' format)",
  "duration_s": 20,
  "reason": "why this scene will perform well today"
}}

Return ONLY valid JSON, no other text."""

    response = _call(prompt)
    start = response.find("{")
    end = response.rfind("}") + 1
    if start >= 0 and end > start:
        return json.loads(response[start:end])
    raise RuntimeError("Division 1 planner returned invalid JSON")


def plan_card(trending: str, posted: str) -> dict:
    """Division 2: Pick 5 anime for the ANIME NEWS DAILY card (with real anime OSTs)."""
    prompt = f"""You are an Instagram anime news strategist for @animenewsdaily.

{trending}

{posted}

TASK: Pick 5 anime to feature on today's ANIME NEWS DAILY card. These cards will have REAL anime background music from Bleach, Naruto, or One Piece soundtracks.

RULES:
- Mix of trending anime AND evergreen popular anime
- Each entry needs: title, a 1-line news hook, category
- Focus on what's HOT right now
- Do NOT pick anime featured in the last 3 days
- Do NOT pick ended anime (Samurai Champloo, Cowboy Bebop, Death Note, etc.)

Categories: FIGHT, POWER, EMOTIONAL, REVEAL, COMEDY

Return JSON:
{{
  "entries": [
    {{"title": "ANIME TITLE", "update": "1-line news hook", "category": "FIGHT"}},
    ...
  ]
}}

Return ONLY valid JSON, no other text."""

    response = _call(prompt)
    start = response.find("{")
    end = response.rfind("}") + 1
    if start >= 0 and end > start:
        result = json.loads(response[start:end])
        if isinstance(result, list):
            return {"entries": result}
        return result
    raise RuntimeError("Division 2 planner returned invalid JSON")


def plan_scene_pack(trending: str, posted: str) -> dict:
    """Division 3: Pick a high-impact scene for a phonk-music reel."""
    prompt = f"""You are an Instagram anime content strategist for @animenewsdaily.

{trending}

{posted}

TASK: Pick 1 BEST scene for a high-impact Instagram reel with Brazilian phonk music.

RULES:
- Must be a MALE-FOCUSED fight/power-up scene (no female-focused fan service)
- Must be from a TRENDING or popular anime
- Should be visually stunning — the kind of clip that goes viral
- Will be paired with aggressive Brazilian phonk/bass music
- Do NOT pick anything similar to recently posted content

Return JSON:
{{
  "anime": "anime name",
  "scene": "specific scene description (what happens, which characters)",
  "youtube_search": "YouTube search query to find this scene (be specific, include 'english dub')",
  "text_overlay": "2-4 word hook text",
  "caption": "Instagram caption with hashtags",
  "duration_s": 20,
  "reason": "why this scene will perform well with phonk music"
}}

Return ONLY valid JSON, no other text."""

    response = _call(prompt)
    start = response.find("{")
    end = response.rfind("}") + 1
    if start >= 0 and end > start:
        return json.loads(response[start:end])
    raise RuntimeError("Division 3 planner returned invalid JSON")


def plan_gaming(trending: str, posted: str) -> dict:
    """Division 4: Pick gaming content for tonight (Death Stranding, Alan Wake 2, Ghost of Yotei priority)."""
    prompt = f"""You are an Instagram gaming content strategist for @animenewsdaily.

{posted}

TASK: Pick 2 gaming items to post tonight (1 card + 1 reel if possible).

RULES:
- PRIORITY games: Death Stranding, Alan Wake 2, Ghost of Yotei, Ghost of Tsushima
- Also acceptable: Elden Ring, GTA, Wukong, Zelda, GoW, etc.
- Card: 5 fun facts about a game (educational, not obvious)
- Reel: epic game trailer moment (searchable on YouTube)
- Do NOT pick anything similar to recently posted gaming content

Return JSON:
{{
  "card": {{
    "game": "game name",
    "title": "UPPERCASE TITLE",
    "facts": ["fact 1", "fact 2", "fact 3", "fact 4", "fact 5"],
    "caption": "Instagram caption with hashtags"
  }},
  "reel": {{
    "game": "game name",
    "scene": "what the reel shows",
    "youtube_search": "YouTube search query for game trailer/tr gameplay",
    "text_overlay": "2-4 word hook",
    "caption": "Instagram caption with hashtags",
    "duration_s": 15
  }}
}}

Return ONLY valid JSON, no other text."""

    response = _call(prompt)
    start = response.find("{")
    end = response.rfind("}") + 1
    if start >= 0 and end > start:
        return json.loads(response[start:end])
    raise RuntimeError("Division 4 planner returned invalid JSON")


def plan_tts(trending: str, posted: str) -> dict:
    """Division 5: Pick a scene for TTS narration."""
    prompt = f"""You are an Instagram anime content strategist for @animenewsdaily.

{trending}

{posted}

TASK: Pick 1 scene for a TTS-narrated Instagram reel.

RULES:
- Scene must be visually compelling even with voiceover
- TTS narration should explain WHY this scene is iconic
- Pick a scene that benefits from context/explanation
- Voice: energetic male

Return JSON:
{{
  "anime": "anime name",
  "scene": "specific scene description",
  "youtube_search": "YouTube search query to find this scene",
  "narration": "2-3 sentence TTS narration script (energetic, informative, explain why iconic)",
  "text_overlay": "2-4 word hook",
  "caption": "Instagram caption with hashtags",
  "duration_s": 20
}}

Return ONLY valid JSON, no other text."""

    response = _call(prompt)
    start = response.find("{")
    end = response.rfind("}") + 1
    if start >= 0 and end > start:
        return json.loads(response[start:end])
    raise RuntimeError("Division 5 planner returned invalid JSON")


# ── Main Planner ───────────────────────────────────────────────────────────

def plan_all() -> dict:
    """Run all pipeline planners and save the daily plan."""
    load_dotenv(ROOT / ".env")

    api_key = os.getenv("GEMINI_API_KEY", "").strip()
    if not api_key:
        print("ERROR: GEMINI_API_KEY not set in .env")
        return {}
    configure(api_key)

    trending = _trending_context()
    posted = _recently_posted()
    perf = _performance_context()

    print("Gemini is planning today's content...\n")

    plan = {
        "date": datetime.now(IST).strftime("%Y-%m-%d"),
        "planned_at": datetime.now(IST).isoformat(),
        "trending_context": trending,
    }

    # Division 1: Main Reel (Raw Clips)
    print("Planning Division 1 (Raw Clip)...")
    plan["main_reel"] = plan_main_reel(trending, posted, perf)
    print(f"  -> {plan['main_reel'].get('anime', '?')}: {plan['main_reel'].get('scene', '?')[:60]}")

    # Division 2: Card (with Anime OSTs)
    print("\nPlanning Division 2 (Card)...")
    plan["card"] = plan_card(trending, posted)
    entries = plan["card"].get("entries", [])
    print(f"  -> {len(entries)} anime: {', '.join(e.get('title', '?') for e in entries[:3])}...")

    # Division 3: Scene Pack (Phonk)
    print("\nPlanning Division 3 (Scene Pack)...")
    plan["scene_pack"] = plan_scene_pack(trending, posted)
    print(f"  -> {plan['scene_pack'].get('anime', '?')}: {plan['scene_pack'].get('scene', '?')[:60]}")

    # Division 4: Gaming
    print("\nPlanning Division 4 (Gaming)...")
    plan["gaming"] = plan_gaming(trending, posted)
    card_game = plan["gaming"].get("card", {}).get("game", "?")
    reel_game = plan["gaming"].get("reel", {}).get("game", "?")
    print(f"  -> Card: {card_game}, Reel: {reel_game}")

    # Division 5 (Bankai/TTS) — AD-HOC ONLY, NOT scheduled
    # Skipped here — run publish_tts_reel.py manually when needed

    # Save plan
    PLAN_PATH.parent.mkdir(parents=True, exist_ok=True)
    PLAN_PATH.write_text(json.dumps(plan, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nPlan saved to {PLAN_PATH}")

    return plan


def load_plan() -> dict:
    """Load the saved daily plan."""
    if PLAN_PATH.exists():
        try:
            return json.loads(PLAN_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return {}


if __name__ == "__main__":
    plan = plan_all()
    if plan:
        print("\n=== TODAY'S PLAN ===")
        print(json.dumps(plan, indent=2, ensure_ascii=False)[:3000])
