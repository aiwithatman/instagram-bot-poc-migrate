"""Fetch anime news from public RSS feeds."""

from __future__ import annotations

import xml.etree.ElementTree as ET
from dataclasses import dataclass
from datetime import datetime, timezone

import requests

ANN_RSS_URL = "https://www.animenewsnetwork.com/news/rss.xml"
RSS_SOURCES = [
    "https://www.animenewsnetwork.com/news/rss.xml",
    "https://www.crunchyroll.com/newsrss",
    "https://otakunews.com/rss/world",
]


@dataclass(frozen=True)
class NewsItem:
    """A single news item from an RSS feed."""

    title: str
    summary: str
    link: str
    published: str


def _strip_html(text: str) -> str:
    out = []
    in_tag = False
    for ch in text:
        if ch == "<":
            in_tag = True
            continue
        if ch == ">":
            in_tag = False
            continue
        if not in_tag:
            out.append(ch)
    return " ".join("".join(out).split())


def _fetch_merged_items() -> list[dict[str, str]]:
    """Fetch and merge items from all RSS sources, deduplicating by link."""
    items: list[dict[str, str]] = []
    seen_links: set[str] = set()
    for url in RSS_SOURCES:
        try:
            resp = requests.get(url, timeout=15)
            resp.raise_for_status()
            root = ET.fromstring(resp.content)
            channel = root.find("channel")
            if channel is None:
                continue
            for el in channel.findall("item"):
                link = (el.findtext("link") or "").strip()
                title = (el.findtext("title") or "").strip()
                if link and link not in seen_links:
                    seen_links.add(link)
                    raw_desc = _strip_html(el.findtext("description") or "")
                    raw_pub = (el.findtext("pubDate") or "").strip()
                    items.append({"link": link, "title": title, "description": raw_desc, "published": raw_pub})
        except Exception:
            continue
    return items


def fetch_news_by_link(link: str) -> NewsItem:
    """Fetch a news item from the merged RSS feed by matching its link."""
    items = _fetch_merged_items()
    for it in items:
        if it["link"] == link:
            return NewsItem(
                title=it["title"],
                summary=it["description"][:1500],
                link=it["link"],
                published=it["published"] or datetime.now(timezone.utc).isoformat(),
            )
    raise ValueError(f"Article link not found in RSS feed: {link}")


def fetch_latest_news_batch(*, count: int = 5) -> list[NewsItem]:
    """Fetch the latest N unique news items from merged RSS sources."""
    merged = _fetch_merged_items()
    items: list[NewsItem] = []
    for it in merged:
        if len(items) >= count:
            break
        items.append(NewsItem(
            title=it["title"],
            summary=it["description"][:1500],
            link=it["link"],
            published=it["published"] or datetime.now(timezone.utc).isoformat(),
        ))
    return items


def fetch_latest_news(*, feed_url: str = ANN_RSS_URL, index: int = 0) -> NewsItem:
    """Fetch a news item from the RSS feed.

    Args:
        feed_url: RSS feed URL.
        index: Index of the item to fetch.

    Returns:
        A NewsItem instance.
    """
    response = requests.get(feed_url, timeout=30)
    response.raise_for_status()

    root = ET.fromstring(response.content)
    channel = root.find("channel")
    if channel is None:
        raise ValueError("Invalid RSS: missing channel")

    items = channel.findall("item")
    if not items:
        raise ValueError("RSS feed has no items")
    if index >= len(items):
        raise IndexError(f"RSS index {index} out of range ({len(items)} items)")

    item = items[index]
    title = (item.findtext("title") or "").strip()
    link = (item.findtext("link") or "").strip()
    description = _strip_html(item.findtext("description") or "")
    pub_date = (item.findtext("pubDate") or datetime.now(timezone.utc).isoformat()).strip()

    if not title:
        raise ValueError("RSS item missing title")

    return NewsItem(
        title=title,
        summary=description[:1500],
        link=link,
        published=pub_date,
    )
