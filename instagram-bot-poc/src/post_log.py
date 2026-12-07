"""Persistent log of published Instagram posts."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from src.util import data_path
from typing import Any

DEFAULT_LOG_PATH = data_path("post_history.jsonl")


@dataclass
class PostRecord:
    """Record of a single published post."""

    media_id: str
    container_id: str
    post_type: str
    title: str
    caption: str
    image_url: str
    published_at: str
    spoiler_level: str = "none"
    spoiler_score: int = 0
    local_image: str = ""
    source_link: str = ""
    extra: dict[str, Any] = field(default_factory=dict)

    @classmethod
    def now(
        cls,
        *,
        media_id: str,
        container_id: str,
        post_type: str,
        title: str,
        caption: str,
        image_url: str = "",
        spoiler_level: str = "none",
        spoiler_score: int = 0,
        local_image: str = "",
        source_link: str = "",
        **extra: Any,
    ) -> PostRecord:
        """Create a PostRecord with the current timestamp.

        Args:
            media_id: Instagram media ID.
            container_id: Container ID.
            post_type: Type of post.
            title: Post title.
            caption: Post caption.
            image_url: Image URL.
            spoiler_level: Spoiler level.
            spoiler_score: Spoiler score.
            local_image: Local image path.
            source_link: Source link.
            **extra: Extra metadata fields.

        Returns:
            A new PostRecord.
        """
        return cls(
            media_id=media_id,
            container_id=container_id,
            post_type=post_type,
            title=title,
            caption=caption,
            image_url=image_url,
            published_at=datetime.now(timezone.utc).isoformat(),
            spoiler_level=spoiler_level,
            spoiler_score=spoiler_score,
            local_image=local_image,
            source_link=source_link,
            extra=extra,
        )


class PostLog:
    """Persistent JSONL log of published posts."""

    def __init__(self, path: Path | None = None):
        """Initialize the log.

        Args:
            path: Path to the JSONL file.
        """
        self.path = path or DEFAULT_LOG_PATH
        self.path.parent.mkdir(parents=True, exist_ok=True)

    def append(self, record: PostRecord) -> None:
        """Append a record to the log.

        Args:
            record: The PostRecord to append.
        """
        with self.path.open("a", encoding="utf-8") as f:
            f.write(json.dumps(asdict(record), ensure_ascii=False) + "\n")

    def read_all(self) -> list[dict[str, Any]]:
        """Read all log entries.

        Returns:
            List of entry dicts.
        """
        if not self.path.exists():
            return []
        entries: list[dict[str, Any]] = []
        for line in self.path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line:
                entries.append(json.loads(line))
        return entries

    def read_recent(self, limit: int = 20) -> list[dict[str, Any]]:
        """Read the most recent entries.

        Args:
            limit: Max number of entries.

        Returns:
            List of entry dicts (newest first).
        """
        entries = self.read_all()
        return entries[-limit:][::-1]

    def count(self) -> int:
        """Return the total number of log entries."""
        return len(self.read_all())
