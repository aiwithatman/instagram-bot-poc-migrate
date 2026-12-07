"""Replace Short images with verified, recognizable Commons photos of the subject."""
import io
import json
import sys
import time
from pathlib import Path

import requests
from PIL import Image

sys.path.insert(0, str(Path(__file__).parent))
import stock

OUT = Path(sys.argv[1])
SUBJECT = sys.argv[2] if len(sys.argv) > 2 else "mantis shrimp"

TITLES = [
    "File:Odontodactylus scyllarus1.jpg",
    "File:Camarón mantis (Odontodactylus scyllarus), Anilao, Filipinas, 2023-08-24, DD 164.jpg",
    "File:Odontodactylus scyllarus Réunion.jpg",
    "File:Camarón mantis (Odontodactylus scyllarus), Zanzíbar, Tanzania, 2024-06-01, DD 09.jpg",
    "File:Mantis shrimp from front.jpg",
    "File:Curious mantis shrimp from Gilli Banta reef.JPG",
]


def fetch(title):
    r = requests.get(
        "https://commons.wikimedia.org/w/api.php",
        params={"action": "query", "titles": title, "prop": "imageinfo",
                "iiprop": "url|size|extmetadata", "iiurlwidth": 1920, "format": "json"},
        headers=stock._headers(), timeout=20)
    r.raise_for_status()
    pages = r.json().get("query", {}).get("pages", {})
    page = next(iter(pages.values()))
    if "imageinfo" not in page:
        return None
    ii = page["imageinfo"][0]
    import re
    meta = ii.get("extmetadata", {})
    artist = re.sub(r"<[^>]+>", "", meta.get("Artist", {}).get("value", "")).strip()
    lic = meta.get("LicenseShortName", {}).get("value", "")
    return {"url": ii.get("thumburl") or ii["url"],
            "credit": f"{title.replace('File:', '')} by {artist} ({lic})" if artist else title}


def download(url, out):
    for attempt in range(3):
        try:
            r = requests.get(stock._to_thumb_host(url, 1920),
                             headers=stock._headers(), timeout=40)
            if r.status_code == 429:
                time.sleep(15 * (attempt + 1))
                continue
            r.raise_for_status()
            img = Image.open(io.BytesIO(r.content)).convert("RGB")
            if img.width < 1200:
                return None
            img.save(out, "PNG")
            return img.size
        except Exception:
            time.sleep(5)
    return None


names = ["hook", "scene_00", "scene_01", "scene_02", "outro"]
img_dir = OUT / "images"
manifest = {}
used = set()
i = 0
for name in names:
    while i < len(TITLES):
        c = fetch(TITLES[i])
        i += 1
        if not c or c["url"] in used:
            continue
        size = download(c["url"], img_dir / f"{name}.png")
        time.sleep(4)
        if size:
            used.add(c["url"])
            manifest[name] = {"source": "commons", "credit": c["credit"]}
            print(f"OK  {name:10s} <- {c['credit'][:66]} {size}")
            break
    else:
        print(f"MISS {name}")

(OUT / "image_manifest.json").write_text(
    json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
creds = sorted({v["credit"] for v in manifest.values()})
(OUT / "image_credits.json").write_text(
    json.dumps(creds, indent=2, ensure_ascii=False), encoding="utf-8")
print(f"\n{len(manifest)} images, {len(creds)} credits")