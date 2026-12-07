import io
import os
import time
from concurrent.futures import ThreadPoolExecutor

import requests
from PIL import Image

import config


def _headers():
    return {"User-Agent": "AncientWorldFactory/1.0 (educational video pipeline)"}


def search_unsplash(query, n=6):
    key = os.environ.get("UNSPLASH_ACCESS_KEY")
    if not key:
        return []
    try:
        r = requests.get(
            "https://api.unsplash.com/search/photos",
            params={"query": query, "per_page": n, "orientation": "landscape"},
            headers={"Authorization": f"Client-ID {key}", **_headers()},
            timeout=20,
        )
        if r.status_code != 200:
            return []
        out = []
        for p in r.json().get("results", []):
            u = p.get("urls", {}).get("regular") or p.get("urls", {}).get("raw")
            out.append({
                "url": u, "w": p.get("width") or 0, "h": p.get("height") or 0,
                "src": "unsplash", "id": str(p.get("id", "")),
            })
        return out
    except Exception:
        return []


def search_pexels(query, n=6):
    key = os.environ.get("PEXELS_API_KEY")
    if not key:
        return []
    try:
        r = requests.get(
            "https://api.pexels.com/v1/search",
            params={"query": query, "per_page": n, "orientation": "landscape"},
            headers={"Authorization": key, **_headers()},
            timeout=20,
        )
        if r.status_code != 200:
            return []
        out = []
        for p in r.json().get("photos", []):
            src = p.get("src", {})
            out.append({
                "url": src.get("large2x") or src.get("large"),
                "w": p.get("width") or 0, "h": p.get("height") or 0,
                "src": "pexels", "id": str(p.get("id", "")),
            })
        return out
    except Exception:
        return []


def search_pixabay(query, n=6):
    key = os.environ.get("PIXABAY_API_KEY")
    if not key:
        return []
    try:
        r = requests.get(
            "https://pixabay.com/api/",
            params={
                "key": key, "q": query, "image_type": "photo",
                "orientation": "horizontal", "per_page": n,
                "safesearch": "true", "min_width": "1280",
            },
            headers=_headers(),
            timeout=20,
        )
        if r.status_code != 200:
            return []
        out = []
        for p in r.json().get("hits", []):
            out.append({
                "url": p.get("imageURL") or p.get("webformatURL"),
                "w": p.get("imageWidth") or 0, "h": p.get("imageHeight") or 0,
                "src": "pixabay", "id": str(p.get("id", "")),
            })
        return out
    except Exception:
        return []


def search_commons(query, n=8):
    try:
        q = query.split(",")[0].strip()
        if len(q.split()) > 6:
            q = " ".join(q.split()[:6])
        r = requests.get(
            "https://commons.wikimedia.org/w/api.php",
            params={
                "action": "query",
                "generator": "search",
                "gsrsearch": f"{q} filetype:bitmap",
                "gsrnamespace": 6,
                "gsrlimit": n,
                "prop": "imageinfo",
                "iiprop": "url|size|extmetadata",
                "iiurlwidth": config.VIDEO_W,
                "format": "json",
            },
            headers=_headers(),
            timeout=20,
        )
        r.raise_for_status()
        pages = r.json().get("query", {}).get("pages", {})
        out = []
        for p in sorted(pages.values(), key=lambda x: x.get("index", 99)):
            ii = (p.get("imageinfo") or [{}])[0]
            url = ii.get("thumburl") or ii.get("url")
            if not url or not url.lower().split("?")[0].endswith((".jpg", ".jpeg", ".png")):
                continue
            meta = ii.get("extmetadata", {})
            artist = meta.get("Artist", {}).get("value", "")
            import re
            artist = re.sub(r"<[^>]+>", "", artist).strip()
            lic = meta.get("LicenseShortName", {}).get("value", "")
            out.append({
                "url": url,
                "w": ii.get("thumbwidth") or ii.get("width") or 0,
                "h": ii.get("thumbheight") or ii.get("height") or 0,
                "src": "commons",
                "id": str(p.get("pageid", "")),
                "credit": f"{p.get('title', '').replace('File:', '')} by {artist} ({lic})" if artist else "",
            })
        return out
    except Exception:
        return []


def gather(query, n=6):
    results = []
    with ThreadPoolExecutor(max_workers=4) as ex:
        futs = [ex.submit(f, query, n) for f in (
            search_unsplash, search_pexels, search_pixabay, search_commons)]
        for f in futs:
            results.extend(f.result())
    prio = {"commons": 6, "unsplash": 5, "pexels": 4, "pixabay": 3}
    results.sort(key=lambda c: (prio.get(c["src"], 0), c["w"]), reverse=True)
    return results


def pick_query(scene):
    qs = []
    if isinstance(scene, dict):
        for k in ("stock", "visual"):
            v = scene.get(k)
            if v:
                qs.append(v)
    seen = set()
    out = []
    for q in qs:
        key = q.lower().strip()
        if key and key not in seen:
            seen.add(key)
            out.append(key)
    return out or ["ancient ruins"]


def _to_thumb_host(url, width=None):
    import re
    url = url.split("?")[0]
    m = re.match(r"https://upload\.wikimedia\.org/wikipedia/commons/([0-9a-f]/[0-9a-f]{2})/(.+)$", url)
    if m:
        width = width or config.VIDEO_W
        return f"https://thumb.wikimedia.org/wikipedia/commons/thumb/{m.group(1)}/{m.group(2)}/{width}px-{m.group(2)}"
    return url


def download(url, out_path, min_w=None):
    if not url:
        return False
    min_w = min_w or config.min_image_width()
    img = None
    want = config.VIDEO_W
    for width in [want, 2560, 1920, 1280]:
        if width < min_w and img is not None:
            break
        try:
            r = requests.get(_to_thumb_host(url, width), headers=_headers(), timeout=30)
            if r.status_code == 429:
                time.sleep(5)
                continue
            r.raise_for_status()
            cand = Image.open(io.BytesIO(r.content)).convert("RGB")
        except Exception:
            continue
        img = cand
        if cand.width >= min_w:
            break
    if img is None:
        return False
    if img.width < min_w or img.height > img.width * 2 or img.width < img.height * 0.8:
        return False
    out_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(out_path, "PNG")
    return True