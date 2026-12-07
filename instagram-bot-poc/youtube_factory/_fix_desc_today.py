import json
from pathlib import Path

DIRS = [
    "output/shorts_the-goblin-shark-has-teeth-like-glass-and-cannot",
    "output/shorts_the-mary-celeste-a-crewless-ship-found-perfectly",
    "output/the-octopus-has-three-hearts-and-nine-brains",
]
for d in DIRS:
    p = Path(d)
    meta_f = p / "metadata.json"
    meta = json.loads(meta_f.read_text(encoding="utf-8"))
    credits = json.loads((p / "image_credits.json").read_text(encoding="utf-8"))
    desc = meta["description"]
    body = desc.split("\n\nImage credits:")[0].strip()
    if credits:
        meta["description"] = body + "\n\nImage credits:\n" + "\n".join(f"- {c}" for c in sorted(set(credits)))
    else:
        meta["description"] = body
    meta_f.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"{p.name}: credits now {len(credits)}")
    print("  " + meta["description"].replace("\n", "\n  ")[-400:])
