import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import stock

GROUPS = {
    "GOBLIN": ["goblin shark", "Mitsukurina owstoni", "goblin shark teeth", "Mitsukurina"],
    "MARY": ["Mary Celeste", "brig Mary Celeste", "Dei Gratia", "19th century sailing ship engraving", "brigantine ship sea"],
    "OCTOPUS": ["Octopus vulgaris", "common octopus underwater", "octopus arms close up", "octopus"],
}
for g, qs in GROUPS.items():
    for q in qs:
        print(f"\n=== {g} | {q} ===")
        for c in stock.search_commons(q, 10):
            print("  ", (c.get("credit") or "?")[:110])
