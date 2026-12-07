"""Compatibility wrapper for the scheduled AnimeNewsAutoReply task.

The scheduler points at auto_reply_poller.py; this delegates to auto_reply.py
so a single implementation remains the source of truth.
"""

from auto_reply import main

if __name__ == "__main__":
    raise SystemExit(main())