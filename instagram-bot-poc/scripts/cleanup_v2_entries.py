"""Remove v2 entries from post_history that are replaced by v3."""
import json
from pathlib import Path

path = Path("data/post_history.jsonl")
lines = path.read_text(encoding="utf-8").strip().split("\n")
entries = [json.loads(l) for l in lines if l.strip()]

# v2 media_ids that are now replaced
replace_ids = {
    "18095775731263754",  # KUMADORI - LIFE RETURN (v2, 08:28)
    "18095157959190786",  # FUKURO - SILENT OWL (v2, 08:53)
}

kept = []
for e in entries:
    if e["media_id"] in replace_ids:
        print(f"Removed: {e['media_id']} {e.get('title','')}")
    else:
        kept.append(e)

path.write_text("\n".join(json.dumps(e, ensure_ascii=False) for e in kept) + "\n", encoding="utf-8")
print(f"\nKept {len(kept)} entries.")
