"""Extract final corrected clips with proper encoding for Instagram."""
import subprocess, os, sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()

import imageio_ffmpeg
ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
outdir = str(ROOT / 'output')

# Kumadori: ep290 @ 08:28 (508s) - starts at "Wh-What the heck?!/Digest!"
ep290 = r'D:\ANiME\one piece\Dubbed\op 288-324\One Piece - 290.mp4'
k_raw = os.path.join(outdir, 'kumadori_lr_final.mp4')
subprocess.run([ffmpeg, '-y', '-ss', '508', '-i', ep290, '-t', '35',
    '-vf', 'scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2',
    '-c:v', 'libx264', '-profile:v', 'baseline', '-level', '3.1',
    '-preset', 'fast', '-crf', '25', '-b:v', '2M', '-maxrate', '2M', '-bufsize', '4M',
    '-c:a', 'aac', '-b:a', '96k', '-ar', '44100',
    '-movflags', '+faststart', '-map_metadata', '-1', k_raw], capture_output=True)
print('Kumadori final: %d KB' % (os.path.getsize(k_raw)//1024))

# Fukuro: ep289 @ 08:53 (533s) - starts at "It's no use searching for me. I'm an expert at Shave"
ep289 = r'D:\ANiME\one piece\Dubbed\op 288-324\One Piece - 289.mp4'
f_raw = os.path.join(outdir, 'fukuro_owl_final.mp4')
subprocess.run([ffmpeg, '-y', '-ss', '533', '-i', ep289, '-t', '30',
    '-vf', 'scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2',
    '-c:v', 'libx264', '-profile:v', 'baseline', '-level', '3.1',
    '-preset', 'fast', '-crf', '25', '-b:v', '2M', '-maxrate', '2M', '-bufsize', '4M',
    '-c:a', 'aac', '-b:a', '96k', '-ar', '44100',
    '-movflags', '+faststart', '-map_metadata', '-1', f_raw], capture_output=True)
print('Fukuro final: %d KB' % (os.path.getsize(f_raw)//1024))
