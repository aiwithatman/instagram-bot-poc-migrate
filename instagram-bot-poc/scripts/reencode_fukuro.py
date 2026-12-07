"""Re-encode Fukuro reel clip with Instagram-compatible settings."""

import subprocess, os

ffmpeg = r'C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\.venv\lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe'
outdir = r'C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\output'

ep289 = r'D:\ANiME\one piece\Dubbed\op 288-324\One Piece - 289.mp4'
f_raw = os.path.join(outdir, 'fukuro_owl_v2.mp4')
subprocess.run([ffmpeg, '-y', '-ss', '527', '-i', ep289, '-t', '30',
    '-vf', 'scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2',
    '-c:v', 'libx264', '-profile:v', 'baseline', '-level', '3.1',
    '-preset', 'fast', '-crf', '25', '-b:v', '2M', '-maxrate', '2M', '-bufsize', '4M',
    '-c:a', 'aac', '-b:a', '96k', '-ar', '44100',
    '-movflags', '+faststart',
    '-map_metadata', '-1', f_raw], capture_output=True)
print('Re-encoded: %d KB' % (os.path.getsize(f_raw)//1024))
