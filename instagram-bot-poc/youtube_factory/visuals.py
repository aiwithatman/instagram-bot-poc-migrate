import base64
import io
import json
import threading
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from urllib.parse import quote

import requests
from PIL import Image, ImageDraw, ImageFilter, ImageStat

import config
import stock


def _gradient_fallback(path, w, h):
    img = Image.new("RGB", (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(h - 1, 1)
        r = int(18 + 30 * t)
        g = int(12 + 22 * t)
        b = int(10 + 16 * t)
        for x in range(w):
            px[x, y] = (r, g, b)
    d = ImageDraw.Draw(img)
    d.ellipse(
        [w * 0.2, h * 0.15, w * 0.8, h * 0.85], outline=(90, 70, 40), width=3
    )
    img.save(path, "PNG")


def fetch_ai_image(prompt, out_path, w=None, h=None, seed=None):
    w = w or config.VIDEO_W
    h = h or config.VIDEO_H
    full_prompt = f"{prompt}, {config.STYLE_SUFFIX}"
    base = (
        "https://image.pollinations.ai/prompt/"
        f"{quote(full_prompt)}?width={w}&height={h}&nologo=true"
    )
    plans = [
        (f"{base}&model={config.IMAGE_MODEL}&seed={seed or 42}", 2),
        (f"{base}&model=turbo&seed={(seed or 42) + 7}", 2),
    ]
    for url, tries in plans:
        for attempt in range(tries):
            try:
                r = requests.get(url, timeout=(15, 240))
                r.raise_for_status()
                img = Image.open(io.BytesIO(r.content)).convert("RGB")
                if img.width >= w * 0.5:
                    img.save(out_path, "PNG")
                    return True
            except Exception:
                pass
            time.sleep(3)
    return False


_vision_lock = threading.Lock()
_vision_last_call = [0.0]
_vision_quiet_until = [0.0]

_VISION_STATE = config.ROOT / "output" / "_vision_state.json"


def _vision_state():
    try:
        d = json.loads(_VISION_STATE.read_text(encoding="utf-8"))
        if d.get("date") == time.strftime("%Y-%m-%d"):
            return d
    except Exception:
        pass
    return {"date": time.strftime("%Y-%m-%d"), "used": 0}


def _vision_state_add():
    try:
        d = _vision_state()
        d["used"] = d.get("used", 0) + 1
        _VISION_STATE.parent.mkdir(parents=True, exist_ok=True)
        _VISION_STATE.write_text(json.dumps(d), encoding="utf-8")
    except Exception:
        pass

def _vision_unavailable(reason):
    print(f"  [visuals] vision {reason} -> cannot verify generic stock, skipping it")
    return None


def _img_hash(path):
    try:
        with Image.open(path) as im:
            im = im.convert("L").resize((16, 16))
            return hash(tuple(im.getdata()))
    except Exception:
        return None


def _image_quality_ok(path):
    """Reject obvious placeholders/abstract ovals/blank gradients."""
    try:
        with Image.open(path) as im:
            im = im.convert("L")
            st = ImageStat.Stat(im)
            mean, std = st.mean[0], st.stddev[0]
            edge = ImageStat.Stat(im.filter(ImageFilter.FIND_EDGES)).mean[0]
        min_edge = getattr(config, "IMAGE_MIN_EDGE", 2.5)
        min_std = getattr(config, "IMAGE_MIN_STD", 10.0)
        if edge < min_edge and std < min_std:
            return False, f"low-detail (edge={edge:.1f} std={std:.1f} mean={mean:.1f})"
        # very dark/near-uniform images are usually bad fallbacks
        if std < 3.0 and edge < 1.0:
            return False, f"near-uniform (edge={edge:.1f} std={std:.1f})"
        return True, f"ok edge={edge:.1f} std={std:.1f}"
    except Exception as e:
        return True, f"quality-check-skipped:{type(e).__name__}"


def _gemini_payload(img_path, query):
    with Image.open(img_path) as im:
        im = im.convert("RGB")
        im.thumbnail((512, 512))
        buf = io.BytesIO()
        im.save(buf, "JPEG", quality=70)
    b64 = base64.b64encode(buf.getvalue()).decode()
    return {
        "contents": [{"parts": [
            {"text": (
                "A video scene needs an image for this subject: "
                f"\"{query}\". Look at the attached image. "
                "Does it clearly show that subject? Answer exactly YES or NO."
            )},
            {"inline_data": {"mime_type": "image/jpeg", "data": b64}},
        ]}],
        "generationConfig": {
            "temperature": 0,
            "maxOutputTokens": 1024,
            "thinkingConfig": {"thinkingBudget": 0},
        },
    }


def _local_vision_answer(img_path, question):
    try:
        import models
        if not getattr(config, "VISION_USE_LOCAL", False):
            return None, "local-disabled"
        model = getattr(config, "LOCAL_VISION_MODEL", None)
        ans = (models.ollama_vision(img_path, question, timeout=300, model=model) or "").strip().upper()
        if ans.startswith("YES"): return True, ans[:40]
        if ans.startswith("NO"): return False, ans[:40]
        return None, f"unclear:{ans[:40]!r}"
    except Exception as e:
        return None, f"{type(e).__name__}:{e}"


def _vision_ok(img_path, query):
    if not config.VISION_CHECK:
        return True

    qok, qreason = _image_quality_ok(img_path)
    if not qok:
        print(f"  [visuals] quality rejected for \"{query}\" ({qreason})")
        return False

    question = (
        f"Look at this image. A video scene needs an image of: \"{query}\". "
        "Does it clearly show that subject (not an abstract shape, not a placeholder, not unrelated)? "
        "Answer with only YES or NO."
    )

    local, detail = _local_vision_answer(img_path, question)
    if local is True:
        print(f"  [visuals] local vision verified \"{query}\"")
        return True
    if local is False:
        print(f"  [visuals] local vision rejected \"{query}\"")
        return False
    if detail not in ("local-disabled",):
        print(f"  [visuals] local vision unavailable ({detail}), trying gemini")

    # Gemini fallback
    if not config.GEMINI_API_KEY:
        return _vision_unavailable("gemini not configured")

    payload = _gemini_payload(img_path, query)
    with _vision_lock:
        if _vision_quiet_until[0] > time.time():
            return _vision_unavailable("quota is hot (script calls first)")
        state = _vision_state()
        if state.get("used", 0) >= config.VISION_BUDGET:
            return _vision_unavailable("daily budget exhausted")
        wait = 1.2 - (time.time() - _vision_last_call[0])
        if wait > 0:
            time.sleep(wait)
        r = None
        for attempt in range(2):
            try:
                r = requests.post(
                    f"https://generativelanguage.googleapis.com/v1beta/models/"
                    f"{config.GEMINI_VISION_MODEL}:generateContent?key={config.GEMINI_API_KEY}",
                    json=payload, timeout=45,
                )
                _vision_last_call[0] = time.time()
                if r.status_code != 429:
                    break
                print(f"  [visuals] gemini rate-limited, retry {attempt + 1}/2 in 8s")
                time.sleep(8)
            except Exception:
                time.sleep(5)
        if r is not None and r.status_code == 429:
            _vision_quiet_until[0] = time.time() + 300
            return _vision_unavailable("rate-limited, paused 5 min")
        if r is None or r.status_code != 200:
            status = r.status_code if r is not None else "exc"
            return _vision_unavailable(f"failed (HTTP {status})")
        _vision_state_add()
    try:
        parts = r.json()["candidates"][0]["content"].get("parts") or []
        answer = " ".join(p.get("text", "") for p in parts).strip().upper()
        if answer.startswith("YES"): return True
        if answer.startswith("NO"): return False
        return _vision_unavailable(f"unclear answer {answer[:20]!r}")
    except Exception as e:
        return _vision_unavailable(f"parse failed ({e})")


_STYLE_WORDS = {
    "the", "and", "with", "from", "into", "over", "under", "underwater",
    "dark", "light", "close", "closeup", "shot", "wide", "view", "scene",
    "photo", "image", "macro", "real", "best", "live", "wild", "animal",
    "natural", "nature", "habitat", "portrait", "background", "surface",
    "high", "angle", "low", "medium", "looking", "showing", "bright", "sun",
    "morning", "evening", "vibrant", "colors", "mist", "rising", "soft",
    "narrow", "small", "between", "another", "panorama", "aerial",
}


def _commons_filename_ok(cand, query):
    import re as _re
    name = cand.get("credit", "")
    url = cand.get("url", "").split("?")[0]
    hay = (name + " " + url).lower()
    subject = _re.sub(r"[^a-z0-9\s]", " ", (query.split(",")[0] or "").lower())
    words = [w for w in subject.split() if len(w) >= 4 and w not in _STYLE_WORDS]
    if not words:
        return None
    hits = sum(1 for w in words if w in hay)
    if len(words) == 1:
        return True if hits else None
    need = max(2, -(-len(words) * 3 // 5))
    return hits >= need


def fetch_stock_for(scene, out_path, used_ids, used_hashes=None):
    for i, query in enumerate(stock.pick_query(scene)):
        candidates = [c for c in stock.gather(query) if c["id"] not in used_ids]
        if not candidates:
            continue
        for cand in candidates:
            if stock.download(cand["url"], out_path):
                used_ids.add(cand["id"])
                h = _img_hash(out_path)
                if used_hashes is not None and h is not None and h in used_hashes:
                    print(f"  [visuals] stock photo already used in another scene, trying next")
                    continue
                if cand["src"] == "commons":
                    verdict = _commons_filename_ok(cand, query)
                    if verdict is False:
                        print(f"  [visuals] filename mismatch for \"{query}\", trying next")
                        continue
                    if verdict is True:
                        qok, qreason = _image_quality_ok(out_path)
                        if not qok:
                            print(f"  [visuals] filename-matched commons failed quality for \"{query}\" ({qreason}), trying next")
                            continue
                        print(f"  [visuals] filename+quality verified \"{query}\" (no vision call)")
                    else:
                        v = _vision_ok(out_path, query)
                        if not v:
                            kind = "vision rejected" if v is False else "unverified"
                            print(f"  [visuals] {kind} commons for \"{query}\", trying next")
                            continue
                        print(f"  [visuals] commons vision-verified \"{query}\"")
                    info = {"source": cand["src"], "query": query}
                    if cand.get("credit"):
                        info["credit"] = cand["credit"]
                    info["source_id"] = f"{cand['src']}:{cand['id']}"
                    if used_hashes is not None and h is not None:
                        used_hashes.add(h)
                    return info
                verdict = _vision_ok(out_path, query)
                if verdict:
                    info = {"source": cand["src"], "query": query}
                    if cand.get("credit"):
                        info["credit"] = cand["credit"]
                    info["source_id"] = f"{cand['src']}:{cand['id']}"
                    if used_hashes is not None and h is not None:
                        used_hashes.add(h)
                    return info
                kind = "vision rejected" if verdict is False else "unverified"
                print(f"  [visuals] {kind} {cand['src']} for \"{query}\", trying next")
    return None


def fetch_one(name, scene, out_path, seed, used_ids, used_hashes=None):
    if out_path.exists() and not config.FRESH:
        try:
            with Image.open(out_path) as im:
                im.verify()
            return {"name": name, "ok": True, "source": "cached"}
        except Exception:
            pass
    info = fetch_stock_for(scene, out_path, used_ids, used_hashes)
    if info:
        return {"name": name, "ok": True, **info}
    ai_prompt = ", ".join(p for p in (scene.get("stock", ""), scene.get("visual", "")) if p)
    if fetch_ai_image(ai_prompt, out_path, seed=seed):
        return {"name": name, "ok": True, "source": "ai-fallback"}
    _gradient_fallback(out_path, config.VIDEO_W, config.VIDEO_H)
    return {"name": name, "ok": False, "source": "gradient"}


def generate_all(script, outdir):
    img_dir = outdir / "images"
    img_dir.mkdir(parents=True, exist_ok=True)

    jobs = []
    jobs.append(("hook", {"visual": script["hook"], "stock": script["scenes"][0].get("stock", "")}))
    for i, sc in enumerate(script["scenes"]):
        jobs.append((f"scene_{i:02d}", sc))
    jobs.append(("outro", {"visual": script["outro"], "stock": script["scenes"][-1].get("stock", "")}))

    used_ids = set()
    used_hashes = set()
    ids_lock = threading.Lock()
    results = {}

    def work(idx_job):
        idx, (name, scene) = idx_job
        out = img_dir / f"{name}.png"
        out.parent.mkdir(parents=True, exist_ok=True)
        info = None
        for attempt in range(6):
            info = fetch_one(name, scene, out, 1000 + idx * 137, used_ids, used_hashes)
            h = _img_hash(out)
            with ids_lock:
                fresh = h is None or h not in used_hashes
                if fresh and info.get("ok") and info.get("source") != "gradient" and h is not None:
                    used_hashes.add(h)
            if fresh and info.get("ok"):
                return {"name": name, **info}
            if not info.get("ok"):
                return {"name": name, **info}
            if attempt >= 5:
                print(f"  [visuals] {name}: no fresh photo found, keeping the duplicate")
                return {"name": name, **info}
            print(f"  [visuals] {name}: duplicate image, retrying with a different photo")
            try:
                out.unlink()
            except OSError:
                pass
            with ids_lock:
                if info.get("source_id"):
                    used_ids.add(info["source_id"])
        return {"name": name, "ok": info.get("ok", False), "source": info.get("source", "unknown")}

    with ThreadPoolExecutor(max_workers=config.IMAGE_WORKERS) as ex:
        futs = {ex.submit(work, j): j[0] for j in enumerate(jobs)}
        done = 0
        for fut in as_completed(futs):
            info = fut.result()
            results[info["name"]] = info
            done += 1
            print(f"  [visuals] {done}/{len(jobs)} {info['name']} <- {info['source']}")
    credits = sorted({v["credit"] for v in results.values() if v.get("credit")})
    if credits:
        (outdir / "image_credits.json").write_text(
            json.dumps(credits, indent=2, ensure_ascii=False), encoding="utf-8"
        )
    return img_dir, results
