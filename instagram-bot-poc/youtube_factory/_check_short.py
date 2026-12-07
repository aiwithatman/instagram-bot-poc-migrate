import json
import subprocess
import sys
from pathlib import Path

d = Path(sys.argv[1])
v = d / "video.mp4"
print("=== VIDEO ===")
out = subprocess.run(
    ["ffprobe", "-v", "error", "-select_streams", "v:0",
     "-show_entries", "stream=width,height,duration", "-of", "default=nw=1", str(v)],
    capture_output=True, text=True)
print(out.stdout.strip())
size = subprocess.run(
    ["ffprobe", "-v", "error", "-show_entries", "format=duration,size",
     "-of", "default=nw=1", str(v)], capture_output=True, text=True)
print("duration/size:", size.stdout.strip().replace("\n", " "))
print("mb:", round(int(size.stdout.split("size=")[1].split("\n")[0]) / 1e6, 1))

s = json.loads((d / "script.json").read_text(encoding="utf-8"))
print("\n=== SCRIPT ===")
print("title   :", s["title"])
print("fallback:", s.get("fallback"))
print("hook    :", len(s["hook"].split()), "w ->", s["hook"])
tot = len(s["hook"].split())
for i, sc in enumerate(s["scenes"]):
    n = len(sc["narration"].split())
    tot += n
    print(f"  scene{i}: {n}w | stock={sc['stock'][:44]}")
    print(f"           {sc['narration'][:100]}")
print("outro   :", len(s["outro"].split()), "w ->", s["outro"])
print("TOTAL WORDS:", tot, "(target <=130)")

m = json.loads((d / "metadata.json").read_text(encoding="utf-8"))
print("\n=== SEO ===")
print("title  :", m["video_title"], f"({len(m['video_title'])} chars)")
print("is_short:", m.get("is_short"))
print("tags   :", len(m["tags"]), m["tags"][:6])
print("desc   :", m["description"][:300].replace("\n", " "))

print("\n=== IMAGES ===")
for p in sorted((d / "images").glob("*.png")):
    from PIL import Image
    with Image.open(p) as im:
        print(f"  {p.name:14s} {im.size}")