"""Shared system font resolver — try multiple OS paths before falling back to default.

Font strategy:
- HEADLINE: Impact (bold, condensed, poster feel)
- TITLE: Segoe UI Bold (clean modern sans-serif)
- BODY: Segoe UI (readable)
- JAPANESE: Yu Gothic Bold (authentic for anime text)
"""

from __future__ import annotations

from pathlib import Path

from PIL import ImageFont

_FONT_CACHE: dict[str, ImageFont.FreeTypeFont | ImageFont.ImageFont] = {}


def _try_font(paths: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont | None:
    for p in paths:
        path = Path(p)
        if path.is_file():
            try:
                return ImageFont.truetype(str(path), size)
            except OSError:
                continue
    return None


def load_font(size: int, bold: bool = False, style: str = "auto") -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    """Load a font by style.

    Args:
        size: Font size in points.
        bold: Whether to use bold weight.
        style: 'headline' (Impact), 'title' (Segoe UI Bold), 'body' (Segoe UI),
               'japanese' (Yu Gothic Bold), or 'auto' (Segoe UI, arial fallback).
    """
    key = f"{style}_{size}_{bold}"
    cached = _FONT_CACHE.get(key)
    if cached:
        return cached

    font: ImageFont.FreeTypeFont | ImageFont.ImageFont | None = None

    if style == "headline":
        font = _try_font([
            "C:/Windows/Fonts/impact.ttf",
            "/System/Library/Fonts/Supplemental/Impact.ttf",
            "C:/Windows/Fonts/arialbd.ttf",
        ], size)
    elif style == "title":
        font = _try_font([
            "C:/Windows/Fonts/segoeuib.ttf" if bold else "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/calibrib.ttf" if bold else "C:/Windows/Fonts/calibri.ttf",
            "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        ], size)
    elif style == "japanese":
        font = _try_font([
            "C:/Windows/Fonts/YuGothB.ttc",
            "C:/Windows/Fonts/YuGothM.ttc",
            "C:/Windows/Fonts/msgothic.ttc",
            "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
        ], size)
    elif style == "body":
        font = _try_font([
            "C:/Windows/Fonts/segoeui.ttf",
            "C:/Windows/Fonts/arial.ttf",
        ], size)

    if font is None:
        candidates = [
            "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf",
            "/System/Library/Fonts/Supplemental/Arial Bold.ttf" if bold else "/System/Library/Fonts/Supplemental/Arial.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf" if bold else "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]
        font = _try_font(candidates, size)

    if font is None:
        font = ImageFont.load_default()

    _FONT_CACHE[key] = font
    return font
