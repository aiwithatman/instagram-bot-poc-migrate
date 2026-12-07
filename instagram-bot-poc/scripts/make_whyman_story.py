"""Generate a whyman story card using the pro template (zoomed hero + music)."""
from pathlib import Path
from io import BytesIO
import sys

from PIL import Image, ImageFilter, ImageOps

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.content.image_gen import anime_news_card_pro
from src.content.rss import NewsItem


def _center_zoom(img: Image.Image, scale: float = 1.4) -> Image.Image:
    """Crop center and scale up to zoom in."""
    w, h = img.size
    new_w = int(w / scale)
    new_h = int(h / scale)
    left = (w - new_w) // 2
    top = (h - new_h) // 2
    cropped = img.crop((left, top, left + new_w, top + new_h))
    return cropped.resize((w, h), Image.LANCZOS)


def pad_square(image_bytes: bytes) -> bytes:
    src = Image.open(BytesIO(image_bytes)).convert("RGB")
    w, h = src.size
    target_w, target_h = 1080, 1920
    if w == target_w and h == target_h:
        return image_bytes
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
    buf = BytesIO()
    canvas.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


# Load and zoom the whyman image
raw = Image.open(ROOT / "output" / "whyman_moon.jpg")
zoomed = _center_zoom(raw, scale=1.4)
buf = BytesIO()
zoomed.save(buf, format="JPEG", quality=95)
img_bytes = buf.getvalue()

item = NewsItem(
    title="Who do you think is Why-Man?",
    summary="The man sending messages from the moon. Dr. STONE Science Future finale is here \u2014 the end of an era. 10 billion percent science, adventure, and the answer to the greatest mystery. No spoilers, just pure hype.",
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

story_bytes = pad_square(card_bytes)

out = ROOT / "output" / "whyman_story_preview.jpg"
out.write_bytes(story_bytes)
print(f"Saved: {out} ({out.stat().st_size // 1024} KB)")
