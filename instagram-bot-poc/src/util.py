"""Shared utilities -- project root, ffmpeg, downloads, JSONL I/O."""

from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Any, Iterator

import requests

logger = logging.getLogger(__name__)


def project_root() -> Path:
    """Return the absolute project root (two levels up from src/util.py)."""
    return Path(__file__).resolve().parents[1]


def data_path(*parts: str) -> Path:
    """Return a path under data/, creating parent directories if needed."""
    path = project_root() / "data" / "/".join(parts)
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def assets_path(*parts: str) -> Path:
    """Return a path under assets/."""
    return project_root() / "assets" / "/".join(parts)


def output_path(*parts: str) -> Path:
    """Return a path under output/."""
    return project_root() / "output" / "/".join(parts)


def ffmpeg_exe() -> str:
    """Return the path to the ffmpeg binary provided by imageio-ffmpeg."""
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except ImportError as exc:
        raise RuntimeError("Install imageio-ffmpeg: pip install imageio-ffmpeg") from exc


def download_bytes(url: str, timeout: int = 120) -> bytes:
    """Download a URL and return its raw bytes."""
    if not url:
        raise ValueError("Empty URL")
    response = requests.get(url, timeout=timeout, headers={
        "User-Agent": "AnimeNewsBot/1.0 (Instagram automation; +https://github.com/animebot)"
    })
    response.raise_for_status()
    return response.content


def jsonl_append(path: Path, record: dict[str, Any]) -> None:
    """Append one JSON record to a JSONL file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(record, ensure_ascii=False, default=str))
        f.write("\n")


def jsonl_read(path: Path) -> list[dict[str, Any]]:
    """Read all JSON records from a JSONL file (returns [] if missing)."""
    if not path.is_file():
        return []
    records: list[dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                records.append(json.loads(line))
    return records


def jsonl_iter(path: Path) -> Iterator[dict[str, Any]]:
    """Lazily yield JSON records from a JSONL file."""
    if not path.is_file():
        return
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                yield json.loads(line)
