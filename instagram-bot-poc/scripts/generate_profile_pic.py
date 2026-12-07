"""Generate profile picture with original anime-style mascot characters."""

from __future__ import annotations

import sys
from io import BytesIO
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

SIZE = 1080
OUT = ROOT / "output" / "profile_pic.jpg"


def _font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:

    candidates = [
        "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
        "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    ]
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size)
    return ImageFont.load_default()


def _draw_chibi(draw: ImageDraw.ImageDraw, cx: int, cy: int, scale: float, hair: tuple, skin: tuple, outfit: tuple, hair_spikes: list[tuple[int, int]]) -> None:
  """Original chibi mascot — not based on any licensed character."""
  s = scale
  # body
  draw.ellipse([(cx - 55*s, cy + 30*s), (cx + 55*s, cy + 130*s)], fill=outfit)
  # head
  draw.ellipse([(cx - 70*s, cy - 80*s), (cx + 70*s, cy + 60*s)], fill=skin)
  # hair base
  draw.ellipse([(cx - 78*s, cy - 95*s), (cx + 78*s, cy + 20*s)], fill=hair)
  for dx, dy in hair_spikes:
    draw.polygon([
      (cx + dx*s*0.8, cy + dy*s*0.8),
      (cx + (dx+15)*s, cy + (dy-35)*s),
      (cx + (dx+30)*s, cy + dy*s*0.5),
    ], fill=hair)
  # eyes (anime style)
  for ex in (-28, 28):
    draw.ellipse([(cx + ex*s - 18*s, cy - 15*s), (cx + ex*s + 18*s, cy + 18*s)], fill=(255, 255, 255))
    draw.ellipse([(cx + ex*s - 12*s, cy - 8*s), (cx + ex*s + 12*s, cy + 12*s)], fill=(40, 60, 120))
    draw.ellipse([(cx + ex*s - 5*s, cy - 12*s), (cx + ex*s + 2*s, cy - 5*s)], fill=(255, 255, 255))
  # blush
  for bx in (-40, 40):
    draw.ellipse([(cx + bx*s - 12*s, cy + 8*s), (cx + bx*s + 12*s, cy + 22*s)], fill=(255, 160, 170))
  # mouth
  draw.arc([(cx - 12*s, cy + 18*s), (cx + 12*s, cy + 32*s)], 10, 170, fill=(180, 100, 100), width=max(2, int(3*s)))


def generate() -> bytes:
  img = Image.new("RGB", (SIZE, SIZE), (18, 12, 42))
  draw = ImageDraw.Draw(img)

  # starry gradient sky
  for y in range(SIZE):
    t = y / SIZE
    draw.line([(0, y), (SIZE, y)], fill=(int(18 + 30*t), int(12 + 20*t), int(42 + 40*t)))
  import random
  random.seed(42)
  for _ in range(80):
    x, y = random.randint(0, SIZE), random.randint(0, SIZE)
    r = random.randint(1, 3)
    draw.ellipse([(x-r, y-r), (x+r, y+r)], fill=(255, 255, 255))

  # three original anime mascots
  _draw_chibi(draw, 280, 520, 1.1, (255, 120, 50), (255, 220, 190), (255, 70, 90),
              [(-50, -60), (-20, -75), (10, -80), (40, -70)])
  _draw_chibi(draw, 540, 480, 1.25, (60, 40, 30), (255, 210, 180), (70, 130, 255),
              [(-55, -55), (-25, -78), (5, -82), (35, -72), (55, -58)])
  _draw_chibi(draw, 800, 520, 1.1, (240, 240, 80), (255, 225, 195), (120, 220, 100),
              [(-45, -58), (-15, -72), (20, -76), (48, -62)])

  # brand banner
  draw.rounded_rectangle([(80, 60), (1000, 200)], radius=24, fill=(0, 0, 0, 180))
  draw.rounded_rectangle([(80, 60), (1000, 200)], radius=24, outline=(255, 105, 180), width=4)
  draw.text((540, 130), "ANIME NEWS DAILY", font=_font(56, bold=True), fill=(255, 255, 255), anchor="mm")

  draw.text((540, 980), "🇮🇳  India  •  News  •  Debates", font=_font(28), fill=(200, 190, 230), anchor="mm")

  buf = BytesIO()
  img.save(buf, format="JPEG", quality=95)
  return buf.getvalue()


def main() -> int:
  OUT.parent.mkdir(exist_ok=True)
  OUT.write_bytes(generate())
  print(f"Saved {OUT}")
  return 0


if __name__ == "__main__":
  raise SystemExit(main())
