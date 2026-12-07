"""Generate post images: Pillow news card (default) or OpenAI DALL-E."""

from __future__ import annotations

import textwrap
from io import BytesIO

from PIL import Image, ImageDraw, ImageFont, ImageOps

from src.content.rss import NewsItem

CARD_SIZE = (1080, 1080)
BG_TOP = (25, 20, 55)
BG_BOTTOM = (70, 30, 90)
ACCENT = (255, 105, 180)
TEXT_WHITE = (255, 255, 255)
TEXT_MUTED = (200, 190, 220)

# Anime India–inspired pro palette (event poster / bold social style)
PRO_BG = (8, 8, 14)
PRO_ACCENT = (255, 45, 85)       # hot coral-red
PRO_ACCENT_2 = (255, 184, 0)     # gold badge
PRO_PANEL = (18, 18, 28)
PRO_TEXT = (255, 255, 255)
PRO_MUTED = (180, 180, 200)

_JPEG_QUALITY = 97


def _gradient_background(size: tuple[int, int]) -> Image.Image:
    img = Image.new("RGB", size, BG_TOP)
    draw = ImageDraw.Draw(img)
    w, h = size
    for y in range(h):
        ratio = y / h
        r = int(BG_TOP[0] + (BG_BOTTOM[0] - BG_TOP[0]) * ratio)
        g = int(BG_TOP[1] + (BG_BOTTOM[1] - BG_TOP[1]) * ratio)
        b = int(BG_TOP[2] + (BG_BOTTOM[2] - BG_TOP[2]) * ratio)
        draw.line([(0, y), (w, y)], fill=(r, g, b))
    return img


from src.fonts import load_font


def _dark_canvas() -> Image.Image:
    """Solid dark base with subtle diagonal line texture."""
    img = Image.new("RGB", CARD_SIZE, PRO_BG)
    draw = ImageDraw.Draw(img)
    w, h = CARD_SIZE
    for i in range(-h, w, 40):
        draw.line([(i, 0), (i + h, h)], fill=(25, 25, 40), width=3)
    return img


def _paste_image_in_box(
    base: Image.Image,
    image_bytes: bytes,
    box: tuple[int, int, int, int],
    *,
    radius: int = 20,
) -> None:
    """Fit a photo into a rounded frame with soft shadow effect."""
    x0, y0, x1, y1 = box
    fw, fh = x1 - x0, y1 - y0
    photo = Image.open(BytesIO(image_bytes)).convert("RGBA")
    photo = ImageOps.fit(photo, (fw, fh), method=Image.Resampling.LANCZOS)
    mask = Image.new("L", (fw, fh), 0)
    ImageDraw.Draw(mask).rounded_rectangle([(0, 0), (fw, fh)], radius=radius, fill=255)
    photo.putalpha(mask)
    base.paste(photo, (x0, y0), photo)


