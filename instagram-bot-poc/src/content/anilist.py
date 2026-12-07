"""Fetch official anime/manga artwork from AniList (free GraphQL API)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from src.util import download_bytes

import requests

ANILIST_URL = "https://graphql.anilist.co"

# Popular series — checked against headlines before API search
KNOWN_SERIES: list[str] = [
    "One Piece",
    "Naruto",
    "Boruto",
    "Demon Slayer",
    "Kimetsu no Yaiba",
    "Higurashi",
    "When They Cry",
    "Higurashi no Naku Koro ni",
    "Jujutsu Kaisen",
    "Dr. Stone",
    "Dragon Ball",
    "Attack on Titan",
    "Shingeki no Kyojin",
    "Chainsaw Man",
    "Spy x Family",
    "My Hero Academia",
    "Blue Lock",
    "Solo Leveling",
    "Frieren",
    "Dandadan",
    "Look Back",
    "Hunter x Hunter",
    "Bleach",
    "Death Note",
    "Vinland Saga",
    "Oshi no Ko",
    "Kaiju No. 8",
    "Mashle",
    "Black Clover",
    "Tokyo Revengers",
    "Mob Psycho",
    "One Punch Man",
    "Evangelion",
    "Cowboy Bebop",
    "Studio Ghibli",
    "Your Name",
    "Suzume",
    "Super Mario",
    "Ensemble Stars",
    "Cyborg 009",
    "Look Back",
]


@dataclass(frozen=True)
class AnilistArt:
    """Official anime/manga artwork from AniList."""

    kind: str  # anime_cover | anime_banner | character
    title: str
    anilist_id: int
    image_url: str
    image_bytes: bytes


class AnilistError(Exception):
    """Raised when an AniList API request fails."""


def _graphql(query: str, variables: dict) -> dict:
    last_err: Exception | None = None
    for attempt in range(3):
        try:
            response = requests.post(
                ANILIST_URL,
                json={"query": query, "variables": variables},
                headers={
                    "Content-Type": "application/json",
                    "Accept": "application/json",
                    "User-Agent": "AnimeNewsBot/1.0 (Instagram automation; +https://github.com/animebot)",
                },
                timeout=30,
            )
            response.raise_for_status()
            payload = response.json()
            if "errors" in payload:
                raise AnilistError(payload["errors"][0].get("message", str(payload["errors"])))
            return payload.get("data", {})
        except (requests.RequestException, AnilistError) as exc:
            last_err = exc
            if attempt < 2:
                import time
                time.sleep(0.5 * (attempt + 1))
    raise AnilistError(str(last_err) if last_err else "AniList request failed")



def series_from_text(text: str) -> str | None:
    """Match a known anime/manga name inside headline or caption.

    Args:
        text: The text to search.

    Returns:
        The matched series name or None.
    """
    lower = text.lower()
    for name in sorted(KNOWN_SERIES, key=len, reverse=True):
        if name.lower() in lower:
            return name
    return None


def _clean_search(title: str) -> str:
    """Strip news noise from RSS headlines for AniList search."""
    t = re.sub(
        r"\b(film|movie|manga|anime|live-action|english-subbed|trailer|posters|"
        r"reveals|report|rankings|stream|episode|chapter|arc|series|season)\b",
        "",
        title,
        flags=re.IGNORECASE,
    )
    t = re.sub(r"[^\w\s:'-]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t[:80] if t else title[:80]


def fetch_anime_art(
    query: str,
    *,
    prefer_banner: bool = False,
    media_type: str = "ANIME",
) -> AnilistArt | None:
    """Return cover or banner art for the best AniList match."""
    search = series_from_text(query) or _clean_search(query)
    if len(search) < 2:
        return None

    data = _graphql(
        """
        query ($search: String, $type: MediaType) {
          Media(search: $search, type: $type, sort: POPULARITY_DESC) {
            id
            title { romaji english }
            coverImage { extraLarge large }
            bannerImage
          }
        }
        """,
        {"search": search, "type": media_type},
    )
    media = data.get("Media")
    if not media:
        if media_type == "ANIME":
            return fetch_anime_art(query, prefer_banner=prefer_banner, media_type="MANGA")
        return None

    title_obj = media.get("title") or {}
    display = title_obj.get("english") or title_obj.get("romaji") or search
    cover = (media.get("coverImage") or {}).get("extraLarge") or (media.get("coverImage") or {}).get("large")
    banner = media.get("bannerImage")
    url = banner if prefer_banner and banner else cover or banner
    if not url:
        return None

    return AnilistArt(
        kind="anime_banner" if url == banner else "anime_cover",
        title=display,
        anilist_id=int(media["id"]),
        image_url=url,
        image_bytes=download_bytes(url),
    )


def fetch_character_art(character_name: str) -> AnilistArt | None:
    """Official character artwork (e.g. Rock Lee, Gaara)."""
    data = _graphql(
        """
        query ($search: String) {
          Character(search: $search, sort: FAVOURITES_DESC) {
            id
            name { full }
            image { large medium }
          }
        }
        """,
        {"search": character_name},
    )
    char = data.get("Character")
    if not char:
        return None
    url = (char.get("image") or {}).get("large") or (char.get("image") or {}).get("medium")
    if not url:
        return None
    name = (char.get("name") or {}).get("full") or character_name
    return AnilistArt(
        kind="character",
        title=name,
        anilist_id=int(char["id"]),
        image_url=url,
        image_bytes=download_bytes(url),
    )


def fetch_trending_anime(*, limit: int = 20) -> list[dict]:
    """Return currently trending anime from AniList (title, id, popularity)."""
    data = _graphql(
        """
        query ($page: Int, $perPage: Int) {
          Page(page: $page, perPage: $perPage) {
            media(sort: TRENDING_DESC, type: ANIME, isAdult: false) {
              id
              title { romaji english }
              popularity
              averageScore
              format
              status
            }
          }
        }
        """,
        {"page": 1, "perPage": limit},
    )
    page = data.get("Page", {})
    results: list[dict] = []
    for m in page.get("media", []):
        title = m.get("title", {})
        name = title.get("english") or title.get("romaji") or ""
        if name:
            results.append({
                "id": m["id"],
                "title": name,
                "popularity": m.get("popularity", 0),
                "score": m.get("averageScore"),
                "format": m.get("format", "TV"),
                "status": m.get("status", "FINISHED"),
            })
    return results


def fetch_trending_recent_episodes(*, limit: int = 20) -> list[dict]:
    """Return recently aired episodes of trending anime (for fresh content ideas)."""
    data = _graphql(
        """
        query ($page: Int, $perPage: Int) {
          Page(page: $page, perPage: $perPage) {
            airingSchedules(sort: TIME_DESC, notYetAired: false) {
              media {
                id
                title { romaji english }
                popularity
                averageScore
                format
                status
                episodes
                season
                seasonYear
              }
              episode
              airingAt
            }
          }
        }
        """,
        {"page": 1, "perPage": limit},
    )
    page = data.get("Page", {})
    results: list[dict] = []
    for s in page.get("airingSchedules", []):
        m = s.get("media", {})
        title = m.get("title", {})
        name = title.get("english") or title.get("romaji") or ""
        if name:
            results.append({
                "id": m["id"],
                "title": name,
                "episode": s.get("episode"),
                "popularity": m.get("popularity", 0),
                "score": m.get("averageScore"),
                "format": m.get("format", "TV"),
            })
    return results


def attribution(art: AnilistArt) -> str:
    """Return an attribution string for AniList art.

    Args:
        art: The AnilistArt object.

    Returns:
        Attribution text.
    """
    return f"Art: {art.title} via AniList"


def fetch_anime_visual_set(
    query: str,
    *,
    character_name: str = "",
    include_character: bool = True,
) -> list[AnilistArt]:
    """Banner, cover, and optional character art for reel B-roll (official promo images)."""
    seen_urls: set[str] = set()
    arts: list[AnilistArt] = []

    def _add(art: AnilistArt | None) -> None:
        if not art or not art.image_url or art.image_url in seen_urls:
            return
        seen_urls.add(art.image_url)
        arts.append(art)

    if character_name and include_character:
        try:
            _add(fetch_character_art(character_name))
        except AnilistError:
            pass

    try:
        _add(fetch_anime_art(query, prefer_banner=True))
        _add(fetch_anime_art(query, prefer_banner=False))
    except AnilistError:
        pass

    return arts
