"""Show recent posts."""
import json, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = r"C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc"

# Reel log - last 10
entries = json.loads(open(f"{ROOT}/output/reel_log.json", encoding="utf-8").read())
recent = entries[-10:]
print("=== LAST 10 REELS POSTED ===")
for i, e in enumerate(recent, 1):
    dt = e.get("published_at", "?")[:16]
    title = e.get("title", "?")
    overlay = e.get("text_overlay", "?")
    audio = e.get("audio") or "ORIGINAL DIALOGUE"
    dur = e.get("duration_s", "?")
    mid = e.get("media_id", "?")
    print(f"{i}. [{dt}] {title}")
    print(f"   Overlay: {overlay}")
    print(f"   Audio: {audio}")
    print(f"   Duration: {dur}s | Media: {mid}")
    print()

# Post history - last 15
lines = open(f"{ROOT}/data/post_history.jsonl", encoding="utf-8").readlines()
posts = [json.loads(l) for l in lines if l.strip()]
recent_posts = posts[-15:]
print("=== LAST 15 POSTS (all types) ===")
for i, p in enumerate(recent_posts, 1):
    dt = p.get("published_at", "?")[:16]
    ptype = p.get("post_type", "?")
    title = p.get("title", "?")
    cap = (p.get("caption", "") or "")[:100]
    spoiler = p.get("spoiler_level", "none")
    spoiler_tag = f" [SPOILER:{spoiler}]" if spoiler != "none" else ""
    print(f"{i}. [{dt}] [{ptype.upper()}{spoiler_tag}] {title}")
    print(f"   {cap}")
    print()

print(f"Total reels logged: {len(entries)}")
print(f"Total posts logged: {len(posts)}")