def _hero_placeholder(draw: ImageDraw.ImageDraw, box: tuple[int, int, int, int], *, radius: int = 20) -> None:
    """Gradient placeholder when no stock photo is available."""
    x0, y0, x1, y1 = box
    fw, fh = x1 - x0, y1 - y0
    draw.rounded_rectangle(box, radius=radius, fill=(18, 18, 32))
    for y in range(fh):
        ratio = y / fh
        r = int(40 * ratio)
        g = int(40 * ratio)
        b = int(50 * ratio)
        draw.line([(x0, y0 + y), (x1, y0 + y)], fill=(r, g, b))
    draw.text(
        ((x0 + x1) // 2, (y0 + y1) // 2),
        "ANIME NEWS",
        font=load_font(36, bold=True, style="title"),
        fill=(60, 60, 85),
        anchor="mm",
    )


def big_three_card(
    *,
    headline: str = "THE BIG 3 — ONE PIECE • NARUTO • BLEACH",
    summary: str,
    cover_images: list[bytes],
    labels: list[str] | None = None,
    brand: str = "Anime News Daily",
) -> bytes:
    """Triptych hero — three AniList covers side by side (shonen Big 3)."""
    w, h = CARD_SIZE
    img = _dark_canvas()
    draw = ImageDraw.Draw(img)

    for y in range(0, 14):
        t = y / 14
        draw.line([(0, y), (w, y)], fill=(int(255 * (1 - t * 0.35)), int(45), int(85 + 50 * t)))

    draw.rounded_rectangle([(56, 116), (260, 176)], radius=8, fill=PRO_ACCENT_2)
    draw.text((158, 146), "LEGENDS", font=load_font(24, bold=True, style="title"), fill=(20, 20, 20), anchor="mm")
    draw.rounded_rectangle([(w - 320, 116), (w - 56, 176)], radius=8, fill=(16, 16, 24))
    draw.text((w - 188, 146), brand.upper(), font=load_font(20, bold=True, style="title"), fill=PRO_TEXT, anchor="mm")

    names = labels or ["ONE PIECE", "NARUTO", "BLEACH"]
    slot_w = (w - 80 - 20) // 3
    y0, y1 = 100, 600
    for i, cover in enumerate(cover_images[:3]):
        x0 = 40 + i * (slot_w + 10)
        box = (x0, y0, x0 + slot_w, y1)
        _paste_image_in_box(img, cover, box, radius=16)
        draw.rounded_rectangle(box, radius=16, outline=PRO_ACCENT, width=3)
        draw.rectangle([(x0, y1 - 48), (x0 + slot_w, y1)], fill=(0, 0, 0))
        draw.text((x0 + slot_w // 2, y1 - 24), names[i], font=load_font(22, bold=True, style="title"), fill=PRO_TEXT, anchor="mm")

    panel_top = 620
    draw.rounded_rectangle([(40, panel_top), (w - 40, h - 100)], radius=20, fill=PRO_PANEL)
    draw.rectangle([(40, panel_top), (48, h - 100)], fill=PRO_ACCENT_2)
    title_wrapped = textwrap.fill(headline.upper(), width=22)
    draw.multiline_text((72, panel_top + 36), title_wrapped, font=load_font(34, bold=True, style="headline"), fill=PRO_TEXT, spacing=8)
    # Cap summary to prevent overflow into footer
    title_lines = title_wrapped.count("\n") + 1
    title_h = title_lines * 42
    footer_y = h - 100
    max_summary_h = footer_y - (panel_top + 120 + title_h) - 20
    max_summary_lines = max(1, max_summary_h // 30)
    summary_wrapped = textwrap.fill(summary, width=40)
    summary_lines = summary_wrapped.split("\n")
    if len(summary_lines) > max_summary_lines:
        summary_lines = summary_lines[:max_summary_lines]
        summary_lines[-1] = summary_lines[-1][:35] + "..."
        summary_wrapped = "\n".join(summary_lines)
    draw.multiline_text((72, panel_top + 120 + title_h), summary_wrapped, font=load_font(24, style="body"), fill=PRO_MUTED, spacing=6)

    draw.rectangle([(0, h - 100), (w, h)], fill=(0, 0, 0))
    draw.text((48, h - 50), "RANK YOUR BIG 3 IN THE COMMENTS", font=load_font(22, bold=True, style="title"), fill=PRO_ACCENT_2, anchor="lm")

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=_JPEG_QUALITY, optimize=True)
    return buf.getvalue()


def anime_news_card_pro(
    item: NewsItem,
    *,
    brand: str = "Anime News Daily",
    category: str = "NEWS",
    featured_image_bytes: bytes | None = None,
    bg_image_bytes: bytes | None = None,
    badge_color: tuple[int, int, int] | None = None,
    compact: bool = False,
) -> bytes:
    """
    Poster layout with embedded hero image.
    """
    hero_bytes = featured_image_bytes or bg_image_bytes
    w, h = CARD_SIZE
    img = _dark_canvas()
    draw = ImageDraw.Draw(img)

    for y in range(0, 14):
        t = y / 14
        draw.line([(0, y), (w, y)], fill=(int(255 * (1 - t * 0.35)), int(45 * (1 - t * 0.6)), int(85 + 50 * t)))

    hero_box = (40, 100, w - 40, 600)
    if hero_bytes:
        _paste_image_in_box(img, hero_bytes, hero_box, radius=20)
        fade = Image.new("RGBA", (hero_box[2] - hero_box[0], 120), (0, 0, 0, 0))
        fade_draw = ImageDraw.Draw(fade)
        for y in range(120):
            fade_draw.line([(0, y), (hero_box[2] - hero_box[0], y)], fill=(8, 8, 14, int(220 * y / 120)))
        img.paste(fade, (hero_box[0], hero_box[3] - 120), fade)
    else:
        _hero_placeholder(draw, hero_box)

    accent_color = badge_color or PRO_ACCENT_2
    draw.rounded_rectangle(hero_box, radius=20, outline=accent_color, width=4)

    badge_text = category.upper()
    badge_w = max(200, 40 + len(badge_text) * 17)
    draw.rounded_rectangle([(56, 116), (56 + badge_w, 176)], radius=8, fill=accent_color)
    badge_fg = (20, 20, 20)
    draw.text((56 + badge_w // 2, 146), badge_text, font=load_font(24, bold=True, style="title"), fill=badge_fg, anchor="mm")

    draw.rounded_rectangle([(w - 320, 116), (w - 56, 176)], radius=8, fill=(16, 16, 24))
    draw.text((w - 188, 146), brand.upper(), font=load_font(20, bold=True, style="title"), fill=PRO_TEXT, anchor="mm")

    if compact:
        panel_top = 540
        title_font_size = 34
        title_wrap = 35
        summary_font_size = 20
        summary_wrap = 55
        title_line_h = 42
    else:
        panel_top = 600
        title_font_size = 44
        title_wrap = 42
        summary_font_size = 24
        summary_wrap = 68
        title_line_h = 50

    draw.rounded_rectangle([(40, panel_top), (w - 40, h - 100)], radius=20, fill=PRO_PANEL)
    draw.rectangle([(40, panel_top), (48, h - 100)], fill=accent_color)

    title_wrapped = textwrap.fill(item.title.upper(), width=title_wrap)
    draw.multiline_text(
        (72, panel_top + 28), title_wrapped,
        font=load_font(title_font_size, bold=True, style="headline"),
        fill=PRO_TEXT, spacing=6,
    )

    title_lines = title_wrapped.count("\n") + 1
    summary_y = panel_top + 28 + title_lines * title_line_h + 12
    max_summary_lines = (h - 100 - summary_y - 20) // (summary_font_size + 5)
    full_wrapped = textwrap.fill(item.summary, width=summary_wrap)
    if full_wrapped.count("\n") + 1 <= max_summary_lines:
        summary_wrapped = full_wrapped
    else:
        # Pixel-aware truncation: remove words until it fits
        words = item.summary.split()
        for trial_len in range(len(words), 0, -1):
            trial_text = " ".join(words[:trial_len]) + "..."
            trial_wrapped = textwrap.fill(trial_text, width=summary_wrap)
            if trial_wrapped.count("\n") + 1 <= max_summary_lines:
                summary_wrapped = trial_wrapped
                break
        else:
            summary_wrapped = textwrap.fill(words[0][:50] + "...", width=summary_wrap)
    draw.multiline_text(
        (72, summary_y), summary_wrapped,
        font=load_font(summary_font_size, style="body"),
        fill=PRO_MUTED, spacing=5,
    )

    draw.rectangle([(0, h - 100), (w, h)], fill=(0, 0, 0))
    draw.text(
        (48, h - 50), "FOLLOW FOR DAILY ANIME NEWS",
        font=load_font(24, bold=True, style="title"), fill=PRO_TEXT, anchor="lm",
    )
    draw.text(
        (w - 48, h - 50), "SWIPE >",
        font=load_font(22, style="title"), fill=accent_color, anchor="rm",
    )

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=_JPEG_QUALITY, optimize=True)
    return buf.getvalue()


def spoiler_news_card(
    *,
    headline: str,
    summary: str,
    series: str = "ONE PIECE",
    brand: str = "Anime News Daily",
    featured_image_bytes: bytes | None = None,
    bg_image_bytes: bytes | None = None,
) -> bytes:
    """Spoiler alert card — red badge, pro layout."""
    hero_bytes = featured_image_bytes or bg_image_bytes
    display_title = headline if series.upper() in headline.upper() else f"{series}: {headline}"
    item = NewsItem(
        title=display_title,
        summary=summary,
        link="",
        published="",
    )
    w, h = CARD_SIZE
    badge = "RARE SPOILER"
    out = anime_news_card_pro(
        item,
        brand=brand,
        category=badge,
        featured_image_bytes=hero_bytes,
        badge_color=PRO_ACCENT,
    )
    out_img = Image.open(BytesIO(out)).convert("RGB")
    out_draw = ImageDraw.Draw(out_img)
    out_draw.rectangle([(0, h - 100), (w, h)], fill=(0, 0, 0))
    out_draw.text(
        (48, h - 50),
        "⚠️  SPOILERS AHEAD  •  SCROLL PAST IF NOT CAUGHT UP",
        font=load_font(22, bold=True),
        fill=PRO_ACCENT,
        anchor="lm",
    )
    buf = BytesIO()
    out_img.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def news_card_image(item: NewsItem, *, brand: str = "ANIME NEWS", template: str = "pro") -> bytes:
    """Generate a news card image for a NewsItem.

    Args:
        item: The news item.
        brand: Brand name.
        template: 'pro' for poster layout or 'legacy'.

    Returns:
        JPEG bytes.
    """
    if template == "pro":
        return anime_news_card_pro(item, brand=brand.replace("ANIME NEWS", "Anime News Daily"))
    img = _gradient_background(CARD_SIZE)
    draw = ImageDraw.Draw(img)

    draw.rectangle([(60, 60), (1020, 180)], fill=ACCENT)
    draw.text((80, 95), brand, font=load_font(42, bold=True), fill=TEXT_WHITE)

    wrapped = textwrap.fill(item.title, width=22)
    draw.multiline_text((80, 240), wrapped, font=load_font(52, bold=True), fill=TEXT_WHITE, spacing=12)

    summary = item.summary[:200] + ("..." if len(item.summary) > 200 else "")
    summary_wrapped = textwrap.fill(summary, width=38)
    draw.multiline_text((80, 520), summary_wrapped, font=load_font(32), fill=TEXT_MUTED, spacing=8)

    draw.text((80, 980), "Swipe for more • Follow for daily updates", font=load_font(24), fill=TEXT_MUTED)

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=92)
    return buf.getvalue()


def event_thankyou_card(
    *,
    title: str,
    venue: str,
    dates: str,
    highlights: list[str],
    brand: str = "ANIME NEWS DAILY",
    featured_image_bytes: bytes | None = None,
) -> bytes:
    """Event recap — hero photo + highlights panel (Anime India event style)."""
    w, h = CARD_SIZE
    img = _dark_canvas()
    draw = ImageDraw.Draw(img)

    hero_box = (40, 80, w - 40, 520)
    if featured_image_bytes:
        _paste_image_in_box(img, featured_image_bytes, hero_box, radius=20)
        fade = Image.new("RGBA", (hero_box[2] - hero_box[0], 100), (0, 0, 0, 0))
        fade_draw = ImageDraw.Draw(fade)
        for y in range(100):
            fade_draw.line([(0, y), (hero_box[2] - hero_box[0], y)], fill=(8, 8, 14, int(200 * y / 100)))
        img.paste(fade, (hero_box[0], hero_box[3] - 100), fade)
    else:
        _hero_placeholder(draw, hero_box)
    draw.rounded_rectangle(hero_box, radius=20, outline=PRO_ACCENT_2, width=4)

    draw.rounded_rectangle([(56, 96), (240, 156)], radius=8, fill=PRO_ACCENT_2)
    draw.text((148, 126), "EVENT", font=load_font(24, bold=True, style="title"), fill=(20, 20, 20), anchor="mm")

    draw.rounded_rectangle([(40, 540), (w - 40, h - 100)], radius=20, fill=PRO_PANEL)
    draw.text((540, 580), title, font=load_font(36, bold=True, style="headline"), fill=PRO_TEXT, anchor="mm")
    draw.text((540, 630), venue, font=load_font(28, bold=True, style="title"), fill=PRO_ACCENT_2, anchor="mm")
    draw.text((540, 668), dates, font=load_font(22, style="body"), fill=PRO_MUTED, anchor="mm")

    y_pos = 720
    draw.text((72, y_pos), "HIGHLIGHTS", font=load_font(26, bold=True, style="title"), fill=PRO_TEXT)
    y_pos += 44
    for line in highlights[:4]:
        wrapped = textwrap.fill(f"• {line}", width=44)
        draw.multiline_text((72, y_pos), wrapped, font=load_font(22, style="body"), fill=PRO_MUTED, spacing=4)
        y_pos += 28 * (wrapped.count("\n") + 1) + 8

    draw.rectangle([(0, h - 100), (w, h)], fill=(0, 0, 0))
    draw.text((540, h - 50), f"THANK YOU  •  {brand}", font=load_font(24, bold=True, style="title"), fill=PRO_TEXT, anchor="mm")

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=_JPEG_QUALITY, optimize=True)
    return buf.getvalue()


def quote_card_pro(
    *,
    quote_lines: list[str],
    speaker: str = "3RD HOKAGE",
    subtitle: str = "Academy • Konohamaru's Class",
    brand: str = "Anime News Daily",
    category: str = "QUOTE",
    featured_image_bytes: bytes | None = None,
    bg_image_bytes: bytes | None = None,
) -> bytes:
    """Quote card with optional mood photo in hero slot."""
    hero_bytes = featured_image_bytes or bg_image_bytes
    w, h = CARD_SIZE
    img = _dark_canvas()
    draw = ImageDraw.Draw(img)
    fire = (255, 120, 40)

    hero_box = (40, 100, w - 40, 420)
    if hero_bytes:
        _paste_image_in_box(img, hero_bytes, hero_box, radius=20)
    else:
        _hero_placeholder(draw, hero_box)
    draw.rounded_rectangle(hero_box, radius=20, outline=fire, width=3)

    draw.rounded_rectangle([(56, 116), (200, 176)], radius=8, fill=fire)
    draw.text((128, 146), category.upper(), font=load_font(22, bold=True, style="title"), fill=(20, 20, 20), anchor="mm")

    draw.rounded_rectangle([(40, 450), (w - 40, h - 100)], radius=20, fill=PRO_PANEL)
    full_quote = " ".join(quote_lines)
    wrapped = textwrap.fill(f'"{full_quote}"', width=26)
    draw.multiline_text((540, 560), wrapped, font=load_font(34, bold=True, style="headline"), fill=PRO_TEXT, anchor="mm", spacing=10, align="center")
    draw.text((540, 720), f"— {speaker}", font=load_font(28, bold=True, style="title"), fill=fire, anchor="mm")
    draw.text((540, 760), subtitle, font=load_font(22, style="body"), fill=PRO_MUTED, anchor="mm")

    draw.rectangle([(0, h - 100), (w, h)], fill=(0, 0, 0))
    draw.text((48, h - 50), f"{brand.upper()}  •  DOUBLE TAP IF THIS HIT", font=load_font(22, bold=True, style="title"), fill=PRO_TEXT, anchor="lm")

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=_JPEG_QUALITY, optimize=True)
    return buf.getvalue()


def hokage_speech_card(
    *,
    quote_lines: list[str],
    speaker: str = "3RD HOKAGE",
    subtitle: str = "Academy • Konohamaru's Class",
    brand: str = "WILL OF FIRE",
    bg_image_bytes: bytes | None = None,
) -> bytes:
    """Konoha-themed quote card (pro template — no copyrighted character renders)."""
    return quote_card_pro(
        quote_lines=quote_lines,
        speaker=speaker,
        subtitle=subtitle,
        brand=brand if brand != "WILL OF FIRE" else "Anime News Daily",
        category="QUOTE",
        bg_image_bytes=bg_image_bytes,
    )


def fight_debate_card(
    *,
    fighter_left: str,
    fighter_right: str,
    subtitle: str = "CHUNIN EXAMS",
    question: str = "TOP 5 ANIME FIGHT?",
    brand: str = "ANIME DEBATE",
    left_image_bytes: bytes | None = None,
    right_image_bytes: bytes | None = None,
) -> bytes:
    """VS debate card with two photo slots (stock or your own images)."""
    w, h = CARD_SIZE
    img = _dark_canvas()
    draw = ImageDraw.Draw(img)

    draw.rounded_rectangle([(48, 48), (200, 108)], radius=8, fill=PRO_ACCENT_2)
    draw.text((124, 78), "DEBATE", font=load_font(24, bold=True, style="title"), fill=(20, 20, 20), anchor="mm")
    draw.text((w - 48, 78), brand, font=load_font(22, bold=True, style="title"), fill=PRO_MUTED, anchor="rm")

    left_box = (40, 130, w // 2 - 20, 620)
    right_box = (w // 2 + 20, 130, w - 40, 620)
    for box, name, photo in [
        (left_box, fighter_left, left_image_bytes),
        (right_box, fighter_right, right_image_bytes),
    ]:
        if photo:
            _paste_image_in_box(img, photo, box, radius=16)
        else:
            _hero_placeholder(draw, box)
        draw.rounded_rectangle(box, radius=16, outline=PRO_ACCENT, width=3)
        draw.rounded_rectangle([(box[0], box[3] - 56), (box[2], box[3])], radius=0, fill=(0, 0, 0))
        draw.text(((box[0] + box[2]) // 2, box[3] - 28), name, font=load_font(28, bold=True, style="title"), fill=PRO_TEXT, anchor="mm")

    draw.ellipse([(w // 2 - 60, 360), (w // 2 + 60, 480)], fill=PRO_ACCENT_2)
    draw.text((w // 2, 420), "VS", font=load_font(52, bold=True, style="headline"), fill=(20, 20, 20), anchor="mm")

    draw.rounded_rectangle([(40, 640), (w - 40, h - 100)], radius=20, fill=PRO_PANEL)
    draw.text((w // 2, 690), subtitle, font=load_font(28, bold=True, style="title"), fill=PRO_ACCENT_2, anchor="mm")
    draw.text((w // 2, 750), question, font=load_font(34, bold=True, style="headline"), fill=PRO_TEXT, anchor="mm")
    draw.text((w // 2, 810), "Comment your pick", font=load_font(24, style="body"), fill=PRO_MUTED, anchor="mm")

    draw.rectangle([(0, h - 100), (w, h)], fill=(0, 0, 0))
    draw.text((w // 2, h - 50), "ANIME DEBATE  •  TAG A FRIEND", font=load_font(22, bold=True, style="title"), fill=PRO_TEXT, anchor="mm")

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=_JPEG_QUALITY, optimize=True)
    return buf.getvalue()


def ranking_list_card(
    *,
    title: str,
    subtitle: str = "RANKED",
    entries: list[tuple[int, str, str]],
    brand: str = "Anime News Daily",
    category: str = "RANKING",
    footer: str = "Agree or disagree? Rank them in the comments 👇",
    featured_image_bytes: bytes | None = None,
) -> bytes:
    """Numbered ranking list — e.g. Top Genjutsu users."""
    w, h = CARD_SIZE
    img = _dark_canvas()
    draw = ImageDraw.Draw(img)

    hero_box = (40, 72, w - 40, 340)
    if featured_image_bytes:
        _paste_image_in_box(img, featured_image_bytes, hero_box, radius=20)
        fade = Image.new("RGBA", (hero_box[2] - hero_box[0], 80), (0, 0, 0, 0))
        fade_draw = ImageDraw.Draw(fade)
        for y in range(80):
            fade_draw.line([(0, y), (hero_box[2] - hero_box[0], y)], fill=(8, 8, 14, int(220 * y / 80)))
        img.paste(fade, (hero_box[0], hero_box[3] - 80), fade)
    else:
        _hero_placeholder(draw, hero_box)
    draw.rounded_rectangle(hero_box, radius=20, outline=PRO_ACCENT, width=3)

    draw.rounded_rectangle([(56, 88), (220, 148)], radius=8, fill=PRO_ACCENT_2)
    draw.text((138, 118), category.upper(), font=load_font(22, bold=True, style="title"), fill=(20, 20, 20), anchor="mm")
    draw.text((w // 2, 300), title.upper(), font=load_font(40, bold=True, style="headline"), fill=PRO_TEXT, anchor="mm")
    draw.text((w // 2, 348), subtitle.upper(), font=load_font(26, bold=True, style="title"), fill=PRO_ACCENT_2, anchor="mm")

    panel_top = 360
    draw.rounded_rectangle([(40, panel_top), (w - 40, h - 100)], radius=20, fill=PRO_PANEL)
    y_pos = panel_top + 28
    for rank, name, note in entries:
        rank_color = PRO_ACCENT_2 if rank <= 3 else PRO_ACCENT if rank <= 5 else PRO_MUTED
        draw.rounded_rectangle([(56, y_pos), (110, y_pos + 44)], radius=8, fill=rank_color)
        draw.text((83, y_pos + 22), f"#{rank}", font=load_font(22, bold=True, style="title"), fill=(20, 20, 20), anchor="mm")
        draw.text((130, y_pos + 14), name, font=load_font(28, bold=True, style="title"), fill=PRO_TEXT, anchor="lm")
        if note:
            draw.text((130, y_pos + 44), note, font=load_font(20, style="body"), fill=PRO_MUTED, anchor="lm")
            y_pos += 72
        else:
            y_pos += 56

    draw.rectangle([(0, h - 100), (w, h)], fill=(0, 0, 0))
    draw.text((w // 2, h - 72), footer, font=load_font(22, bold=True, style="title"), fill=PRO_TEXT, anchor="mm")
    draw.text((w // 2, h - 38), f"{brand.upper()}  •  TAG A FRIEND", font=load_font(20, bold=True, style="title"), fill=PRO_MUTED, anchor="mm")

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=_JPEG_QUALITY, optimize=True)
    return buf.getvalue()


def anime_news_text_card(
    item: NewsItem,
    *,
    brand: str = "Anime News Daily",
    category: str = "NEWS",
    badge_color: tuple[int, int, int] | None = None,
) -> bytes:
    """Fullscreen text card — no hero image, text uses full canvas."""
    w, h = CARD_SIZE
    img = _dark_canvas()
    draw = ImageDraw.Draw(img)

    for y in range(0, 14):
        t = y / 14
        draw.line([(0, y), (w, y)], fill=(int(255 * (1 - t * 0.35)), int(45 * (1 - t * 0.6)), int(85 + 50 * t)))

    badge_fill = badge_color or PRO_ACCENT_2
    badge_text = category.upper()
    badge_w = max(200, 40 + len(badge_text) * 17)
    draw.rounded_rectangle([(56, 116), (56 + badge_w, 176)], radius=8, fill=badge_fill)
    badge_fg = (255, 255, 255) if badge_fill == PRO_ACCENT else (20, 20, 20)
    draw.text((56 + badge_w // 2, 146), badge_text, font=load_font(24, bold=True, style="title"), fill=badge_fg, anchor="mm")

    draw.rounded_rectangle([(w - 320, 116), (w - 56, 176)], radius=8, fill=(16, 16, 24))
    draw.text((w - 188, 146), brand.upper(), font=load_font(20, bold=True, style="title"), fill=PRO_TEXT, anchor="mm")

    panel_top = 220
    draw.rounded_rectangle([(40, panel_top), (w - 40, h - 100)], radius=20, fill=PRO_PANEL)
    draw.rectangle([(40, panel_top), (48, h - 100)], fill=badge_fill)

    title_wrapped = textwrap.fill(item.title.upper(), width=20)
    draw.multiline_text(
        (72, panel_top + 40), title_wrapped,
        font=load_font(48, bold=True, style="headline"),
        fill=PRO_TEXT, spacing=10,
    )

    title_lines = title_wrapped.count("\n") + 1
    summary_y = panel_top + 40 + title_lines * 56 + 24
    summary = item.summary[:180] + ("..." if len(item.summary) > 180 else "")
    summary_wrapped = textwrap.fill(summary, width=36)
    draw.multiline_text(
        (72, summary_y), summary_wrapped,
        font=load_font(30, style="body"),
        fill=PRO_MUTED, spacing=8,
    )

    draw.rectangle([(0, h - 100), (w, h)], fill=(0, 0, 0))
    draw.text(
        (48, h - 50), "FOLLOW FOR DAILY ANIME NEWS",
        font=load_font(24, bold=True, style="title"), fill=PRO_TEXT, anchor="lm",
    )
    draw.text(
        (w - 48, h - 50), "SWIPE >",
        font=load_font(22, style="title"), fill=badge_fill, anchor="rm",
    )

    buf = BytesIO()
    img.save(buf, format="JPEG", quality=_JPEG_QUALITY, optimize=True)
    return buf.getvalue()


def image_with_openai(item: NewsItem, *, api_key: str) -> bytes:
    """Generate a DALL-E image for a news item.

    Args:
        item: The news item.
        api_key: OpenAI API key.

    Returns:
        PNG bytes.
    """
    from openai import OpenAI

    client = OpenAI(api_key=api_key)
    prompt = (
        "Instagram square news graphic for anime fans. "
        f"Theme: {item.title}. "
        "Bold typography, cinematic anime art style, vibrant colors, "
        "no real logos, no copyrighted characters, original artwork only."
    )

    result = client.images.generate(
        model="dall-e-3",
        prompt=prompt,
        size="1024x1024",
        response_format="b64_json",
    )
    import base64

    b64 = result.data[0].b64_json
    if not b64:
        raise ValueError("DALL-E returned no image data")
    return base64.b64decode(b64)
