"""Featured anime OST credits for captions + Spotify links (audio is royalty-free in the MP4)."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass
from pathlib import Path
from src.util import data_path
from urllib.parse import quote

import requests

logger = logging.getLogger(__name__)

SPOTIFY_TOKEN_URL = "https://accounts.spotify.com/api/token"
SPOTIFY_SEARCH_URL = "https://api.spotify.com/v1/search"


@dataclass(frozen=True)
class MusicCredit:
    """Credit information for a featured anime music track."""

    track: str
    artist: str
    spotify_url: str
    spotify_query: str



def _catalog_path() -> Path:
    return data_path("anime_music_credits.json")


def _spotify_search_url(query: str) -> str:
    return f"https://open.spotify.com/search/{quote(query)}"


def _spotify_client_token(client_id: str, client_secret: str) -> str:
    response = requests.post(
        SPOTIFY_TOKEN_URL,
        data={"grant_type": "client_credentials"},
        auth=(client_id, client_secret),
        timeout=20,
    )
    response.raise_for_status()
    token = response.json().get("access_token")
    if not token:
        raise RuntimeError("Spotify token response missing access_token")
    return token


def _spotify_track_url(query: str, *, client_id: str, client_secret: str) -> str | None:
    try:
        token = _spotify_client_token(client_id, client_secret)
        response = requests.get(
            SPOTIFY_SEARCH_URL,
            params={"q": query, "type": "track", "limit": 1},
            headers={"Authorization": f"Bearer {token}"},
            timeout=20,
        )
        response.raise_for_status()
        items = response.json().get("tracks", {}).get("items", [])
        if not items:
            return None
        url = items[0].get("external_urls", {}).get("spotify")
        return url if url else None
    except requests.RequestException as exc:
        logger.warning("Spotify search failed (%s)", exc)
        return None


def load_music_credit(
    preset: str,
    *,
    spotify_client_id: str = "",
    spotify_client_secret: str = "",
) -> MusicCredit | None:
    """Load music credit info for a preset.

    Args:
        preset: The preset name.
        spotify_client_id: Spotify API client ID.
        spotify_client_secret: Spotify API client secret.

    Returns:
        MusicCredit or None if not found.
    """
    if not preset:
        return None
    path = _catalog_path()
    if not path.is_file():
        return None
    catalog = json.loads(path.read_text(encoding="utf-8"))
    row = catalog.get(preset)
    if not row:
        return None

    track = str(row.get("track", "")).strip()
    artist = str(row.get("artist", "")).strip()
    spotify_query = str(row.get("spotify_query", f"{artist} {track}")).strip()
    if not track or not artist:
        return None

    spotify_url = _spotify_search_url(spotify_query)
    if spotify_client_id and spotify_client_secret:
        exact = _spotify_track_url(
            spotify_query,
            client_id=spotify_client_id,
            client_secret=spotify_client_secret,
        )
        if exact:
            spotify_url = exact

    return MusicCredit(
        track=track,
        artist=artist,
        spotify_url=spotify_url,
        spotify_query=spotify_query,
    )


def format_music_credit_block(credit: MusicCredit) -> str:
    """Format a music credit as a caption block.

    Args:
        credit: The music credit.

    Returns:
        Formatted credit string.
    """
    return (
        f"🎵 Music: \"{credit.track}\" by {credit.artist}\n"
        "(background audio: royalty-free studio music)"
    )


def append_music_credit(
    caption: str,
    preset: str,
    *,
    spotify_client_id: str = "",
    spotify_client_secret: str = "",
) -> str:
    """Append music credit to a caption if not already present.

    Args:
        caption: The original caption.
        preset: Preset name for music lookup.
        spotify_client_id: Spotify API client ID.
        spotify_client_secret: Spotify API client secret.

    Returns:
        Caption with credit appended (or original if already present).
    """
    credit = load_music_credit(
        preset,
        spotify_client_id=spotify_client_id,
        spotify_client_secret=spotify_client_secret,
    )
    if not credit:
        return caption
    block = format_music_credit_block(credit)
    if credit.track.lower() in caption.lower():
        return caption
    return f"{caption.rstrip()}\n\n{block}"
