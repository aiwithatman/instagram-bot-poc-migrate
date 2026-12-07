import json
from pathlib import Path

meta = json.loads(Path("output/the-tardigrade-survives-space-volcanoes-and-nucl/metadata.json").read_text(encoding="utf-8"))
for t in meta.get("tags", []):
    odd = [c for c in t if not (c.isascii() and (c.isalnum() or c in " -'"))]
    if odd or not t.strip() or len(t) > 30:
        print("SUSPECT:", repr(t), "odd chars:", [hex(ord(c)) for c in odd])
print("done. raw tag count:", len(meta.get("tags", [])))
