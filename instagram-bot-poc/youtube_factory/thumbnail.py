from PIL import Image, ImageDraw, ImageFont, ImageEnhance

import config

FONT_CANDIDATES = [
    r"C:\Windows\Fonts\impact.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
    r"C:\Windows\Fonts\seguibl.ttf",
]


def _font(size):
    for p in FONT_CANDIDATES:
        try:
            return ImageFont.truetype(p, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _cover(img_path, w, h):
    img = Image.open(img_path).convert("RGB")
    scale = max(w / img.width, h / img.height)
    nw, nh = int(img.width * scale + 0.5), int(img.height * scale + 0.5)
    img = img.resize((nw, nh), Image.LANCZOS)
    left, top = (nw - w) // 2, (nh - h) // 2
    return img.crop((left, top, left + w, top + h))


def create(hero_image, headline, out_path, accent_word=None):
    w, h = 1280, 720
    img = _cover(hero_image, w, h)
    img = ImageEnhance.Contrast(img).enhance(1.08)
    img = ImageEnhance.Color(img).enhance(1.12)

    overlay = Image.new("L", (w, h), 0)
    od = ImageDraw.Draw(overlay)
    for y in range(h):
        t = max(0.0, (y - h * 0.25) / (h * 0.75))
        od.line([(0, y), (w, y)], fill=int(190 * (t ** 1.4)))
    dark = Image.new("RGB", (w, h), (0, 0, 0))
    img = Image.composite(dark, img, overlay)

    d = ImageDraw.Draw(img)
    words = headline.upper().split()
    if accent_word:
        try:
            i = [x.strip(".,!?—-") for x in words].index(accent_word.upper())
            words[i] = words[i]
        except ValueError:
            pass

    size = 92 if len(words) <= 5 else 76
    font = _font(size)
    lines, line, max_w = [], [], int(w * 0.86)
    for word in words:
        trial = " ".join(line + [word])
        if d.textlength(trial, font=font) > max_w and line:
            lines.append(" ".join(line))
            line = [word]
        else:
            line.append(word)
    if line:
        lines.append(" ".join(line))

    y = h - 60 - len(lines) * int(size * 1.14)
    accent = accent_word.upper().strip(".,!?") if accent_word else None
    for ln in lines:
        total = d.textlength(ln, font=font)
        x = (w - total) / 2
        for word in ln.split():
            wl = d.textlength(word + " ", font=font)
            color = "#F2C94C" if accent and accent in word.upper() else "#FFFFFF"
            d.text((x, y), word, font=font, fill=color,
                   stroke_width=6, stroke_fill="#000000")
            x += wl
        y += int(size * 1.14)

    bar_h = 10
    d.rectangle([0, h - bar_h, w, h], fill="#B03A2E")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, quality=92)


if __name__ == "__main__":
    pass
