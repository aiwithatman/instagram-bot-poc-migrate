"""Text-to-speech for reel voiceovers — edge-tts (free, natural), gTTS fallback, ElevenLabs paid."""

from __future__ import annotations

import asyncio
import json
import logging
import subprocess
import tempfile
from io import BytesIO
from pathlib import Path

import edge_tts
from gtts import gTTS
from imageio_ffmpeg import get_ffmpeg_exe as ffmpeg_exe
import requests

logger = logging.getLogger(__name__)

ELEVENLABS_URL = "https://api.elevenlabs.io/v1/text-to-speech/{voice_id}"

ELEVEN_VOICES: dict[str, str] = {
    "bella": "EXAVITQu4vr2J7MAMTYF",
    "rachel": "21m00Tcm4TlvDq8ikWAM",
    "antoni": "ErXwobaR1W3Qp5tNqYkG",
    "adam": "pNInz6obpgDQGcFmaJgB",
    "sam": "yoZ06aMxZJJ28mfd3POQ",
}

EDGE_VOICES: dict[str, str] = {
    "jenny": "en-US-JennyNeural",
    "guy": "en-US-GuyNeural",
    "aria": "en-US-AriaNeural",
    "davis": "en-US-ChristopherNeural",
    "sonia": "en-GB-SoniaNeural",
    "ryan": "en-GB-RyanNeural",
    "jane": "en-GB-JaneNeural",
}

FALLBACK_VOICE = "jenny"


class TTSError(Exception):
    """Raised when text-to-speech generation fails."""


def generate_tts(
    text: str,
    *,
    api_key: str | None = None,
    voice: str = "jenny",
    backend: str = "edge",
    rate: str = "+20%",
) -> bytes:
    """Convert text to speech, returning MP3 bytes.

    backend="edge"      — Microsoft Edge neural TTS (free, natural, default)
    backend="gtts"      — Google TTS (free, robotic)
    backend="elevenlabs" — ElevenLabs (requires ELEVENLABS_API_KEY)
    """
    if not text.strip():
        raise TTSError("TTS text is empty")
    if backend == "edge":
        return _edge_tts(text, voice=voice, rate=rate)
    if backend == "elevenlabs":
        return _elevenlabs_tts(text, api_key=api_key, voice=voice)
    return _gtts_tts(text)


def _edge_tts(text: str, voice: str = "jenny", rate: str = "+20%") -> bytes:
    """Edge TTS — free, neural, natural-sounding."""
    voice_id = EDGE_VOICES.get(voice.lower(), EDGE_VOICES[FALLBACK_VOICE])
    with tempfile.TemporaryDirectory() as tmpdir:
        out = Path(tmpdir) / "tts.mp3"
        try:
            asyncio.run(
                edge_tts.Communicate(text, voice=voice_id, rate=rate).save(str(out))
            )
        except Exception as exc:
            raise TTSError(f"edge-tts failed: {exc}")
        return out.read_bytes()


def _gtts_tts(text: str) -> bytes:
    """gTTS — free, no API key required."""
    try:
        buf = BytesIO()
        tts = gTTS(text=text, lang="en", slow=False)
        tts.write_to_fp(buf)
        buf.seek(0)
        return buf.read()
    except Exception as exc:
        raise TTSError(f"gTTS failed: {exc}")


def _elevenlabs_tts(text: str, *, api_key: str | None, voice: str = "bella") -> bytes:
    """ElevenLabs TTS (requires paid plan or pre-March-2026 account)."""
    if not api_key:
        raise TTSError("ELEVENLABS_API_KEY is required for elevenlabs backend")
    voice_id = ELEVEN_VOICES.get(voice.lower(), "EXAVITQu4vr2J7MAMTYF")
    url = ELEVENLABS_URL.format(voice_id=voice_id)

    response = requests.post(
        url,
        headers={
            "xi-api-key": api_key,
            "Content-Type": "application/json",
        },
        json={
            "text": text,
            "model_id": "eleven_monolingual_v1",
            "voice_settings": {"stability": 0.35, "similarity_boost": 0.75},
        },
        timeout=60,
    )

    if response.status_code == 401:
        raise TTSError("ElevenLabs: invalid API key")
    if response.status_code == 429:
        raise TTSError("ElevenLabs: rate limited — free tier quota may be exhausted")

    response.raise_for_status()
    content_type = response.headers.get("content-type", "")
    if "audio" not in content_type and not content_type.startswith("application/octet"):
        try:
            err = response.json()
            raise TTSError(f"ElevenLabs: {err.get('detail', err)}")
        except (json.JSONDecodeError, ValueError):
            raise TTSError(f"ElevenLabs: unexpected response ({response.status_code})")

    return response.content


