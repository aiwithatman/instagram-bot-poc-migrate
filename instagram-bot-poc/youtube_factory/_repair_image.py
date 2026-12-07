"""Replace one bad image in an outdir with a fresh Commons photo.

usage: python _repair_image.py <outdir> <slot> <query> [<query> ...]
  e.g. python _repair_image.py output/the-tardigrade-... scene_01 tardigrade
Skips photos already credited in the outdir (credits = flat list of strings).
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import stock
import visuals

outdir = Path(sys.argv[1])
slot = sys.argv[2]
queries = sys.argv[3:]

img_dir = outdir / "images"
target = img_dir / f"{slot}.png"
credits_file = outdir / "image_credits.json"
credits = json.loads(credits_file.read_text(encoding="utf-8")) if credits_file.exists() else []
used_credits = {c for c in credits}

picked = None
for q in queries:
    for cand in stock.search_commons(q, 10):
        if cand.get("credit") in used_credits:
            continue
        verdict = visuals._commons_filename_ok(cand, q)
        if verdict is False:
            continue
        print(f"candidate: {(cand.get('credit') or '?')[:70]} (name check: {verdict})")
        if stock.download(cand["url"], target):
            try:
                import importlib
                from PIL import Image
                with Image.open(target) as im:
                    size = im.size
                    if size[0] < 900:
                        print("  too small, skip")
                        continue
            except Exception:
                continue
            picked = cand
            break
    if picked:
        break

if not picked:
    print("NO CANDIDATE FOUND")
    sys.exit(1)

if picked.get("credit"):
    credits.append(picked["credit"])
    credits_file.write_text(json.dumps(sorted(set(credits)), indent=2,
                                        ensure_ascii=False), encoding="utf-8")
print(f"OK {slot} <- {picked['credit'][:80]}")
