import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import research

# 1) hook fix: beats[0]["beat"] instead of scenes[0]["beat"]
print("=== chunked shorts script (keyerror fix + 140 cap) ===")
s = research._script_chunked(
    "the platypus is a mammal that lays eggs and has a duck bill",
    n=3, niche="animal",
    stock_hint="platypus, echidna, monotreme, duck-billed mammal",
    shorts=True,
)
total = (len(s["hook"].split())
         + sum(len(sc["narration"].split()) for sc in s["scenes"])
         + len(s["outro"].split()))
print("title:", s["title"])
print("total words:", total, "(cap 140)")
print("scenes:", len(s["scenes"]))
for i, sc in enumerate(s["scenes"]):
    print(f"  scene {i}: {len(sc['narration'].split())} words | stock={sc['stock'][:40]!r}")
print("hook words:", len(s["hook"].split()), "| outro words:", len(s["outro"].split()))
print("OK" if total <= 140 and len(s["scenes"]) >= 3 else "FAIL: too long or too few scenes")
