"""Host MP4 files at a public HTTPS URL for Instagram video_url publishing.

IGA (Instagram Login) tokens require video_url — resumable upload is not supported.
On corporate networks most file hosts are blocked; Cloudflare quick tunnels work.
"""

from __future__ import annotations

import contextlib
import logging
import os
import re
import shutil
import socket
import subprocess
import threading
import time
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from typing import Iterator

import requests

logger = logging.getLogger(__name__)

_TUNNEL_URL_RE = re.compile(r"https://[a-z0-9-]+\.trycloudflare\.com", re.I)


class VideoHostingError(RuntimeError):
    """Raised when video hosting or upload fails."""


def _find_free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return sock.getsockname()[1]


def _wait_for_tunnel_ready(public_url: str, *, timeout_seconds: float = 30) -> None:
    """Give trycloudflare DNS/proxy a moment; Meta will retry fetch if we're early."""
    deadline = time.monotonic() + timeout_seconds
    last_error = ""
    while time.monotonic() < deadline:
        try:
            probe = requests.head(public_url, timeout=10, verify=False)
            if probe.status_code < 400:
                return
            last_error = f"HTTP {probe.status_code}"
        except requests.RequestException as exc:
            last_error = str(exc)
        time.sleep(2)
    logger.warning("Tunnel probe did not confirm readiness (%s); continuing anyway", last_error)


def _find_cloudflared() -> str:
    override = os.getenv("CLOUDFLARED_PATH", "").strip()
    if override and Path(override).is_file():
        return override

    found = shutil.which("cloudflared")
    if found:
        return found

    bundled = Path("/tmp/cloudflared")
    if bundled.is_file():
        return str(bundled)

    raise VideoHostingError(
        "cloudflared not found. Install it, set CLOUDFLARED_PATH, or use "
        "CLOUDINARY_* / --video-url / VIDEO_PUBLIC_URL."
    )


def upload_to_litterbox(video_bytes: bytes, *, name: str = "reel.mp4") -> str:
    """Upload a video to litterbox.catbox.moe (1h expiry).

    Args:
        video_bytes: Video data.
        name: Filename.

    Returns:
        Public URL.
    """
    response = requests.post(
        "https://litterbox.catbox.moe/resources/internals/api.php",
        data={"reqtype": "fileupload", "time": "1h"},
        files={"fileToUpload": (name, video_bytes, "video/mp4")},
        timeout=120,
        verify=False,
    )
    if "Cloudflare Gateway" in response.text:
        raise VideoHostingError("litterbox blocked by network firewall")
    response.raise_for_status()
    url = response.text.strip()
    if not url.startswith("https://"):
        raise VideoHostingError(f"litterbox upload failed: {url[:200]}")
    return url


def upload_to_uguu(video_bytes: bytes, *, name: str = "reel.mp4") -> str:
    """Upload via uguu.se — free, no account needed, files expire after a while."""
    response = requests.post(
        "https://uguu.se/upload",
        files={"files[]": (name, video_bytes, "video/mp4")},
        timeout=180,
    )
    payload = response.json()
    if not payload.get("success"):
        raise VideoHostingError(f"uguu upload failed: {payload}")
    url = payload["files"][0]["url"].replace("\\/", "/")
    if not url.startswith("https://"):
        raise VideoHostingError(f"uguu bad URL: {url}")
    return url


def upload_to_cloudinary(
    video_bytes: bytes,
    *,
    cloud_name: str,
    upload_preset: str,
    name: str = "reel",
) -> str:
    """Upload a video to Cloudinary.

    Args:
        video_bytes: Video data.
        cloud_name: Cloudinary cloud name.
        upload_preset: Cloudinary upload preset.
        name: Public ID for the asset.

    Returns:
        Public URL.
    """
    response = requests.post(
        f"https://api.cloudinary.com/v1_1/{cloud_name}/video/upload",
        data={"upload_preset": upload_preset, "public_id": name},
        files={"file": (f"{name}.mp4", video_bytes, "video/mp4")},
        timeout=180,
        verify=False,
    )
    payload = response.json()
    if not response.ok:
        raise VideoHostingError(f"cloudinary upload failed: {payload}")
    url = payload.get("secure_url") or payload.get("url")
    if not url:
        raise VideoHostingError("cloudinary upload succeeded but no URL returned")
    return url


