"""Generate v2 updates card with real data and Agency FB fonts."""
from __future__ import annotations

import io
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from PIL import Image, ImageDraw, ImageFont, ImageOps

from src.content.anilist import fetch_anime_art

SCENES_DB_PATH = ROOT / "data" / "popular_scenes.json"

CATEGORY_LABELS: dict[str, tuple[str, tuple[int, int, int]]] = {
    "fight": ("\U0001F525 FIGHT", (220, 40, 40)),
    "power_up": ("\u26A1 POWER", (255, 184, 0)),
    "sad": ("\u2764 EMOTIONAL", (100, 150, 255)),
    "comedy": ("\U0001F602 COMEDY", (100, 220, 100)),
    "reveal": ("\U0001F4A5 REVEAL", (180, 100, 255)),
}

ACCENT_MAP: dict[str, tuple[int, int, int]] = {
    "fight": (40, 15, 15),
    "power_up": (30, 15, 40),
    "sad": (15, 25, 40),
    "comedy": (35, 30, 15),
    "reveal": (25, 20, 45),
}

DEFAULT_ACCENT = (20, 25, 30)


def _normalize_anime_title(title: str) -> str:
    """Normalize anime title for dedup — strip subtitles, season suffixes, punctuation."""
    import re
    t = title.upper().strip()
    # Strip common subtitle patterns
    for sep in [": ", " - ", " — ", "! "]:
        if sep in t:
            t = t.split(sep)[0].strip()
    # Strip season/vol suffixes
    t = re.sub(r"\s*(SEASON|PART|VOL|VOLUME| arc)\s*\d+\s*$", "", t, flags=re.IGNORECASE).strip()
    # Strip trailing punctuation
    t = t.rstrip("!?:.,")
    # Normalize common variants
    NORMALIZE = {
        "FOOD WARS": "FOOD WARS",
        "SHOKUGEKI NO SOMA": "FOOD WARS",
        "RE:ZERO": "RE:ZERO",
        "RE ZERO": "RE:ZERO",
        "RE:ZERO STARTING LIFE IN ANOTHER WORLD": "RE:ZERO",
        "FULLMETAL ALCHEMIST BROTHERHOOD": "FMA BROTHERHOOD",
        "FULLMETAL ALCHEMIST": "FMA BROTHERHOOD",
        "FMA BROTHERHOOD": "FMA BROTHERHOOD",
        "THAT TIME I GOT REINCARNATED AS A SLIME": "TENSLIME",
        "TENSLIME": "TENSLIME",
        "MY HERO ACADEMIA": "MHA",
        "MHA": "MHA",
        "HUNTER X HUNTER": "HUNTER X HUNTER",
        "HUNTER X HUNTER (2011)": "HUNTER X HUNTER",
        "JUJUTSU KAISEN": "JJK",
        "JJK": "JJK",
        "ONE PIECE": "ONE PIECE",
        "NARUTO SHIPPUDEN": "NARUTO",
        "NARUTO": "NARUTO",
        "DEMON SLAYER": "DEMON SLAYER",
        "KIMETSU NO YAIBA": "DEMON SLAYER",
        "ATTACK ON TITAN": "AOT",
        "AOT": "AOT",
        "SHINGEKI NO KYOJIN": "AOT",
    }
    return NORMALIZE.get(t, t)


