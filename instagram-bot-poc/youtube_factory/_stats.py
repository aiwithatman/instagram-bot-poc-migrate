import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
from upload import _authorize
from googleapiclient.discovery import build

yt = build("youtube", "v3", credentials=_authorize())

yt.videos().update(part="status",
                   body={"id": "ag_s1Rphn5c", "status": {"privacyStatus": "public"}}).execute()
print("RESTORED public: ag_s1Rphn5c (old goblin shark)\n")

ids = []
req = yt.search().list(part="id", forMine=True, type="video", maxResults=50, order="date")
while req:
    resp = req.execute()
    for it in resp.get("items", []):
        vid = it["id"].get("videoId")
        if vid:
            ids.append(vid)
    req = yt.search().list_next(req, resp)

rows = []
for i in range(0, len(ids), 50):
    r = yt.videos().list(part="snippet,statistics,status", id=",".join(ids[i:i + 50])).execute()
    for v in r.get("items", []):
        st = v["statistics"]
        rows.append({
            "id": v["id"],
            "title": v["snippet"]["title"],
            "privacy": v["status"]["privacyStatus"],
            "views": int(st.get("viewCount", 0)),
            "likes": int(st.get("likeCount", 0)),
            "published": v["snippet"]["publishedAt"][:10],
        })
rows.sort(key=lambda r: -r["views"])
print(f"{'views':>7} {'likes':>5} {'privacy':<8} {'id':<12} {'date':<11} title")
for r in rows:
    print(f"{r['views']:>7} {r['likes']:>5} {r['privacy']:<8} {r['id']:<12} {r['published']:<11} {r['title'][:58]}")
print(f"\ntotal videos: {len(rows)}, total views: {sum(r['views'] for r in rows)}")
