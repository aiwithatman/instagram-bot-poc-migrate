import json
import subprocess
from pathlib import Path

d = Path("output/shorts_the-aztecs-built-a-floating-city-and-lost-it-in")
s = json.loads((d / "script.json").read_text(encoding="utf-8"))
print("fallback:", s.get("fallback"))
print("title:", s["title"])
print("hook words:", len(s["hook"].split()),
      "| scene words:", [len(sc["narration"].split()) for sc in s["scenes"]],
      "| outro:", len(s["outro"].split()))
(d / "frames").mkdir(exist_ok=True)
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(d / "video.mp4"),
                "-vf", "select='eq(n\\,30)+eq(n\\,200)+eq(n\\,400)+eq(n\\,600)+eq(n\\,800)',scale=540:-1",
                "-vsync", "0", str(d / "frames" / "f_%02d.png")], check=True)
for f in sorted((d / "frames").glob("f_*.png")):
    print(f.name, f.stat().st_size)
