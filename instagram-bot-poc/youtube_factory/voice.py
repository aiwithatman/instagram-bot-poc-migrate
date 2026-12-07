import asyncio
import json
import time
import wave
from pathlib import Path

import edge_tts

import config


def _fmt_ts(t):
    h = int(t // 3600)
    m = int((t % 3600) // 60)
    s = int(t % 60)
    ms = int(round((t - int(t)) * 1000))
    if ms >= 1000:
        s += 1
        ms = 0
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


async def _synth(text, out_mp3, words_out):
    comm = edge_tts.Communicate(
        text, config.VOICE, rate=config.VOICE_RATE, pitch=config.VOICE_PITCH,
        boundary="WordBoundary",
    )
    words = []
    with open(out_mp3, "wb") as f:
        async for chunk in comm.stream():
            if chunk["type"] == "audio":
                f.write(chunk["data"])
            elif chunk["type"] == "WordBoundary":
                words.append(
                    {
                        "text": chunk["text"],
                        "start": chunk["offset"] / 1e7,
                        "dur": chunk["duration"] / 1e7,
                    }
                )
    with open(words_out, "w", encoding="utf-8") as f:
        json.dump(words, f)
    return words


_edge_ok = True
_piper_voice = None


def _piper_load():
    global _piper_voice
    if _piper_voice is None:
        from piper import PiperVoice
        print("    [voice] loading piper model...")
        _piper_voice = PiperVoice.load(str(config.PIPER_VOICE))
    return _piper_voice


def _piper_synth(text, out_mp3, words_out):
    from piper import SynthesisConfig

    voice = _piper_load()
    cfg = SynthesisConfig(length_scale=config.PIPER_LENGTH_SCALE)
    chunks = list(voice.synthesize(text, syn_config=cfg))
    if not chunks:
        raise RuntimeError("piper produced no audio")
    with wave.open(str(out_mp3), "wb") as w:
        w.setnchannels(chunks[0].sample_channels)
        w.setsampwidth(chunks[0].sample_width)
        w.setframerate(chunks[0].sample_rate)
        for c in chunks:
            w.writeframes(c.audio_int16_bytes)
    dur = wav_duration(out_mp3)
    tokens = text.split()
    total_chars = sum(len(t) for t in tokens) or 1
    words = []
    pos = 0.0
    for tok in tokens:
        share = (len(tok) / total_chars) * dur
        words.append({"text": tok, "start": pos, "dur": share})
        pos += share
    Path(words_out).write_text(json.dumps(words), encoding="utf-8")
    return words


def _fallback_tts(text, out_mp3, words_out):
    from gtts import gTTS

    tts = gTTS(text=text, lang="en", slow=False)
    tts.save(str(out_mp3))
    dur = wav_duration(out_mp3)
    tokens = text.split()
    total_chars = sum(len(t) for t in tokens) or 1
    words = []
    pos = 0.0
    for tok in tokens:
        share = (len(tok) / total_chars) * dur
        words.append({"text": tok, "start": pos, "dur": share})
        pos += share
    Path(words_out).write_text(json.dumps(words), encoding="utf-8")
    return words


def synth_segment(text, out_mp3):
    global _edge_ok
    words_file = str(out_mp3) + ".words.json"
    if _edge_ok:
        for attempt in range(2):
            try:
                asyncio.run(_synth(text, str(out_mp3), words_file))
                return words_file
            except Exception as e:
                print(f"    [voice] edge-tts error ({type(e).__name__}), retry {attempt + 1}/2")
                time.sleep(4)
        _edge_ok = False
        print("    [voice] edge-tts unavailable, switching to piper")
    try:
        _piper_synth(text, out_mp3, words_file)
        return words_file
    except Exception as e:
        print(f"    [voice] piper failed ({type(e).__name__}: {e}), falling back to gTTS")
    _fallback_tts(text, out_mp3, words_file)
    return words_file


def mp3_to_wav(mp3_path, wav_path):
    import subprocess

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(mp3_path),
            "-ar", "44100", "-ac", "1", "-sample_fmt", "s16",
            str(wav_path),
        ],
        check=True,
        capture_output=True,
    )


def wav_duration(path):
    import subprocess

    r = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", str(path)],
        check=True, capture_output=True, text=True,
    )
    return float(r.stdout.strip())


def build_cues(words, scene_offset, max_words=7, max_dur=3.4, gap_break=0.55):
    cues = []
    cur, cur_start, cur_end = [], None, 0.0
    for w in words:
        ws, we = w["start"], w["start"] + w["dur"]
        if cur and (
            len(cur) >= max_words
            or (cur_start is not None and ws - cur_end > gap_break)
            or (ws - cur_start) > max_dur
        ):
            cues.append((cur_start, cur_end, " ".join(cur)))
            cur, cur_start = [], None
        if cur_start is None:
            cur_start = ws
        cur.append(w["text"])
        cur_end = we
    if cur:
        cues.append((cur_start, cur_end, " ".join(cur)))
    return [(scene_offset + a, scene_offset + b, txt) for a, b, txt in cues]


def write_srt(cues, path):
    lines = []
    for i, (a, b, txt) in enumerate(cues, 1):
        lines.append(f"{i}\n{_fmt_ts(a)} --> {_fmt_ts(b)}\n{txt}\n")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))


def build_narration_track(segments, total_dur, out_wav):
    rate = 44100
    total_samples = int(total_dur * rate)
    buf = bytearray(b"\x00" * (total_samples * 2))
    cursor = 0.0
    offsets = []
    for i, seg in enumerate(segments):
        pre = config.FIRST_PRE_PAD if i == 0 else config.PRE_PAD
        start = cursor + pre
        offsets.append(start)
        wav_path = str(seg["mp3"]) + ".wav"
        mp3_to_wav(seg["mp3"], wav_path)
        with wave.open(wav_path, "rb") as w:
            frames = w.readframes(w.getnframes())
        pos = int(start * rate) * 2
        end = min(pos + len(frames), len(buf))
        buf[pos:end] = frames[: end - pos]
        cursor = start + seg["dur"] + config.POST_PAD
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(bytes(buf))
    return offsets


def synthesize_all(script, outdir):
    audio_dir = outdir / "audio"
    audio_dir.mkdir(parents=True, exist_ok=True)
    segments = []

    parts = [("hook", script["hook"])]
    for i, sc in enumerate(script["scenes"]):
        parts.append((f"scene_{i:02d}", sc["narration"]))
    parts.append(("outro", script["outro"]))

    for name, text in parts:
        mp3 = audio_dir / f"{name}.mp3"
        wf = Path(str(mp3) + ".words.json")
        if mp3.exists() and wf.exists() and not config.FRESH:
            words = json.loads(wf.read_text(encoding="utf-8"))
            if words:
                print(f"  [voice] {name}: cached")
                segments.append({"name": name, "mp3": mp3, "dur": wav_duration(mp3)})
                continue
            mp3.unlink(missing_ok=True)
        print(f"  [voice] {name}: {len(text.split())} words")
        synth_segment(text, mp3)
        segments.append({"name": name, "mp3": mp3, "dur": wav_duration(mp3)})
    return segments
