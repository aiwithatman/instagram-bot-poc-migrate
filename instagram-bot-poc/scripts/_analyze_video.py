"""Analyze the narrator sample video for speaking style."""
import yt_dlp

ydl = yt_dlp.YoutubeDL({'quiet': True, 'writesubtitles': True, 'writeautomaticsub': True, 'subtitleslangs': ['en'], 'skip_download': True})
info = ydl.extract_info('https://www.youtube.com/watch?v=qoNGxVvEWn0', download=False)

print(f"Title: {info.get('title', 'N/A')}")
print(f"Channel: {info.get('channel', 'N/A')}")
print(f"Duration: {info.get('duration', 'N/A')}s")
print(f"Description (first 500): {info.get('description', 'N/A')[:500]}")

# Check available subtitles
if 'subtitles' in info:
    print(f"Subtitles: {list(info['subtitles'].keys())}")

if 'automatic_captions' in info:
    for lang in ['en', 'en-US', 'en-GB']:
        if lang in info['automatic_captions']:
            print(f"Auto captions: {lang} ({len(info['automatic_captions'][lang])} formats)")
            # Get URL
            for fmt in info['automatic_captions'][lang]:
                if fmt['ext'] == 'json3':
                    print(f"  json3 URL: {fmt.get('url', 'N/A')[:120]}")
                    break
