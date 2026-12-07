"""Remove stale post_history entries for old replaced clips."""
import json
from pathlib import Path

path = Path("data/post_history.jsonl")
lines = path.read_text(encoding="utf-8").strip().split("\n")
entries = [json.loads(l) for l in lines if l.strip()]

# Identify stale IDs for old replaced clips
stale_ids = {
    "17892441171488078",  # KUMADORI - LIFE RETURN (old setup clip)
    "18102230639020235",  # KUMADORI - LIFE RETURN DEMO (intermediate)
    "18139272586479078",  # FUKURO THE SILENT OWL (wrong clip - opening)
    "18070912850497544",  # FUKURO - THE SILENT OWL (CORRECT) (previous attempt)
}

kept = []
removed = []
for e in entries:
    if e["media_id"] in stale_ids:
        removed.append(f'  {e["media_id"]} {e.get("title","")}')
    else:
        kept.append(e)

print("Removed entries:")
for r in removed:
    print(r)

# Write back
path.write_text(
    "\n".join(json.dumps(e, ensure_ascii=False) for e in kept) + "\n",
    encoding="utf-8",
)
print(f"\nKept {len(kept)} entries, removed {len(removed)} stal entries.")
print("\nRemaining Kumadori/Fukuro entries:")
for e in kept:
    t = e.get("title", "")
    if "kumadori" in t.lower() or "fukuro" in t.lower():
        print(f'  {e["media_id"]:25s} {e.get("published_at","")[:19]:20s} {t}')
