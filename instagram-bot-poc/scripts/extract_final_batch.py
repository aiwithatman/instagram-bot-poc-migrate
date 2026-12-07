"""Extract all final clips with proper Instagram-friendly encoding."""
import subprocess, os

ffmpeg = r'C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\.venv\lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe'
outdir = r'C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\output'
ep289 = r'D:\ANiME\one piece\Dubbed\op 288-324\One Piece - 289.mp4'
ep290 = r'D:\ANiME\one piece\Dubbed\op 288-324\One Piece - 290.mp4'

encode = [
    '-c:v', 'libx264', '-profile:v', 'baseline', '-level', '3.1',
    '-preset', 'fast', '-crf', '25', '-b:v', '2M', '-maxrate', '2M', '-bufsize', '4M',
    '-c:a', 'aac', '-b:a', '96k', '-ar', '44100',
    '-movflags', '+faststart', '-map_metadata', '-1',
]

vf = 'scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2'

jobs = [
    # 1. Kumadori final v3: ep290 @ 08:31 (511s), 30s
    (ep290, 511, 30, 'kumadori_lr_v3.mp4'),
    # 2. Fukuro final v3: ep289 @ 09:00 (540s), 28s
    (ep289, 540, 28, 'fukuro_owl_v3.mp4'),
    # 3. Zoro+Sogeking funny: ep289 @ 05:20 (320s), 32s
    (ep289, 320, 32, 'zoro_sogeking_sword.mp4'),
]

for src, ss, t, name in jobs:
    out = os.path.join(outdir, name)
    subprocess.run([ffmpeg, '-y', '-ss', str(ss), '-i', src, '-t', str(t),
        '-vf', vf] + encode + [out], capture_output=True)
    sz = os.path.getsize(out)
    print(f'{name}: {sz//1024} KB (ss={ss}s, dur={t}s)')
