"""Fetch royalty-free background music for reels."""

from __future__ import annotations

import json
import logging
import subprocess
import tempfile
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from pathlib import Path
from src.util import data_path, assets_path, output_path, ffmpeg_exe, download_bytes

import requests

logger = logging.getLogger(__name__)

PEXELS_VIDEOS = "https://api.pexels.com/videos/search"
PIXABAY_VIDEOS = "https://pixabay.com/api/videos/"

# Preset → Pexels search for royalty-free music that *matches* anime vibes.
# We cannot use copyrighted OP/ED theme songs (Instagram will mute/strike).
PRESET_MUSIC_QUERIES: dict[str, str] = {
    "kaiju": "heavy metal drums live concert",
    "frieren": "piano violin emotional solo live",
    "big3": "symphony orchestra live hall performance",
    "elbaph": "dramatic cello orchestra live",
    "brook": "acoustic guitar violin sad live",
    "jjk": "electric guitar rock band live",
    "dandadan": "funk bass guitar live band",
    "one_piece": "brass band adventure live concert",
    "news": "anime orchestral epic live cinematic",
    "updates": "anime theme epic orchestral cinematic dramatic trailer",
    "boruto": "japanese flute shamisen live performance",
    "dr_stone": "synthwave electronic orchestral epic live",
}

# Brazilian funk/phonk hook presets — trendy beats for reel engagement
BRAZILIAN_HOOK_QUERIES: dict[str, str] = {
    "kaiju": "brazilian funk mtg heavy bass drums",
    "frieren": "sad piano violin brazilian mellow",
    "big3": "epic orchestral drums intense battle",
    "elbaph": "dramatic cello dark fantasy orchestral",
    "brook": "acoustic sad guitar emotional slow",
    "jjk": "aggressive bass phonk rage workout",
    "dandadan": "electric guitar funk rock upbeat",
    "one_piece": "adventure epic orchestral heroic",
    "news": "cinematic orchestral epic trailer music",
    "updates": "dramatic orchestral suspense intense",
    "boruto": "ninja action battle drums fast",
    "dr_stone": "synthwave electronic retro 80s chase",
}

# Distinct fallbacks — avoid every preset collapsing to the same "music concert" clip.
_FALLBACK_MUSIC_QUERIES = (
    "saxophone jazz live performance",
    "drum solo live stage",
    "acoustic guitar fingerstyle live",
    "keyboard synthesizer live concert",
    "violin solo live classical",
    "blues guitar live bar",
)


class MusicError(Exception):
    """Raised when music fetching or processing fails."""


@dataclass(frozen=True)
class MusicTrack:
    """A music track for reel backgrounds."""

    path: Path
    source: str
    title: str
    query: str
    track_id: str = ""



def _used_tracks_path() -> Path:
    return data_path("music_used.jsonl")


def _load_used_track_ids(max_age_days: int = 21) -> set[str]:
    path = _used_tracks_path()
    if not path.exists():
        return set()
    cutoff = datetime.now(timezone.utc) - timedelta(days=max_age_days)
    used: set[str] = set()
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        try:
            row = json.loads(line)
            used_at = datetime.fromisoformat(row.get("used_at", "2000-01-01"))
            if used_at < cutoff:
                continue
            tid = str(row.get("track_id", "")).strip()
            if tid:
                used.add(tid)
        except (json.JSONDecodeError, ValueError, KeyError):
            continue
    return used


def _record_used_track(*, track_id: str, source: str, title: str, query: str) -> None:
    row = {
        "track_id": track_id,
        "source": source,
        "title": title,
        "query": query,
        "used_at": datetime.now(timezone.utc).isoformat(),
    }
    with _used_tracks_path().open("a", encoding="utf-8") as fh:
        fh.write(json.dumps(row) + "\n")



def _mean_volume_db(path: Path) -> float | None:
    """Return mean loudness in dB, or None if no audio stream."""
    result = subprocess.run(
        [ffmpeg_exe(), "-i", str(path), "-af", "volumedetect", "-f", "null", "-"],
        capture_output=True,
        text=True,
    )
    stderr = result.stderr or ""
    if "Audio:" not in stderr:
        return None
    for line in stderr.splitlines():
        if "mean_volume:" in line:
            try:
                return float(line.split("mean_volume:")[1].replace("dB", "").strip())
            except ValueError:
                return None
    return None


