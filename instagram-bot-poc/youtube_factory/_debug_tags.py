import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upload

meta = json.loads(Path("output/the-tardigrade-survives-space-volcanoes-and-nucl/metadata.json").read_text(encoding="utf-8"))
cleaned = upload._clean_tags(meta.get("tags", []))
for t in cleaned:
    print(repr(t), len(t))
print("total chars:", sum(len(t) + 1 for t in cleaned), "count:", len(cleaned))
