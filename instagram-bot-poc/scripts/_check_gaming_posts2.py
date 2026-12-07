"""Check for specific gaming posts."""
import re, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from dotenv import load_dotenv
from src.client import InstagramPublisher
from src.config import Settings
load_dotenv(ROOT / ".env")
s = Settings.from_env()
pub = InstagramPublisher(access_token=s.meta_access_token, ig_user_id=s.ig_user_id, api_version=s.graph_api_version)
items = pub.list_media(limit=50)
kw = ["naoe", "yasuke", "ac shadows", "assassin", "cloak", "elden", "wukong", "gta ", "kojima", "alan wake", "clair", "black myth"]
for m in items:
    c = m.caption.lower()
    for k in kw:
        if k in c:
            print("  %s  [%s]  %s" % (m.timestamp[:19], m.media_type, re.sub(r'[^\x20-\x7E\s]', '', c)[:100]))
            break
