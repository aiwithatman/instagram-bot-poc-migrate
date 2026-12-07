import json, hashlib
from pathlib import Path

BAD = [
    "Plains zebra", "Krong Kep", "Román Goicoerrotea", "Soft octopus arm",
]
DIRS = [
    "output/shorts_the-goblin-shark-has-teeth-like-glass-and-cannot",
    "output/shorts_the-mary-celeste-a-crewless-ship-found-perfectly",
    "output/the-octopus-has-three-hearts-and-nine-brains",
]
for d in DIRS:
    p = Path(d)
    cf = p / "image_credits.json"
    credits = json.loads(cf.read_text(encoding="utf-8"))
    kept = [c for c in credits if not any(b in c for b in BAD)]
    removed = [c for c in credits if any(b in c for b in BAD)]
    cf.write_text(json.dumps(sorted(set(kept)), indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\n{p.name}\n  removed: {removed}\n  kept/now:")
    for c in sorted(set(kept)):
        print(f"    - {c[:100]}")
    hashes = {}
    for img in sorted((p / "images").glob("*.png")):
        h = hashlib.md5(img.read_bytes()).hexdigest()[:8]
        hashes.setdefault(h, []).append(img.name)
    dups = {h: n for h, n in hashes.items() if len(n) > 1}
    print(f"  DUP images: {dups if dups else 'none'}")