def _extract_audio(video_path: Path, output_path: Path) -> Path:
    cmd = [
        ffmpeg_exe(),
        "-y",
        "-i",
        str(video_path),
        "-vn",
        "-acodec",
        "aac",
        "-b:a",
        "192k",
        str(output_path),
    ]
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise MusicError(f"Audio extract failed: {result.stderr[-300:]}")
    return output_path



def _select_candidate(
    candidates: list[tuple[float, bytes, str, str]],
    *,
    used_ids: set[str],
    source: str,
) -> tuple[float, bytes, str, str]:
    """Pick loudest track not used recently; reuse only if pool exhausted."""
    fresh = [c for c in candidates if c[3] not in used_ids]
    pool = fresh if fresh else candidates
    if fresh != pool:
        logger.warning(
            "All %d %s music clips were used before — reusing least-recent option",
            len(candidates),
            source,
        )
    pool.sort(key=lambda row: row[0], reverse=True)
    return pool[0]


def _pick_pexels_video_with_audio(
    api_key: str,
    query: str,
    *,
    used_ids: set[str],
    max_tries: int = 10,
) -> tuple[bytes, str, str]:
    search_queries = [query, *_FALLBACK_MUSIC_QUERIES]
    seen_ids: set[int] = set()
    candidates: list[tuple[float, bytes, str, str]] = []

    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for page in (1, 2):
            for search_q in search_queries:
                response = requests.get(
                    PEXELS_VIDEOS,
                    params={"query": search_q, "per_page": max_tries, "page": page},
                    headers={"Authorization": api_key},
                    timeout=30,
                )
                response.raise_for_status()
                for video in response.json().get("videos", []):
                    vid = video.get("id")
                    if not vid or vid in seen_ids:
                        continue
                    seen_ids.add(vid)

                    files = video.get("video_files", [])
                    if not files:
                        continue
                    files = sorted(files, key=lambda f: f.get("width", 9999))
                    url = files[0].get("link")
                    if not url:
                        continue

                    local_mp4 = tmp / f"{vid}.mp4"
                    try:
                        local_mp4.write_bytes(download_bytes(url))
                    except requests.RequestException:
                        continue

                    mean_db = _mean_volume_db(local_mp4)
                    if mean_db is not None and mean_db > -45.0:
                        track_id = f"pexels:{vid}"
                        candidates.append(
                            (mean_db, local_mp4.read_bytes(), f"Pexels #{vid}", track_id)
                        )

        if not candidates:
            raise MusicError(f"Pexels: no videos with audible music for '{query}'")

        mean_db, video_bytes, title, track_id = _select_candidate(
            candidates, used_ids=used_ids, source="Pexels"
        )
        logger.info("Music from %s (%s, %.1f dB)", title, query, mean_db)
        return video_bytes, title, track_id


def _pick_pixabay_video_with_audio(
    api_key: str,
    query: str,
    *,
    used_ids: set[str],
    max_tries: int = 12,
) -> tuple[bytes, str, str]:
    response = requests.get(
        PIXABAY_VIDEOS,
        params={"key": api_key, "q": query, "per_page": max_tries},
        timeout=30,
        verify=False,
    )
    response.raise_for_status()
    videos = response.json().get("hits", [])
    if not videos:
        raise MusicError(f"Pixabay: no videos for '{query}'")

    candidates: list[tuple[float, bytes, str, str]] = []
    with tempfile.TemporaryDirectory() as tmpdir:
        tmp = Path(tmpdir)
        for video in videos:
            sizes = video.get("videos", {})
            medium = sizes.get("medium") or sizes.get("small") or sizes.get("tiny")
            if not medium:
                continue
            url = medium.get("url")
            if not url:
                continue
            local_mp4 = tmp / f"{video['id']}.mp4"
            local_mp4.write_bytes(download_bytes(url))
            mean_db = _mean_volume_db(local_mp4)
            if mean_db is not None and mean_db > -45.0:
                track_id = f"pixabay:{video['id']}"
                tags = video.get("tags", query)
                candidates.append((mean_db, local_mp4.read_bytes(), tags, track_id))

    if not candidates:
        raise MusicError(f"Pixabay: no videos with audio for '{query}'")

    mean_db, video_bytes, title, track_id = _select_candidate(
        candidates, used_ids=used_ids, source="Pixabay"
    )
    logger.info("Music from Pixabay %s (%s, %.1f dB)", track_id, query, mean_db)
    return video_bytes, title, track_id


