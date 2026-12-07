"""Auto-log published reels to output/reel_log.json for tracking."""

import json
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any, Optional

IST = timezone(timedelta(hours=5, minutes=30))

LOG_PATH = Path(__file__).resolve().parents[1] / "output" / "reel_log.json"


def _load() -> list[dict[str, Any]]:
    if LOG_PATH.exists():
        return json.loads(LOG_PATH.read_text(encoding="utf-8"))
    return []


def _save(log: list[dict[str, Any]]) -> None:
    LOG_PATH.write_text(json.dumps(log, indent=2, ensure_ascii=False), encoding="utf-8")


def log_reel(
    media_id: str,
    title: str,
    caption: str,
    duration_s: int,
    audio: Optional[str] = None,
    text_overlay: Optional[str] = None,
    dubbed: bool = False,
    notes: Optional[str] = None,
    slug: Optional[str] = None,
    anime: Optional[str] = None,
) -> dict[str, Any]:
    """Record a published reel to the reel log.

    Args:
        media_id: Instagram media ID.
        title: Reel title.
        caption: Reel caption.
        duration_s: Duration in seconds.
        audio: Audio source description.
        text_overlay: Text overlay used.
        dubbed: Whether it uses TTS dubbing.
        notes: Additional notes.

    Returns:
        The created log entry dict.
    """
    entry = {
        "media_id": media_id,
        "slug": slug,
        "anime": anime,
        "title": title,
        "published_at": datetime.now(IST).isoformat(),
        "duration_s": duration_s,
        "caption_preview": caption[:100],
        "audio": audio,
        "text_overlay": text_overlay,
        "dubbed": dubbed,
        "notes": notes,
    }
    log = _load()
    log.append(entry)
    _save(log)
    return entry


def list_reels() -> list[dict[str, Any]]:
    """Return all logged reel entries."""
    return _load()


def summary() -> str:
    """Return a human-readable summary of published reels."""
    log = _load()
    if not log:
        return "No reels logged yet."
    lines = [f"📽️  Total reels published: {len(log)}\n"]
    for i, entry in enumerate(log, 1):
        dt = entry["published_at"][:19].replace("T", " ")
        lines.append(
            f"  {i}. {entry['title']} ({entry['duration_s']}s) — "
            f"ID: {entry['media_id']} — {dt}"
        )
    return "\n".join(lines)