def script_from_preset(title: str, summary: str) -> str:
    """Build a TTS script from title and summary.

    Args:
        title: The title.
        summary: The summary text.

    Returns:
        Script text.
    """
    return f"{title}. {summary}"


def script_from_item(title: str, summary: str, brand: str = "Anime News Daily") -> str:
    """Build a TTS script from title, summary, and brand.

    Args:
        title: The title.
        summary: The summary text.
        brand: Brand name for the outro.

    Returns:
        Script text.
    """
    clean = summary.strip().rstrip(".")
    return f"{title}. {clean}. Follow {brand} for more anime news."


def mix_tts_with_music(
    tts_bytes: bytes,
    music_path: Path | None,
    *,
    output_path: Path,
    music_volume: float = 0.08,
    tts_volume: float = 1.0,
) -> Path:
    """Mix TTS voiceover with quiet background music using ffmpeg."""
    ffmpeg = ffmpeg_exe()
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with tempfile.TemporaryDirectory() as tmpdir:
        tts_path = Path(tmpdir) / "tts.mp3"
        tts_path.write_bytes(tts_bytes)

        if music_path and music_path.is_file():
            filter_complex = (
                f"[0:a]volume={tts_volume}[tts];"
                f"[1:a]volume={music_volume},aloop=loop=-1:size=2e+09,"
                f"atrim=0:{_audio_duration_ffprobe(tts_path)}[music];"
                f"[tts][music]amix=inputs=2:duration=first[a]"
            )
            cmd = [
                ffmpeg, "-y",
                "-i", str(tts_path),
                "-i", str(music_path),
                "-filter_complex", filter_complex,
                "-map", "[a]",
                "-c:a", "aac",
                "-b:a", "128k",
                str(output_path),
            ]
        else:
            cmd = [
                ffmpeg, "-y",
                "-i", str(tts_path),
                "-c:a", "aac",
                "-b:a", "128k",
                str(output_path),
            ]

        result = subprocess.run(cmd, capture_output=True, text=True)
        if result.returncode != 0:
            raise TTSError(f"ffmpeg mix failed: {result.stderr[-500:]}")

    return output_path


def _audio_duration_ffprobe(audio_path: Path) -> float:
    """Get audio duration in seconds via ffmpeg/ffprobe."""
    ffmpeg = ffmpeg_exe()
    ffprobe = str(ffmpeg).replace("ffmpeg", "ffprobe")
    exe = ffprobe if Path(ffprobe).is_file() else ffmpeg
    if "ffprobe" in exe:
        result = subprocess.run(
            [exe, "-v", "quiet", "-print_format", "json", "-show_format", str(audio_path)],
            capture_output=True, text=True,
        )
        try:
            data = json.loads(result.stdout)
            return float(data.get("format", {}).get("duration", 5))
        except (json.JSONDecodeError, ValueError, TypeError):
            return 5.0
    result = subprocess.run(
        [exe, "-i", str(audio_path), "-f", "null", "-"],
        capture_output=True, text=True,
    )
    for line in (result.stderr or "").splitlines():
        if "Duration" in line:
            parts = line.strip().split(",")
            for p in parts:
                if "Duration" in p:
                    dur_str = p.split("Duration:", 1)[-1].strip().split(".")[0]
                    h, m, s = dur_str.split(":")
                    return int(h) * 3600 + int(m) * 60 + float(s)
    return 5.0
