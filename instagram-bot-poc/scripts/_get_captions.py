"""Download auto-generated captions using yt-dlp."""
import yt_dlp, json

out_path = r"C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\output\captions.json"

ydl = yt_dlp.YoutubeDL({
    'quiet': True,
    'skip_download': True,
    'writesubtitles': False,
    'writeautomaticsub': True,
    'subtitleslangs': ['en'],
    'subtitlesformat': 'json3',
    'outtmpl': out_path.replace('.json', '.%(ext)s'),
})

ydl.download(['https://www.youtube.com/watch?v=qoNGxVvEWn0'])

# Try to read the downloaded file
import os, glob
for f in glob.glob(out_path.replace('.json', '.*')):
    print(f"Found: {f} ({os.path.getsize(f)} bytes)")