def _pick_local_library_track(
    *,
    preset: str,
    used_ids: set[str],
) -> MusicTrack | None:
    """Pick a studio track from assets/music/{mood}/ (downloaded library)."""
    import random

    from src.media.mixkit_music import load_catalog

    assets_dir = assets_path("music")
    if not assets_dir.is_dir():
        return None

    catalog = load_catalog()
    preset_tags = catalog.get("preset_tags", {}).get(preset, [])
    if not preset_tags:
        preset_tags = ["cinematic", "piano", "orchestral", "epic"]

    patterns = ("*.mp3", "*.m4a", "*.aac", "*.wav")
    candidates: list[tuple[Path, str, str]] = []

    for tag in preset_tags:
        tag_dir = assets_dir / tag
        if tag_dir.is_dir():
            for pattern in patterns:
                for path in tag_dir.glob(pattern):
                    stem = path.stem
                    lib_id = stem.replace("mixkit_", "") if stem.startswith("mixkit_") else stem
                    track_key = f"library:{lib_id}"
                    candidates.append((path, track_key, f"{tag}/{stem}"))

    # Flat files in assets/music/ (user-added)
    for pattern in patterns:
        for path in assets_dir.glob(pattern):
            stem = path.stem
            lib_id = stem.replace("mixkit_", "") if stem.startswith("mixkit_") else stem
            track_key = f"library:{lib_id}"
            candidates.append((path, track_key, stem))

    if not candidates:
        return None

    fresh = [c for c in candidates if c[1] not in used_ids]
    pool = fresh if fresh else candidates
    random.shuffle(pool)
    path, track_key, label = pool[0]
    return MusicTrack(
        path=path,
        source="library",
        title=label,
        query=preset,
        track_id=track_key,
    )


def _pick_anime_ost_track(
    *,
    mood: str = "anime_ost",
    used_ids: set[str],
) -> MusicTrack | None:
    """Pick a track from the downloaded anime OST / phonk pool."""
    import random

    catalog_path = assets_path("music", "anime_ost_catalog.json")
    if not catalog_path.is_file():
        return None

    try:
        catalog = json.loads(catalog_path.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError):
        return None

    pool_key = mood if mood in catalog else "anime_ost"
    tracks = catalog.get(pool_key, [])
    if not tracks:
        # Fallback: try any available pool
        for key in ("anime_ost", "phonk"):
            if catalog.get(key):
                tracks = catalog[key]
                pool_key = key
                break
    if not tracks:
        return None

    assets_dir = assets_path("music", pool_key)
    candidates = []
    for t in tracks:
        fpath = assets_dir / t["file"]
        if fpath.is_file():
            track_key = f"anime_ost:{t['track_id']}"
            if track_key not in used_ids:
                candidates.append((fpath, track_key, t["title"]))

    if not candidates:
        # Reuse least-recent if all exhausted
        for t in tracks:
            fpath = assets_dir / t["file"]
            if fpath.is_file():
                candidates.append((fpath, f"anime_ost:{t['track_id']}", t["title"]))

    if not candidates:
        return None

    random.shuffle(candidates)
    path, track_key, label = candidates[0]
    return MusicTrack(
        path=path,
        source="anime_ost",
        title=label,
        query=mood,
        track_id=track_key,
    )


