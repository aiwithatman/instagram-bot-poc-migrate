"""Check which gaming posts already exist on Instagram."""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
from src.client import InstagramPublisher
from src.config import Settings

load_dotenv(ROOT / ".env")
s = Settings.from_env()
pub = InstagramPublisher(
    access_token=s.meta_access_token,
    ig_user_id=s.ig_user_id,
    api_version=s.graph_api_version,
)

items = pub.list_media(limit=50)
gaming_keywords = [
    "elden", "assassin", "ac shadows", "cyberpunk", "baldur", "wukong",
    "rdr2", "red dead", "sekiro", "ghost", "witcher", "spider",
    "stellar", "gta", "kojima", "alan wake", "clair", "resident",
    "final fantasy", "gaming",
]
found = []
for m in items:
    c = m.caption.lower()
    for kw in gaming_keywords:
        if kw in c:
            found.append((m.timestamp[:19], m.media_type, m.caption[:100]))
            break

import re
def clean(s):
    return re.sub(r'[^\x20-\x7E\s]', '', s).strip()
print("Gaming-related posts found on IG (%d):" % len(found))
for ts, mt, cap in found:
    print("  %s  [%s]  %s" % (ts, mt, clean(cap)))
