import hashlib
import subprocess
from pathlib import Path

from PIL import Image, ImageFilter

import config

HOOK_FONT_CANDIDATES = [
    r"C:\Windows\Fonts\impact.ttf",
    r"C:\Windows\Fonts\arialbd.ttf",
]


def run(cmd):
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed:\n{r.stderr[-2000:]}")


def probe_duration(path):
    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True, capture_output=True, text=True,
    )
    return float(r.stdout.strip())


RENDER_VERSION = 2  # bump to force re-render of cached clips after code changes


def _cover_resize(img_path, w, h):
    img = Image.open(img_path).convert("RGB")
    scale = max(w / img.width, h / img.height)
    nw, nh = int(img.width * scale + 0.5), int(img.height * scale + 0.5)
    img = img.resize((nw, nh), Image.LANCZOS)
    left, top = (nw - w) // 2, (nh - h) // 2
    img = img.crop((left, top, left + w, top + h))
    return img.filter(ImageFilter.GaussianBlur(0.4))


def _hook_compose(img_path, w, h):
    """Hook frame: show the WHOLE photo on a blurred backdrop.

    Hard-cropping a landscape photo to 9:16 cuts the subject's head off
    (goblin shark QA). Contain + blurred fill keeps everything visible.
    """
    img = Image.open(img_path).convert("RGB")
    scale = max(w / img.width, h / img.height)
    nw, nh = int(img.width * scale + 0.5), int(img.height * scale + 0.5)
    bg = img.resize((nw, nh), Image.LANCZOS)
    left, top = (nw - w) // 2, (nh - h) // 2
    bg = bg.crop((left, top, left + w, top + h)).filter(ImageFilter.GaussianBlur(28))
    bg = Image.eval(bg, lambda v: int(v * 0.55))
    fg_scale = min(w * 0.96 / img.width, h * 0.72 / img.height)
    fw, fh = int(img.width * fg_scale), int(img.height * fg_scale)
    fg = img.resize((fw, fh), Image.LANCZOS)
    ox, oy = (w - fw) // 2, int(h * 0.42 - fh / 2)
    bg.paste(fg, (ox, oy))
    return bg.filter(ImageFilter.GaussianBlur(0.4))


def _hook_font():
    for p in HOOK_FONT_CANDIDATES:
        if Path(p).exists():
            return p
    return HOOK_FONT_CANDIDATES[1]


def hook_card_text(script):
    t = (script.get("hook_card") or "").strip()
    if not t:
        title = script.get("title", "")
        t = (title.split(":", 1)[1].strip() if ":" in title
             else " ".join(title.split()[:6]))
    return t.upper()


def _wrap_hook(text, max_chars):
    if len(text) <= max_chars:
        return text
    words = text.split()
    if len(words) < 2:
        return text
    best, best_diff = text, 10**9
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        if len(a) <= max_chars and len(b) <= max_chars:
            d = abs(len(a) - len(b))
            if d < best_diff:
                best, best_diff = f"{a}\n{b}", d
    return best


def _ff_path(p):
    return str(p).replace("\\", "/").replace(":", "\\:")


def render_scene_clip(img_path, dur, out_path, zoom_in=True, hook_card=None):
    w, h, fps = config.VIDEO_W, config.VIDEO_H, config.FPS
    frames = max(int(round(dur * fps)), fps)
    big_w, big_h = w * 2, h * 2

    if hook_card:
        _hook_compose(img_path, big_w, big_h).save(out_path.with_suffix(".prep.png"))
    else:
        _cover_resize(img_path, big_w, big_h).save(out_path.with_suffix(".prep.png"))

    import random
    tx = random.uniform(0.4, 0.6)
    ty = random.uniform(0.4, 0.6)

    if hook_card:
        # No punch-crop on the hook: the flash + text carry the energy and
        # the whole subject stays visible (goblin shark head was cut off).
        z = f"min(1+0.05*on/{frames},1.05)"
        fade_in = "fade=t=in:st=0:d=0.15:color=white"
    elif zoom_in:
        z = f"min(1+0.14*on/{frames},1.14)"
        fade_in = "fade=t=in:st=0:d=0.35"
    else:
        z = f"max(1.14-0.14*on/{frames},1.001)"
        fade_in = "fade=t=in:st=0:d=0.35"
    fade_out_start = max(dur - 0.45, 0)
    parts = [
        f"zoompan=z='{z}':x='iw*{tx}-(iw/zoom*{tx})':y='ih*{ty}-(ih/zoom*{ty})'"
        f":d={frames}:s={w}x{h}:fps={fps}",
        fade_in,
        f"fade=t=out:st={fade_out_start:.3f}:d=0.45",
    ]
    if hook_card:
        max_chars = 16 if h > w else 40
        fs = 112 if h > w else 72
        txt = out_path.with_suffix(".hook.txt")
        txt.write_text(_wrap_hook(hook_card, max_chars), encoding="utf-8")
        parts.append(
            f"drawtext=fontfile='{_ff_path(_hook_font())}'"
            f":textfile='{_ff_path(txt)}':fontsize={fs}"
            f":fontcolor=white:borderw=8:bordercolor=black"
            f":x=(w-text_w)/2:y=h*0.17:line_spacing=16"
            f":enable='between(t,0,2.6)'"
            f":alpha='if(lt(t,0.18),t/0.18,if(lt(t,2.2),1,max(0,(2.55-t)/0.35)))'"
        )
    parts.append("format=yuv420p")
    vf = ",".join(parts)
    run([
        "ffmpeg", "-y", "-loop", "1", "-i", str(out_path.with_suffix(".prep.png")),
        "-vf", vf, "-t", f"{dur:.3f}",
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-r", str(fps), "-an", str(out_path),
    ])
    out_path.with_suffix(".prep.png").unlink(missing_ok=True)
    out_path.with_suffix(".hook.txt").unlink(missing_ok=True)