@contextlib.contextmanager
def tunnel_video_file(video_path: Path) -> Iterator[str]:
    """Expose a local MP4 via Cloudflare quick tunnel until the context exits."""
    video_path = video_path.resolve()
    if not video_path.is_file():
        raise VideoHostingError(f"Video not found: {video_path}")

    port = _find_free_port()
    serve_dir = video_path.parent

    class _QuietHandler(SimpleHTTPRequestHandler):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, directory=str(serve_dir), **kwargs)

        def log_message(self, fmt: str, *args) -> None:
            logger.debug("tunnel http: " + fmt, *args)

    httpd = ThreadingHTTPServer(("127.0.0.1", port), _QuietHandler)
    thread = threading.Thread(target=httpd.serve_forever, daemon=True)
    thread.start()

    cloudflared = _find_cloudflared()
    proc = subprocess.Popen(
        [cloudflared, "tunnel", "--url", f"http://127.0.0.1:{port}"],
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
    )

    public_base = ""
    deadline = time.monotonic() + 45
    assert proc.stdout is not None
    while time.monotonic() < deadline:
        line = proc.stdout.readline()
        if not line and proc.poll() is not None:
            break
        match = _TUNNEL_URL_RE.search(line)
        if match:
            public_base = match.group(0)
            break

    if not public_base:
        proc.kill()
        httpd.shutdown()
        raise VideoHostingError("cloudflared tunnel did not return a public URL")

    public_url = f"{public_base}/{video_path.name}"
    logger.info("Video tunnel: %s", public_url)

    try:
        _wait_for_tunnel_ready(public_url)
        yield public_url
    finally:
        proc.kill()
        proc.wait(timeout=5)
        httpd.shutdown()


@contextlib.contextmanager
def host_video_public(
    video_path: Path,
    *,
    video_bytes: bytes | None = None,
    name: str = "",
) -> Iterator[str]:
    """
    Yield a public HTTPS URL for an MP4. Keeps tunnel processes alive until publish completes.

    Priority: VIDEO_PUBLIC_URL → Cloudinary → litterbox → uguu.se → Cloudflare tunnel.
    """
    manual = os.getenv("VIDEO_PUBLIC_URL", "").strip()
    if manual:
        logger.info("Using VIDEO_PUBLIC_URL override")
        yield manual
        return

    data = video_bytes if video_bytes is not None else video_path.read_bytes()
    stem = name or video_path.stem

    cloud_name = os.getenv("CLOUDINARY_CLOUD_NAME", "").strip()
    upload_preset = os.getenv("CLOUDINARY_UPLOAD_PRESET", "").strip()
    if cloud_name and upload_preset:
        url = upload_to_cloudinary(
            data, cloud_name=cloud_name, upload_preset=upload_preset, name=stem
        )
        logger.info("Uploaded to Cloudinary: %s", url)
        yield url
        return

    try:
        url = upload_to_litterbox(data, name=f"{stem}.mp4")
        logger.info("Uploaded to litterbox: %s", url)
        yield url
        return
    except Exception as exc:
        logger.info("litterbox unavailable (%s), trying uguu.se", exc)

    try:
        url = upload_to_uguu(data, name=f"{stem}.mp4")
        logger.info("Uploaded to uguu.se: %s", url)
        yield url
        return
    except Exception as exc:
        logger.info("uguu.se unavailable (%s), using Cloudflare tunnel", exc)

    with tunnel_video_file(video_path) as url:
        yield url
