import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upload

VIDEO_ID = "NyntpgYjoyY"
tard_clean = upload._clean_tags(json.loads(Path("output/the-tardigrade-survives-space-volcanoes-and-nucl/metadata.json").read_text(encoding="utf-8"))["tags"])
creds = upload._authorize()
yt = upload.build("youtube", "v3", credentials=creds)


def set_tags(tags):
    v = yt.videos().list(part="snippet", id=VIDEO_ID).execute()["items"][0]
    sn = v["snippet"]
    yt.videos().update(part="snippet", body={"id": VIDEO_ID, "snippet": {
        "title": sn["title"], "description": sn["description"],
        "tags": tags, "categoryId": sn.get("categoryId", "27")}}).execute()


def try_tags(n):
    tags = tard_clean[:n]
    chars = sum(len(t) + 1 for t in tags)
    try:
        set_tags(tags)
        print(f"first {n} tags ({chars} chars): ACCEPTED")
        return True
    except Exception:
        print(f"first {n} tags ({chars} chars): REJECTED")
        return False


try:
    for n in (22, 21, 20, 18, 15):
        try_tags(n)
finally:
    emu_meta = json.loads(Path("output/the-great-emu-war-the-australian-army-lost-to-bi/metadata.json").read_text(encoding="utf-8"))
    set_tags(upload._clean_tags(emu_meta["tags"]))
    print("emu tags restored")
