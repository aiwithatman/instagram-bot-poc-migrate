"""Batch-render scene clips with ffmpeg for Instagram Reels."""

import subprocess, os

ffmpeg = r'C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\.venv\lib\site-packages\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe'
outdir = r'C:\Users\Ashish\Desktop\instagram-bot-poc-migrate\instagram-bot-poc\output'

# 1. Kumadori Life Return raw from ep290 @ 08:15-08:58
ep290 = r'D:\ANiME\one piece\Dubbed\op 288-324\One Piece - 290.mp4'
k_in = os.path.join(outdir, 'kumadori_lr_raw.mp4')
subprocess.run([ffmpeg, '-y', '-ss', '495', '-i', ep290, '-t', '43',
    '-vf', 'scale=1080:1920:force_original_aspect_ratio=decrease,pad=1080:1920:(ow-iw)/2:(oh-ih)/2',
    '-c:v', 'libx264', '-preset', 'fast', '-crf', '23',
    '-c:a', 'aac', '-b:a', '128k', k_in], capture_output=True)
print('Kumadori LR raw: %d KB' % (os.path.getsize(k_in)//1024))

# 2. Kumadori overlay
k_out = os.path.join(outdir, 'kumadori_lr_reel_overlaid.mp4')
vf = "drawtext=text='KUMADORI - LIFE RETURN':fontsize=48:fontcolor=white:x=(w-text_w)/2:y=h-120:shadowcolor=black:shadowx=2:shadowy=2,drawtext=text='One Piece Ep.290':fontsize=28:fontcolor=white:x=(w-text_w)/2:y=h-60:shadowcolor=black:shadowx=2:shadowy=2"
subprocess.run([ffmpeg, '-y', '-i', k_in, '-vf', vf,
    '-c:v', 'libx264', '-preset', 'fast', '-crf', '23', '-c:a', 'aac', '-b:a', '128k', k_out], capture_output=True)
print('Kumadori LR overlaid: %d KB' % (os.path.getsize(k_out)//1024))

# 3. Fukuro owl overlay
f_in = os.path.join(outdir, 'fukuro_owl_reel.mp4')
f_out = os.path.join(outdir, 'fukuro_owl_reel_overlaid.mp4')
vf2 = "drawtext=text='FUKURO - THE SILENT OWL':fontsize=48:fontcolor=white:x=(w-text_w)/2:y=h-120:shadowcolor=black:shadowx=2:shadowy=2,drawtext=text='One Piece Ep.289':fontsize=28:fontcolor=white:x=(w-text_w)/2:y=h-60:shadowcolor=black:shadowx=2:shadowy=2"
subprocess.run([ffmpeg, '-y', '-i', f_in, '-vf', vf2,
    '-c:v', 'libx264', '-preset', 'fast', '-crf', '23', '-c:a', 'aac', '-b:a', '128k', f_out], capture_output=True)
print('Fukuro owl overlaid: %d KB' % (os.path.getsize(f_out)//1024))
