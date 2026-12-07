"""Use local Qwen (Ollama) to suggest subtle improvements based on YouTube view data.

Reads posted_topics.json, optionally fetches view/like/comment stats via YouTube
Data API (same OAuth as upload.py), then asks a local model for small, safe
tweaks. It never auto-uploads changes; it writes suggestions to output/_improve_suggestions.json.
"""
import argparse
import json
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
LEDGER = ROOT / "posted_topics.json"
OUT = ROOT / "output" / "_improve_suggestions.json"


def _load_ledger():
    if not LEDGER.exists():
        return {}
    try:
        return json.loads(LEDGER.read_text(encoding="utf-8")).get("posted", {})
    except Exception:
        return {}


def _fetch_stats(video_ids):
    if not video_ids:
        return {}
    try:
        import upload as yt_upload
        from googleapiclient.discovery import build
        creds = yt_upload._authorize()
        yt = build("youtube", "v3", credentials=creds)
        stats = {}
        for i in range(0, len(video_ids), 50):
            chunk = video_ids[i:i + 50]
            resp = yt.videos().list(part="statistics,snippet", id=",".join(chunk)).execute()
            for item in resp.get("items", []):
                s = item.get("statistics", {})
                stats[item["id"]] = {
                    "title": (item.get("snippet") or {}).get("title", ""),
                    "views": int(s.get("viewCount", 0) or 0),
                    "likes": int(s.get("likeCount", 0) or 0),
                    "comments": int(s.get("commentCount", 0) or 0),
                }
        return stats
    except Exception as e:
        print(f"[improve] could not fetch YouTube stats ({type(e).__name__}: {e}); using ledger only")
        return {}


def _local_suggest(prompt, timeout=240):
    import requests, os
    host = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
    model = os.environ.get("LOCAL_TEXT_MODEL", "qwen3.5:4b")
    payload = {"model": model, "prompt": prompt, "stream": False, "think": False,
               "options": {"num_predict": 500, "temperature": 0.4}}
    r = requests.post(f"{host}/api/generate", json=payload, timeout=timeout)
    r.raise_for_status()
    return (r.json().get("response") or "").strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-fetch", action="store_true", help="do not call YouTube API")
    ap.add_argument("--limit", type=int, default=20)
    args = ap.parse_args()

    posted = _load_ledger()
    rows = []
    for k, v in posted.items():
        if v.get("video_id"):
            rows.append({"key": k, **v})
    rows = rows[-args.limit:]
    ids = [r["video_id"] for r in rows]
    stats = {} if args.no_fetch else _fetch_stats(ids)
    for r in rows:
        r["stats"] = stats.get(r["video_id"], {})

    ranked = sorted(rows, key=lambda r: r.get("stats", {}).get("views", -1))
    prompt = (
        "You are a careful YouTube growth editor for a faceless documentary channel. "
        "Based on the posted videos and any view stats below, suggest SUBTLE improvements only. "
        "Do not invent fake data. Focus on: stronger hooks, clearer titles, better first 8 seconds, "
        "more specific image/search subjects, and topic patterns that seem weaker. "
        "Return concise JSON with keys: patterns, title_tweaks, hook_tweaks, image_query_tweaks, next_topics.\n\n"
        + json.dumps(ranked, ensure_ascii=False, indent=2)
    )
    suggestion = _local_suggest(prompt)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
                               "model": "local-qwen", "input_count": len(rows),
                               "suggestion_text": suggestion}, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"wrote {OUT}")
    print(suggestion[:1200])


if __name__ == "__main__":
    main()
