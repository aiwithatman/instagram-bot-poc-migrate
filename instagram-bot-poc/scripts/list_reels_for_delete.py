"""List old One Piece reels needing deletion from reel_log.json."""
import json
from pathlib import Path

log = json.loads(Path("output/reel_log.json").read_text(encoding="utf-8"))
target_keywords = ["FUKURO", "ZORO", "KUMADORI", "The Silent", "Giraffe vs Wolf",
                   "Silent Assassin", "SWORD", "THEATRE", "GLOW UP", "LIFE RETURN",
                   "DO IT AGAIN", "lure", "SILENT OWL"]

for entry in log:
    title = entry.get("title", "")
    mid = entry.get("media_id", "")
    for kw in target_keywords:
        if kw.lower() in title.lower():
            print(f"{mid}  {title}")
            break
