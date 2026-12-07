"""Upload the 3 Nov-2 builds that failed only because the OAuth token was dead."""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import upload as yt_upload
import topics

ROOT = Path(__file__).resolve().parent / "output"
PLAYLISTS = {"history": "Historical Facts", "animal": "Animal Facts"}

JOBS = [
    ("the-cuttlefish-can-edit-its-own-skin-and-dream-i", "animal",
     "The Cuttlefish Can Edit Its Own Skin and Dream in Colour", False),
    ("shorts_the-phaistos-disc-a-bronze-age-message-nobody-ca", "history",
     "The Phaistos Disc: A Bronze Age Message Nobody Can Read", True),
    ("shorts_the-naked-mole-rat-barely-gets-cancer-and-lives", "animal",
     "The Naked Mole Rat Barely Gets Cancer and Lives 30 Years", True),
]

for d, niche, topic, short in JOBS:
    outdir = ROOT / d
    video = outdir / "video.mp4"
    meta_p = outdir / "metadata.json"
    meta = json.loads(meta_p.read_text(encoding="utf-8"))
    if meta.get("is_short") != short:
        print(f"SKIP {d}: is_short={meta.get('is_short')} expected {short}")
        continue
    if video.stat().st_size < 1_000_000:
        print(f"SKIP {d}: video too small")
        continue
    script = json.loads((outdir / "script.json").read_text(encoding="utf-8"))
    if script.get("fallback"):
        print(f"SKIP {d}: fallback script")
        continue
    playlist = "Fact Shorts" if short else PLAYLISTS[niche]
    print(f"\n=== {d} -> {playlist} ===")
    print(f"title: {meta['video_title']}")
    vid = yt_upload.upload(video, meta_p, "public", playlist=playlist)
    topics.record_post(niche, topic, vid, playlist,
                       "short" if short else "1080",
                       key_suffix="::short" if short else "")
    print(f"RECORDED {vid}")
print("\nALL DONE")
