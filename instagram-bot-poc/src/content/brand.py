"""Brand voice, hashtags, and caption helpers — keep every post consistent."""

from __future__ import annotations

import json
import random
from pathlib import Path
from src.util import data_path


def _config_path() -> Path:
    return data_path("brand_config.json")


def load_brand_config() -> dict:
    """Load the brand configuration JSON."""
    path = _config_path()
    if not path.is_file():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


def hashtags_for(
    *,
    post_type: str = "news",
    series_tags: list[str] | None = None,
    extra: list[str] | None = None,
) -> str:
    """Build a consistent hashtag block (max ~12 tags for readability)."""
    cfg = load_brand_config()
    tags: list[str] = list(cfg.get("core_hashtags", []))

    if post_type in {"reel", "story"}:
        tags.extend(cfg.get("reel_hashtags", []))
    if post_type in {"debate", "ranking"}:
        tags.extend(cfg.get("debate_hashtags", []))
    if post_type == "spoiler":
        tags.extend(cfg.get("spoiler_hashtags", []))

    for t in series_tags or []:
        tag = t if t.startswith("#") else f"#{t.lower().replace(' ', '')}"
        if tag not in tags:
            tags.append(tag)

    for t in extra or []:
        tag = t if t.startswith("#") else f"#{t}"
        if tag not in tags:
            tags.append(tag)

    # dedupe preserve order, cap length
    seen: set[str] = set()
    unique: list[str] = []
    for t in tags:
        if t not in seen:
            seen.add(t)
            unique.append(t)
    return " ".join(unique[:12])


def engagement_hook(
    *,
    option_a: str = "",
    option_b: str = "",
    override: str = "",
) -> str:
    """Return a random engagement hook from the brand config.

    Args:
        option_a: First option for hook templates.
        option_b: Second option for hook templates.
        override: Explicit hook override.

    Returns:
        The hook string.
    """
    if override:
        return override
    cfg = load_brand_config()
    hooks: list[str] = cfg.get("caption_hooks", [])
    if not hooks:
        return "What do you think? 👇"
    pick = random.choice(hooks)
    if "{option_a}" in pick and option_a and option_b:
        return pick.format(option_a=option_a, option_b=option_b)
    return pick.replace(" — {option_a} or {option_b}?", "").strip()


def format_caption(
    body: str,
    *,
    post_type: str = "news",
    series_tags: list[str] | None = None,
    hook: str = "",
    include_signature: bool = True,
) -> str:
    """Standard caption: body + optional hook + hashtags + signature."""
    cfg = load_brand_config()
    parts = [body.rstrip()]
    if hook:
        parts.append("")
        parts.append(hook)
    parts.append("")
    parts.append(hashtags_for(post_type=post_type, series_tags=series_tags))
    if include_signature:
        parts.append("")
        parts.append(cfg.get("signature", "— Anime News Daily"))
    return "\n".join(parts)


def comment_reply(kind: str) -> str:
    """Return a comment reply template.

    Args:
        kind: The reply type key.

    Returns:
        The reply text.
    """
    cfg = load_brand_config()
    templates = cfg.get("comment_reply_templates", {})
    return templates.get(kind, templates.get("thanks", "Thanks for commenting! 🙏"))
