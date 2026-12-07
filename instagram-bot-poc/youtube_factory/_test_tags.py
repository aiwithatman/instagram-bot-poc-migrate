import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upload

VIDEO_ID = "NyntpgYjoyY"  # emu war (live); we only touch tags, then revert
tard_tags = json.loads(Path("output/the-tardigrade-survives-space-volcanoes-and-nucl/metadata.json").read_text(encoding="utf-8"))["tags"]
tard_clean = upload._clean_tags(tard_tags)

creds = upload._authorize()
yt = upload.build("youtube", "v3", credentials=creds)


def set_tags(tags):
    v = yt.videos().list(part="snippet", id=VIDEO_ID).execute()["items"][0]
    sn = v["snippet"]
    body = {"id": VIDEO_ID, "snippet": {
        "title": sn["title"], "description": sn["description"],
        "tags": tags, "categoryId": sn.get("categoryId", "27"),
        "defaultLanguage": sn.get("defaultLanguage", "en"),
        "defaultAudioLanguage": sn.get("defaultAudioLanguage", "en"),
    }}
    yt.videos().update(part="snippet", body=body).execute()


def try_tags(label, tags):
    try:
        set_tags(tags)
        print(f"{label}: ACCEPTED ({len(tags)} tags)")
        return True
    except Exception as e:
        print(f"{label}: REJECTED -> {str(e)[:180]}")
        return False


try:
    ok = try_tags("full tardigrade set", tard_clean)
    if not ok:
        for i in range(0, len(tard_clean), 5):
            try_tags(f"chunk {i}-{i+5}", tard_clean[i:i+5])
finally:
    # always restore emu's original tags
    emu_meta = json.loads(Path("output/the-great-emu-war-the-australian-army-lost-to-bi/metadata.json").read_text(encoding="utf-8"))
    set_tags(upload._clean_tags(emu_meta["tags"]))
    print("emu tags restored")