def concat_clips(clips, out_path):
    list_file = out_path.parent / "concat_list.txt"
    lines = [f"file '{c.resolve().as_posix()}'" for c in clips]
    list_file.write_text("\n".join(lines), encoding="utf-8")
    run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0",
        "-i", str(list_file), "-c", "copy", str(out_path),
    ])
    list_file.unlink(missing_ok=True)


def synth_drone(total_dur, out_path):
    d = f"{total_dur:.3f}"
    fc = (
        f"anoisesrc=color=brown:r=44100:a=0.55:d={d}[n];"
        f"sine=frequency=52:sample_rate=44100:duration={d}[s1];"
        f"sine=frequency=78:sample_rate=44100:duration={d}[s2];"
        f"[s1][s2]amix=inputs=2:normalize=0,apulsator=hz=0.07:amount=0.6,volume=0.5[d];"
        f"[n]lowpass=f=140,volume=0.6[nf];"
        f"[nf][d]amix=inputs=2:normalize=0,lowpass=f=320,"
        f"afade=t=in:st=0:d=3,afade=t=out:st={max(total_dur-4,0):.3f}:d=4,"
        f"volume={config.MUSIC_VOLUME}[out]"
    )
    run([
        "ffmpeg", "-y", "-filter_complex", fc, "-map", "[out]",
        "-ar", "44100", "-ac", "2", str(out_path),
    ])


def mix_audio(video_path, narration_wav, drone_wav, out_path):
    run([
        "ffmpeg", "-y", "-i", str(video_path),
        "-i", str(narration_wav), "-i", str(drone_wav),
        "-filter_complex",
        f"[1:a]volume={config.NARRATION_VOLUME}[v];"
        f"[v][2:a]amix=inputs=2:duration=first:normalize=0[a]",
        "-map", "0:v", "-map", "[a]",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(out_path),
    ])


def burn_subtitles(video_path, srt_name, out_path):
    workdir = video_path.parent
    vf = f"subtitles={srt_name}:force_style='{config.SUB_STYLE}'"
    cmd = [
        "ffmpeg", "-y", "-i", video_path.name,
        "-vf", vf,
        "-c:v", "libx264", "-preset", "medium", "-crf", "20",
        "-c:a", "copy", out_path.name,
    ]
    r = subprocess.run(cmd, cwd=str(workdir), capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"subtitle burn failed:\n{r.stderr[-1500:]}")


def _clip_is_stale(clip, img, dur, hook_card=None):
    """A cached clip is only reusable if it was built from THIS image at THIS length.

    Otherwise swapping a photo silently leaves the old footage in the video.
    """
    if config.FRESH or not clip.exists():
        return True
    try:
        if probe_duration(clip) <= 0.5:
            return True
    except Exception:
        return True
    stamp = clip.with_suffix(".stamp")
    try:
        card = hashlib.md5((hook_card or "").encode()).hexdigest()[:8]
        token = f"{RENDER_VERSION}|{int(img.stat().st_mtime)}|{int(dur * 100)}|{card}"
    except OSError:
        return True
    try:
        return stamp.read_text(encoding="utf-8").strip() != token
    except Exception:
        return True


def assemble(outdir, segments, offsets, total_dur, captions_srt, final_path,
             hook_card=None):
    clip_dir = outdir / "clips"
    clip_dir.mkdir(exist_ok=True)

    print("  [assemble] rendering scene clips (Ken Burns)...")
    clips = []
    for i, seg in enumerate(segments):
        pre = config.FIRST_PRE_PAD if i == 0 else config.PRE_PAD
        dur = pre + seg["dur"] + config.POST_PAD
        img = outdir / "images" / f"{seg['name']}.png"
        clip = clip_dir / f"{seg['name']}.mp4"
        card = hook_card if i == 0 else None
        if not _clip_is_stale(clip, img, dur, card):
            clips.append(clip)
            continue
        render_scene_clip(img, dur, clip, zoom_in=(i % 2 == 0), hook_card=card)
        cl = hashlib.md5((card or "").encode()).hexdigest()[:8]
        clip.with_suffix(".stamp").write_text(
            f"{RENDER_VERSION}|{int(img.stat().st_mtime)}|{int(dur * 100)}|{cl}",
            encoding="utf-8",
        )
        clips.append(clip)

    silent = outdir / "_concat.mp4"
    concat_clips(clips, silent)

    print("  [assemble] synthesizing ambient score...")
    drone = outdir / "_drone.wav"
    synth_drone(total_dur, drone)

    print("  [assemble] mixing narration + score...")
    av = outdir / "_av.mp4"
    mix_audio(silent, outdir / "_narration.wav", drone, av)

    print("  [assemble] burning captions...")
    burn_subtitles(av, captions_srt.name, final_path)

    for tmp in (silent, av, drone):
        tmp.unlink(missing_ok=True)
