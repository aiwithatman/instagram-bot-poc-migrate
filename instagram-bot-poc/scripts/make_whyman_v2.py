"""Repost whyman story with zoom + lofi Time + voiceover."""

from pathlib import Path
from io import BytesIO
import subprocess
import sys
import os
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
load_dotenv(ROOT / ".env")

from PIL import Image, ImageFilter, ImageOps

from src.content.image_gen import anime_news_card_pro
from src.content.rss import NewsItem
from src.media.rvc import text_to_peter_griffin_sync
from src.client import InstagramPublisher
from src.config import Settings
from src.media.hosting import upload_to_imgbb

def _center_zoom(img: Image.Image, scale: float = 2.0) -> Image.Image:
    w, h = img.size
    new_w = int(w / scale)
    new_h = int(h / scale)
    left = (w - new_w) // 2
    top = (h - new_h) // 2
    cropped = img.crop((left, top, left + new_w, top + new_h))
    return cropped.resize((w, h), Image.LANCZOS)

# ── 1. Generate card with 2x zoom ──────────────────────────────────
raw = Image.open(ROOT / "output" / "whyman_moon.jpg")
zoomed = _center_zoom(raw, scale=2.0)
buf = BytesIO()
zoomed.save(buf, format="JPEG", quality=95)
img_bytes = buf.getvalue()

item = NewsItem(
    title="Who do you think is Why-Man?",
    summary="The man sending messages from the moon. Dr. STONE Science Future finale is here.",
    link="",
    published="",
)

card_bytes = anime_news_card_pro(
    item,
    brand="Anime News Daily",
    category="DR. STONE",
    featured_image_bytes=img_bytes,
    compact=True,
)

# ── 2. Pad to 9:16 story ───────────────────────────────────────────
def pad_story(image_bytes: bytes) -> bytes:
    src = Image.open(BytesIO(image_bytes)).convert("RGB")
    w, h = src.size
    target_w, target_h = 1080, 1920
    canvas = Image.new("RGB", (target_w, target_h), (8, 8, 14))
    blurred = ImageOps.fit(src, (target_w, target_h), method=Image.LANCZOS)
    for _ in range(3):
        blurred = blurred.filter(ImageFilter.GaussianBlur(radius=20))
    canvas.paste(blurred, (0, 0))
    paste_h = min(h, target_h - 80)
    paste_w = int(paste_h * w / h)
    if paste_w > target_w:
        paste_w = target_w
        paste_h = int(paste_w * h / w)
    resized = src.resize((paste_w, paste_h), Image.LANCZOS)
    x = (target_w - paste_w) // 2
    y = (target_h - paste_h) // 2
    canvas.paste(resized, (x, y))
    b = BytesIO()
    canvas.save(b, format="JPEG", quality=95)
    return b.getvalue()

story_img_bytes = pad_story(card_bytes)

# ── 3. Trim lofi Time to ~8s intro ─────────────────────────────────
lofi_path = ROOT / "output" / "lofi_time_trim.mp3"
subprocess.run(
    ["ffmpeg", "-y", "-i", str(ROOT / "output" / "lofi_time_full.mp3"),
     "-t", "8", "-c:a", "libmp3lame", "-q:a", "2", str(lofi_path)],
    capture_output=True
)
print(f"Music trimmed: {lofi_path}")

# ── 4. Generate voiceover (Peter Griffin) ──────────────────────────
tts_text = "Who do you think is Why-Man? The man sending messages from the moon."
tts_path = ROOT / "output" / "whyman_tts.wav"
text_to_peter_griffin_sync(tts_text, str(tts_path))
print(f"Peter Griffin voiceover: {tts_path} ({tts_path.stat().st_size//1024} KB)")

stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
video_path = ROOT / "output" / f"whyman_story_{stamp}.mp4"
img_path = ROOT / "output" / f"whyman_story_img_{stamp}.jpg"
img_path.write_bytes(story_img_bytes)

result = subprocess.run(
    ["ffmpeg", "-y",
     "-loop", "1", "-i", str(img_path),
     "-i", str(tts_path),
     "-i", str(lofi_path),
     "-filter_complex",
     "[1:a]volume=1.0[tts];"
     "[2:a]volume=0.12,atrim=0:5[music];"
     "[tts][music]amix=inputs=2:duration=first[a]",
     "-map", "0:v", "-map", "[a]",
     "-c:v", "libx264", "-t", "5",
     "-pix_fmt", "yuv420p", "-vf", "scale=1080:1920",
     "-c:a", "aac", "-b:a", "128k",
     "-shortest",
     str(video_path)],
    capture_output=True, text=True
)
tts_path.unlink()
img_path.unlink()
if result.returncode != 0:
    print(f"ffmpeg mix failed: {result.stderr[-800:]}")
    sys.exit(1)
print(f"Video (with mixed audio): {video_path} ({video_path.stat().st_size//1024} KB)")

# ── 6. Upload and publish ──────────────────────────────────────────
settings = Settings.from_env(require_meta=True)
publisher = InstagramPublisher(
    access_token=settings.meta_access_token,
    ig_user_id=settings.ig_user_id,
    api_version=settings.graph_api_version,
)

from src.media.video_hosting import host_video_public

with host_video_public(video_path, video_bytes=None, name=video_path.stem) as video_url:
    container_id = publisher.create_media_container(
        caption="",
        video_url=video_url,
        media_type="STORIES",
    )
    publisher.wait_for_container(container_id, timeout_seconds=120)
    media_id = publisher.publish_container(container_id)

print(f"Story published! media_id={media_id}")
video_path.unlink()