def build_pool(exclude_titles: list[str] | None = None) -> list[dict]:
    """Build dynamic entry pool from popular_scenes.json, scene_pool.py, and AniList trending."""
    import random

    db = json.loads(SCENES_DB_PATH.read_text(encoding="utf-8")) if SCENES_DB_PATH.exists() else {}

    # Fallback: use scene_pool.py SCENES when popular_scenes.json is empty
    if not db:
        try:
            from src.scene_pool import SCENES
            for slug, scene in SCENES.items():
                anime = scene.anime
                if anime not in db:
                    db[anime] = []
                db[anime].append({
                    "slug": slug,
                    "category": getattr(scene, 'category', 'misc'),
                    "hook": scene.text_overlay,
                })
        except Exception:
            pass

    # If still empty, use trending anime from AniList
    if not db:
        try:
            from src.content.anilist import fetch_trending_anime
            trending = fetch_trending_anime()
            for a in trending:
                title = a.get("title", "")
                if title and title not in db:
                    db[title] = [{"category": "fight", "hook": title}]
        except Exception:
            pass

    # Add hidden gems (high score, low popularity) for variety
    gems_path = ROOT / "data" / "hidden_gems.json"
    if gems_path.exists():
        try:
            gems = json.loads(gems_path.read_text(encoding="utf-8"))
            for g in gems:
                title = g.get("title", "")
                if title and title not in db:
                    db[title] = [{
                        "category": "fight",
                        "hook": g.get("hook", title),
                    }]
        except Exception:
            pass

    # Normalize exclude titles for dedup comparison
    exclude_normalized = {_normalize_anime_title(t) for t in (exclude_titles or [])}
    candidates = [name for name in db if _normalize_anime_title(name) not in exclude_normalized]

    # If too few candidates after dedup, relax — allow recently-used but prefer unused
    if len(candidates) < 5:
        all_names = list(db.keys())
        # Shuffle and pick, preferring ones not in exclude (but allow if needed)
        random.shuffle(all_names)
        candidates = all_names

    random.shuffle(candidates)
    picked = candidates[:5]

    entries = []
    for name in picked:
        scenes = db[name]
        types = [s.get("type", s.get("category", "fight")) for s in scenes]
        cat_counts: dict[str, int] = {}
        for t in types:
            cat_counts[t] = cat_counts.get(t, 0) + 1
        dom_cat = max(cat_counts, key=cat_counts.get)

        hooks = [s.get("hook", "").strip() for s in scenes[:3] if s.get("hook")]
        update_hooks = " \u2022 ".join(hooks[:2]) or f"{len(scenes)} scenes to enjoy"

        subtitle = f"{len(scenes)} Scenes Available"
        update = f"{len(scenes)} iconic moments \u2014 {update_hooks}"

        badge_label, badge_color = CATEGORY_LABELS.get(dom_cat, ("TRENDING", (255, 184, 0)))
        badges = [
            (badge_label, badge_color),
            (f"{len(scenes)} SCENES", (59, 134, 181)),
        ]

        entries.append({
            "title": name.upper(),
            "subtitle": subtitle,
            "update": update,
            "badges": badges,
            "search": name,
            "accent": ACCENT_MAP.get(dom_cat, DEFAULT_ACCENT),
        })

    return entries


ENTRIES = build_pool()


def pick_entries(count: int = 5, exclude_titles: list[str] | None = None) -> list[dict]:
    """Dynamic pool builder — delegates to build_pool for all-time dedup."""
    return build_pool(exclude_titles=exclude_titles)

W = 1080
HEADER_H = 130
ROW_H = 420
GAP = 20
PAD = 28
TOTAL_H = HEADER_H + (ROW_H + GAP) * 5 + PAD

BG = (8, 8, 14)
TEXT = (255, 255, 255)
MUTED = (150, 150, 170)
ACCENT_COLOR = (59, 134, 181)


def load_agency(sz: int) -> ImageFont.FreeTypeFont:
    try:
        return ImageFont.truetype("C:/Windows/Fonts/AGENCYB.TTF", sz)
    except Exception:
        try:
            return ImageFont.truetype("C:/Windows/Fonts/impact.ttf", sz)
        except Exception:
            return ImageFont.load_default()


def fetch_images() -> dict[str, bytes]:
    results = {}
    for e in ENTRIES:
        art = fetch_anime_art(e["search"])
        if art and art.image_bytes:
            results[e["search"]] = art.image_bytes
            print(f"  [v] {e['title']}: {len(art.image_bytes)} bytes")
        else:
            print(f"  [x] {e['title']}: no art")
    return results


