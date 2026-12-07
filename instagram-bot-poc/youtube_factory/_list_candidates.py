import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import stock

for q in ["Ornithorhynchus", "platypus swimming", "platypus burrow",
          "duck billed platypus", "platypus Australian wildlife"]:
    print(f"\n=== {q} ===")
    for c in stock.search_commons(q, 8):
        print(" ", (c.get("credit") or "?")[:95])
