import json
from pathlib import Path

p = Path("output/shorts_the-platypus-is-a-mammal-that-lays-eggs-and-has")
credits = json.loads((p / "image_credits.json").read_text(encoding="utf-8"))
keep = [c for c in credits if "airfield" not in c.lower() and "Diego" not in c
        and not c.startswith("1972")]
# identify the bad one precisely: the build's single credit was the aerial island photo
bad_markers = ("aerial", "island", "airfield", "runway")
keep = [c for c in credits if not any(m in c.lower() for m in bad_markers)]
(p / "image_credits.json").write_text(json.dumps(sorted(set(keep)), indent=2,
                                                  ensure_ascii=False), encoding="utf-8")
print("credits kept:", len(keep))
for c in keep:
    print(" -", c[:80])
