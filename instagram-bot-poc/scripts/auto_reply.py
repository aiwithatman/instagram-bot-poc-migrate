"""Auto-reply to Instagram comments using the IGA token.

Polls recent posts for new comments and replies with context-aware
templates (thanks, questions, compliments). Skips already-replied comments.

Usage:
    .venv\Scripts\python.exe scripts\auto_reply.py                     # one pass
    .venv\Scripts\python.exe scripts\auto_reply.py --watch             # loop every 5 min
    .venv\Scripts\python.exe scripts\auto_reply.py --dry-run           # preview only
"""

from __future__ import annotations

import argparse
import logging
import os
import sys
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.client import InstagramAPIError, InstagramPublisher
from src.config import Settings

try:
    from src.gemini_client import configure as _gemini_configure, generate_reply
    _HAS_GEMINI = True
except ImportError:
    _HAS_GEMINI = False

load_dotenv(ROOT / ".env")
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
logger = logging.getLogger(__name__)

# ── Reply templates ──────────────────────────────────────────────────

REPLIES = {
    "thanks": "Thanks for watching! Which anime should we cover next?",
    "agree": "Glad you liked it! Share it with a friend who needs to see this.",
    "question": "Great question! Which episode are you on? No spoilers here.",
    "compliment": "Appreciate it! We put a lot of love into these edits.",
    "character": "Right?! One of the best moments in anime history.",
    "generic": "Thanks for the comment! Stay tuned for more anime content.",
}


def _pick_reply(text: str) -> str:
    text_lower = text.lower()
    if any(w in text_lower for w in ["thanks", "thank", "ty", "nice", "cool", "awesome", "fire", "dope"]):
        return REPLIES["thanks"]
    if any(w in text_lower for w in ["agree", "facts", "real", "true", "so true", "exactly"]):
        return REPLIES["agree"]
    if any(w in text_lower for w in ["?", "who", "what", "when", "where", "why", "how", "which"]):
        return REPLIES["question"]
    if any(w in text_lower for w in ["best", "goat", "amazing", "incredible", "perfect", "beautiful", "love it"]):
        return REPLIES["compliment"]
    if any(w in text_lower for w in ["character", "my fav", "favourite", "underrated"]):
        return REPLIES["character"]
    return REPLIES["generic"]


def _load_replied() -> set[str]:
    path = ROOT / "output" / "replied_comments.json"
    if path.exists():
        import json
        return set(json.loads(path.read_text(encoding="utf-8")))
    return set()


def _save_replied(ids: set[str]) -> None:
    import json
    path = ROOT / "output" / "replied_comments.json"
    path.write_text(json.dumps(sorted(ids), indent=2), encoding="utf-8")


def auto_reply(publisher: InstagramPublisher, *, dry_run: bool = False) -> int:
    """Fetch recent posts, check for unreplied comments, and reply.

    Args:
        publisher: InstagramPublisher instance (IGA token).
        dry_run: If True, log what would be replied without posting.

    Returns:
        Number of replies sent.
    """
    replied = _load_replied()
    sent = 0

    try:
        posts = publisher.list_media(limit=10)
    except InstagramAPIError as exc:
        logger.error("Failed to list media: %s", exc)
        return 0

    for post in posts:
        try:
            comments = publisher.get_media_comments(post.media_id, limit=10)
        except InstagramAPIError:
            continue

        for c in comments:
            cid = c.get("id", "")
            if not cid or cid in replied:
                continue
            text = c.get("text", "").strip()
            if not text:
                continue

            reply_text = _pick_reply(text)
            if _HAS_GEMINI and os.environ.get("GEMINI_API_KEY"):
                _gemini_configure(os.environ["GEMINI_API_KEY"])
                try:
                    gemini_reply = generate_reply(text, post.get("caption", "") or "")
                    if gemini_reply:
                        reply_text = gemini_reply
                except Exception:
                    pass
            username = c.get("username", "?")
            logger.info("[%s] %s: \"%s\"  ->  \"%s\"", post.media_id[:12], username, text[:60], reply_text[:60])

            if not dry_run:
                try:
                    publisher.reply_to_comment(cid, reply_text)
                    replied.add(cid)
                    sent += 1
                    time.sleep(2)  # rate limit safety
                except InstagramAPIError as exc:
                    logger.warning("Reply failed for %s: %s", cid, exc)

    _save_replied(replied)
    return sent


def main() -> int:
    parser = argparse.ArgumentParser(description="Auto-reply to Instagram comments")
    parser.add_argument("--dry-run", action="store_true", help="Preview replies without posting")
    parser.add_argument("--watch", action="store_true", help="Loop every 5 minutes")
    parser.add_argument("--interval", type=int, default=300, help="Watch interval in seconds")
    args = parser.parse_args()

    settings = Settings.from_env()
    token = settings.meta_access_token or settings.ig_token
    publisher = InstagramPublisher(
        access_token=token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    if args.watch:
        logger.info("Watching for new comments every %ds...", args.interval)
        while True:
            sent = auto_reply(publisher, dry_run=args.dry_run)
            if sent:
                logger.info("Replied to %d comment(s)", sent)
            time.sleep(args.interval)
    else:
        sent = auto_reply(publisher, dry_run=args.dry_run)
        logger.info("Done — replied to %d comment(s)", sent)

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