def place_character(base: Image.Image, img_bytes: bytes, box: tuple[int, int, int, int]):
    x0, y0, x1, y1 = box
    fw, fh = x1 - x0, y1 - y0
    photo = Image.open(io.BytesIO(img_bytes)).convert("RGBA")
    photo = ImageOps.fit(photo, (fw, fh), method=Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    mask = Image.new("L", (fw, fh), 0)
    md = ImageDraw.Draw(mask)
    md.rectangle([(fw // 3, 0), (fw, fh)], fill=255)
    for i in range(100):
        alpha = int(255 * (1 - i / 100))
        md.line([(fw // 3 - i, 0), (fw // 3 - i, fh)], fill=alpha)
    photo.putalpha(mask)
    base.paste(photo, (x0, y0), photo)


def generate_card(images: dict[str, bytes]) -> Image.Image:
    img = Image.new("RGB", (W, TOTAL_H), BG)
    draw = ImageDraw.Draw(img)

    brand_font = load_agency(60)
    date_font = load_agency(24)
    title_font = load_agency(68)
    sub_font = load_agency(32)
    update_font = load_agency(38)
    badge_font = load_agency(28)

    draw.text((PAD, 38), "ANIME NEWS DAILY", fill=TEXT, font=brand_font)
    now = __import__("datetime").datetime.now()
    draw.text((PAD, 88), now.strftime("%A, %d %B %Y"), fill=MUTED, font=date_font)
    draw.rectangle([(PAD, HEADER_H - 3), (W - PAD, HEADER_H)], fill=ACCENT_COLOR)

    for i, e in enumerate(ENTRIES):
        y0 = HEADER_H + i * (ROW_H + GAP) + 4
        y1 = y0 + ROW_H - 4
        bg_col = e["accent"]

        draw.rounded_rectangle([(PAD - 5, y0), (W - PAD + 5, y1)], radius=10, fill=bg_col)

        tx = PAD + 18

        draw.text((tx, y0 + 18), e["title"], fill=TEXT, font=title_font)
        draw.text((tx, y0 + 96), e["subtitle"], fill=ACCENT_COLOR, font=sub_font)

        ut = e["update"]
        words = ut.split()
        lines = []
        line = ""
        max_update_w = int(W * 0.36)
        for w in words:
            test = line + " " + w if line else w
            bb = draw.textbbox((0, 0), test, font=update_font)
            if bb[2] - bb[0] <= max_update_w:
                line = test
            else:
                lines.append(line)
                line = w
        if line:
            lines.append(line)
        # Cap at 4 lines to prevent overflow into badges area
        MAX_UPDATE_LINES = 4
        if len(lines) > MAX_UPDATE_LINES:
            lines = lines[:MAX_UPDATE_LINES]
            # Add ellipsis to last line
            last = lines[-1]
            if not last.endswith("..."):
                lines[-1] = last[:last.rfind(" ") if " " in last else len(last)] + "..."
        for li, l in enumerate(lines):
            draw.text((tx, y0 + 150 + li * 50), l, fill=(200, 200, 215), font=update_font)

        by = y1 - 70
        for bi, (label, color) in enumerate(e["badges"]):
            bx = tx + bi * 200
            bb = draw.textbbox((0, 0), label, font=badge_font)
            bw = bb[2] - bb[0] + 32
            bh = bb[3] - bb[1] + 24
            draw.rounded_rectangle([(bx, by), (bx + bw, by + bh)], radius=9, fill=color)
            draw.text((bx + 16, by + 10), label, fill=TEXT, font=badge_font)

        ib = images.get(e["search"])
        if ib:
            cb = (int(W * 0.38), y0 + 2, W - PAD - 2, y1 - 2)
            place_character(img, ib, cb)

    return img


if __name__ == "__main__":
    dedup_file = ROOT / "data" / "used_card_titles.json"
    exclude_titles: list[str] = []
    if dedup_file.exists():
        exclude_titles = json.loads(dedup_file.read_text(encoding="utf-8"))
    entries = pick_entries(count=5, exclude_titles=exclude_titles)
    ENTRIES = entries
    picked_titles = [e["title"] for e in entries]
    print(f"Picked entries (all-time dedup — {len(exclude_titles)} used): {', '.join(picked_titles)}")
    all_used = list(set(exclude_titles + picked_titles))
    dedup_file.write_text(json.dumps(all_used), encoding="utf-8")

    print("Fetching anime art from AniList...")
    images = fetch_images()
    print(f"\nGenerating card ({W}x{TOTAL_H})...")
    card = generate_card(images)
    out_path = ROOT / "output" / "sample_updates_card_v2.png"
    card.save(str(out_path), "PNG")
    print(f"Saved: {out_path} ({os.path.getsize(out_path) // 1024} KB)")
