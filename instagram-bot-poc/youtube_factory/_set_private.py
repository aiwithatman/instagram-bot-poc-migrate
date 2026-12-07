import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from upload import _authorize
from googleapiclient.discovery import build

yt = build("youtube", "v3", credentials=_authorize())
for vid in sys.argv[1:]:
    yt.videos().update(part="status",
                       body={"id": vid, "status": {"privacyStatus": "private"}}).execute()
    print(f"private: {vid}")
