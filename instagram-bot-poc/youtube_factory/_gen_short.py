import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import research

topic = sys.argv[1]
niche = sys.argv[2] if len(sys.argv) > 2 else "animal"
shorts = (sys.argv[3] if len(sys.argv) > 3 else "shorts") == "shorts"

t0 = time.time()
s = research.generate_script(topic, None, niche=niche, shorts=shorts)
print(f"--- {time.time()-t0:.0f}s | fallback={s.get('fallback')}")
print("title:", s["title"])
print("hook :", s["hook"])
tot = len(s["hook"].split())
for i, sc in enumerate(s["scenes"]):
    n = len(sc["narration"].split())
    tot += n
    print(f"  scene{i}: {n}w | stock={sc['stock'][:44]}")
    print(f"    {sc['narration']}")
print("outro :", s["outro"])
print("TOTAL :", tot, "words")

out = Path("youtube_factory/output") / (
    ("shorts_" if shorts else "") + research.config.slugify(topic)
)
out.mkdir(parents=True, exist_ok=True)
import json
(out / "script.json").write_text(
    json.dumps(s, indent=2, ensure_ascii=False), encoding="utf-8"
)
print("saved ->", out / "script.json")