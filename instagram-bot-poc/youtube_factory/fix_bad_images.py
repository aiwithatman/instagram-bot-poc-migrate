"""Repair images that fail quality/vision checks for an existing output folder.

Usage:
  python youtube_factory/fix_bad_images.py output/<slug>
  python youtube_factory/fix_bad_images.py output/<slug> --force
"""
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import config, visuals, stock
from PIL import Image, ImageStat, ImageFilter

def bad(path):
    try:
        im = Image.open(path).convert("L")
        st = ImageStat.Stat(im); edge = ImageStat.Stat(im.filter(ImageFilter.FIND_EDGES)).mean[0]
        return edge < getattr(config, "IMAGE_MIN_EDGE", 2.5) and st.stddev[0] < getattr(config, "IMAGE_MIN_STD", 10.0)
    except Exception:
        return True

def main():
    ap = argparse.ArgumentParser(); ap.add_argument("outdir"); ap.add_argument("--force", action="store_true")
    args = ap.parse_args()
    outdir = Path(args.outdir)
    script = json.loads((outdir/"script.json").read_text(encoding="utf-8"))
    manifest_p = outdir/"image_manifest.json"
    manifest = json.loads(manifest_p.read_text(encoding="utf-8")) if manifest_p.exists() else {}
    used_ids = set()
    for v in manifest.values():
        if isinstance(v, dict) and v.get("source_id"): used_ids.add(v["source_id"])
    jobs = [("hook", {"visual": script.get("hook",""), "stock": (script.get("scenes") or [{}])[0].get("stock","")})]
    for i, sc in enumerate(script.get("scenes") or []): jobs.append((f"scene_{i:02d}", sc))
    jobs.append(("outro", {"visual": script.get("outro",""), "stock": (script.get("scenes") or [{}])[-1].get("stock","")}))
    img_dir = outdir/"images"; img_dir.mkdir(exist_ok=True)
    changed = 0
    for name, scene in jobs:
        path = img_dir/f"{name}.png"
        if not path.exists() or args.force or bad(path):
            print(f"[fix] repairing {name}")
            info = visuals.fetch_stock_for(scene, path, used_ids, set())
            if not info:
                ai_prompt = ", ".join(p for p in (scene.get("stock",""), scene.get("visual","")) if p)
                if visuals.fetch_ai_image(ai_prompt, path):
                    info = {"source":"ai-fallback","query":scene.get("stock","")}
                else:
                    visuals._gradient_fallback(path, config.VIDEO_W, config.VIDEO_H)
                    info = {"source":"gradient","query":scene.get("stock","")}
            manifest[name] = {k:v for k,v in info.items() if k not in ("ok","name")}
            changed += 1
            print(f"  -> {info.get('source')}")
        else:
            print(f"[fix] ok {name}")
    manifest_p.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"done changed={changed}")

if __name__ == "__main__": main()
