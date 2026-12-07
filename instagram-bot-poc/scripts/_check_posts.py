"""Check last Instagram posts and gaming log."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
from src.client import InstagramPublisher
from src.config import Settings

load_dotenv(ROOT / ".env")

# Check gaming batch log
log_path = ROOT / "data" / "gaming_batch_log.json"
if log_path.exists():
    log = json.loads(log_path.read_text(encoding="utf-8"))
    print("Gaming batch log entries: %d" % len(log))
    if log:
        e = log[-1]
        print("  Last run timestamp: %s" % e.get("ran_at", "?"))
        print("  Content keys: %s" % e.get("content_keys", []))
else:
    print("No gaming batch log found (never published)")

# Check recent media
s = Settings.from_env()
pub = InstagramPublisher(
    access_token=s.meta_access_token,
    ig_user_id=s.ig_user_id,
    api_version=s.graph_api_version,
)
items = pub.list_media(limit=5)
for m in items:
    print("  %s  [%s]  %s  %s" % (m.timestamp[:19], m.media_type, m.media_id, m.caption))
