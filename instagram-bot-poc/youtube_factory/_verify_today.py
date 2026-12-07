import json, os, glob, datetime

def words_of(s):
    parts = [s.get("hook", "")]
    for c in s.get("scenes", []):
        parts.append(c.get("text", "") or c.get("narration", "") or "")
    if s.get("outro"):
        parts.append(s["outro"])
    return len(" ".join(parts).split())

for d in sorted(glob.glob("output/*")):
    if not os.path.isdir(d):
        continue
    if datetime.datetime.fromtimestamp(os.path.getmtime(d)) < datetime.datetime(2026, 10, 22, 6, 0):
        continue
    print("=" * 70)
    print(os.path.basename(d))
    sj = os.path.join(d, "script.json")
    if os.path.exists(sj):
        s = json.load(open(sj, encoding="utf-8"))
        print(f"  script words={words_of(s)} fallback={s.get('fallback')} keys={sorted(s.keys())}")
        for i, c in enumerate(s.get("scenes", [])):
            t = c.get("text", "") or c.get("narration", "")
            print(f"    scene_{i}: {len(t.split())}w | {t[:60]}")
    else:
        print("  script.json MISSING")
    vid = os.path.join(d, "video.mp4")
    print(f"  video.mp4 = {os.path.getsize(vid)//1024//1024} MB" if os.path.exists(vid) else "  video.mp4 MISSING")
    srt = os.path.join(d, "captions.srt")
    print(f"  captions.srt = {sum(1 for _ in open(srt, encoding='utf-8'))} lines" if os.path.exists(srt) else "  captions.srt MISSING")
    cr = os.path.join(d, "image_credits.json")
    if os.path.exists(cr):
        c = json.load(open(cr, encoding="utf-8"))
        if isinstance(c, dict):
            c = c.get("credits", [])
        print(f"  credits={len(c)}")
        for e in c:
            print(f"     - {e if isinstance(e, str) else e.get('file') or e.get('name') or e}")
    imgs = [i for i in sorted(glob.glob(os.path.join(d, "images", "*"))) if os.path.isfile(i) and not i.endswith(".json")]
    print(f"  images={len(imgs)}")
    for i in imgs:
        print(f"     - {os.path.basename(i)} ({os.path.getsize(i)//1024} KB)")
    frames = sorted(glob.glob(os.path.join(d, "frames", "*.png")))
    print(f"  frames={len(frames)}: {[os.path.basename(f) for f in frames[:24]]}")
