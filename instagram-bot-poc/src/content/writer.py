"""Generate Instagram captions for anime news posts."""

from __future__ import annotations

from src.content.rss import NewsItem

HASHTAGS = "#anime #animenews #otaku #manga #animeindia #animecommunity #weeb"

ENGAGEMENT_HOOKS = [
    "Are you hyped for this? 👇",
    "Who else is waiting for this? 🙋",
    "Drop a 🔥 if you're watching this season!",
    "Team sub or dub? Comment below 👇",
    "Tag someone who needs to see this!",
]


def caption_from_template(item: NewsItem, *, brand: str = "Anime News Daily", hook_index: int = 0) -> str:
    """Build a caption using the predefined template.

    Args:
        item: The news item.
        brand: Brand name for signature.
        hook_index: Index into engagement hooks list.

    Returns:
        The caption string.
    """
    summary = item.summary.strip()
    if len(summary) > 900:
        summary = summary[:897] + "..."

    hook = ENGAGEMENT_HOOKS[hook_index % len(ENGAGEMENT_HOOKS)]

    lines = [
        f"📰 {item.title}",
        "",
        summary or "Fresh anime news just dropped.",
        "",
        hook,
        "",
        HASHTAGS,
        "",
        f"— {brand}",
    ]
    return "\n".join(lines)


def caption_with_openai(item: NewsItem, *, api_key: str, brand: str = "Anime News Daily") -> str:
    """Generate a caption using OpenAI GPT.

    Args:
        item: The news item.
        api_key: OpenAI API key.
        brand: Brand name.

    Returns:
        The generated caption.
    """
    from openai import OpenAI

    client = OpenAI(api_key=api_key)
    prompt = f"""Write an Instagram caption for an anime news account called "{brand}".

Headline: {item.title}
Summary: {item.summary}
Source URL: {item.link}

Rules:
- Start with a catchy hook (one line, emoji ok)
- 2-3 short sentences summarizing the news
- End with these hashtags exactly: {HASHTAGS}
- Do NOT invent facts not in the summary
- Max 2200 characters
- Include "Source link in comments" instead of raw URL
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[
            {"role": "system", "content": "You write concise, engaging anime news Instagram captions."},
            {"role": "user", "content": prompt},
        ],
        temperature=0.7,
    )
    return (response.choices[0].message.content or "").strip()