def fetch_reel_music(
    query: str,
    *,
    preset: str = "",
    pexels_api_key: str = "",
    pixabay_api_key: str = "",
    music_file: Path | None = None,
    cache_dir: Path | None = None,
    avoid_reuse: bool = True,
    prefer_mixkit: bool = True,
    brazilian_hook: bool = True,
) -> MusicTrack:
    """Return a local audio file suitable for muxing into a reel.

    Set brazilian_hook=True to try Brazilian funk/phonk queries first (for scene packs & cards).
    """
    import os

    from src.media.mixkit_music import download_mixkit_mp3, pick_mixkit_track_id

    if music_file:
        if not music_file.is_file():
            raise MusicError(f"Music file not found: {music_file}")
        return MusicTrack(
            path=music_file,
            source="file",
            title=music_file.stem,
            query=query,
            track_id=f"file:{music_file.stem}",
        )

    used_ids = _load_used_track_ids() if avoid_reuse else set()
    cache = cache_dir or output_path("music_cache")
    cache.mkdir(parents=True, exist_ok=True)

    # Skip local library when backend is pexels (larger pool = less reuse)
    import os as _os
    _backend = _os.getenv("MUSIC_BACKEND", "mixkit").strip().lower()
    if _backend != "pexels":
        local = _pick_local_library_track(preset=preset, used_ids=used_ids)
        if local:
            logger.info("Using local music library: %s", local.title)
            _record_used_track(
                track_id=local.track_id,
                source=local.source,
                title=local.title,
                query=query,
            )
            return local

    # Try anime_ost / phonk pool (downloaded no-copyright tracks)
    _ost_mood = "phonk" if brazilian_hook else "anime_ost"
    ost_track = _pick_anime_ost_track(mood=_ost_mood, used_ids=used_ids)
    if ost_track:
        logger.info("Using anime OST pool: %s", ost_track.title)
        _record_used_track(
            track_id=ost_track.track_id,
            source=ost_track.source,
            title=ost_track.title,
            query=query,
        )
        return ost_track

    use_mixkit = prefer_mixkit and os.getenv("MUSIC_BACKEND", "mixkit").strip().lower() != "pexels"

    errors: list[str] = []
    video_bytes: bytes | None = None
    title = query
    source = ""
    track_id = ""

    # Brazilian hook mode: try Pexels/Pixabay with funk query first
    if brazilian_hook:
        brazil_query = BRAZILIAN_HOOK_QUERIES.get(preset, "") or query
        if pexels_api_key:
            try:
                video_bytes, title, track_id = _pick_pexels_video_with_audio(
                    pexels_api_key, brazil_query, used_ids=used_ids
                )
                source = "pexels"
            except Exception as exc:
                errors.append(f"pexels_brazilian: {exc}")
        if video_bytes is None and pixabay_api_key:
            try:
                video_bytes, title, track_id = _pick_pixabay_video_with_audio(
                    pixabay_api_key, brazil_query, used_ids=used_ids
                )
                source = "pixabay"
            except Exception as exc:
                errors.append(f"pixabay_brazilian: {exc}")

    # Fallback: try Mixkit (only if not already found)
    if video_bytes is None and use_mixkit and (preset or query):
        try:
            track_id, mood_tag = pick_mixkit_track_id(
                preset=preset, used_ids=used_ids
            )
            mp3_path = download_mixkit_mp3(track_id, cache_dir=cache)
            track_id_key = f"mixkit:{track_id}"
            title = f"Mixkit {mood_tag} #{track_id}"
            _record_used_track(
                track_id=track_id_key, source="mixkit", title=title, query=query
            )
            logger.info("Using Mixkit studio track %s (%s mood)", track_id, mood_tag)
            return MusicTrack(
                path=mp3_path,
                source="mixkit",
                title=title,
                track_id=track_id_key,
            )
        except Exception as exc:
            logger.warning("Mixkit download unavailable (%s), falling back to Pexels", exc)

    # Last resort: try Pexels/Pixabay with original query
    if video_bytes is None and pexels_api_key:
        try:
            video_bytes, title, track_id = _pick_pexels_video_with_audio(
                pexels_api_key, query, used_ids=used_ids
            )
            source = "pexels"
        except Exception as exc:
            errors.append(f"pexels: {exc}")

    if video_bytes is None and pixabay_api_key:
        try:
            video_bytes, title, track_id = _pick_pixabay_video_with_audio(
                pixabay_api_key, query, used_ids=used_ids
            )
            source = "pixabay"
        except Exception as exc:
            errors.append(f"pixabay: {exc}")

    if video_bytes is None:
        raise MusicError(
            "Could not fetch background music. Set PEXELS_API_KEY, add PIXABAY_API_KEY, "
            f"place a track in assets/music/, or pass --music-file. Errors: {' | '.join(errors)}"
        )

    safe_id = track_id.replace(":", "_")
    audio_path = cache / f"{safe_id}.m4a"
    if audio_path.is_file() and _mean_volume_db(audio_path) is not None:
        logger.info("Reusing cached audio %s", audio_path.name)
    else:
        video_path = cache / f"{safe_id}.mp4"
        video_path.write_bytes(video_bytes)
        _extract_audio(video_path, audio_path)
        video_path.unlink(missing_ok=True)

        mean_db = _mean_volume_db(audio_path)
        if mean_db is None or mean_db <= -45.0:
            audio_path.unlink(missing_ok=True)
            raise MusicError(f"Extracted audio is too quiet ({mean_db} dB)")

    _record_used_track(track_id=track_id, source=source, title=title, query=query)
    return MusicTrack(path=audio_path, source=source, title=title, query=query, track_id=track_id)
