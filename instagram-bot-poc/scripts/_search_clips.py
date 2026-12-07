"""Search for specific technique clips on YouTube."""
import yt_dlp

queries = [
    "Nanami Ratio Technique 7:3 cut Mahito arm English dub JJK",
    "Nanami Overtime binding vow loosens tie 6pm English dub JJK",
    "Nanami Collapse extension technique sewer explosion JJK",
    "Kento Nanami technique breakdown all abilities JJK",
    "Nanami vs Mahito full fight English dubbed episode 11",
]

for q in queries:
    print(f"\n=== {q} ===")
    ydl = yt_dlp.YoutubeDL({'quiet': True, 'no_warnings': True})
    try:
        results = ydl.extract_info(f'ytsearch5:{q}', download=False)
        for i, e in enumerate(results['entries']):
            vid = e['id']
            dur = e.get('duration', '?')
            title = e['title']
            print(f"  {vid} ({dur}s) — {title}")
    except Exception as ex:
        print(f"  Error: {ex}")
