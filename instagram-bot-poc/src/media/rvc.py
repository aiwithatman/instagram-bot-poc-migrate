"""RVC voice conversion utilities for multiple voice models."""
import os
import tempfile
import asyncio
import logging

logger = logging.getLogger(__name__)

_RVC_INSTANCES: dict = {}

MODEL_CONFIGS = {
    "peter_griffin": {
        "dir": "Peter_Griffin",
        "pth": "peter_griffin_rvcv2_fittest.pth",
        "index": "added_IVF694_Flat_nprobe_1_peter_griffin_rvcv2_v2.index",
    },
    "stewie_griffin": {
        "dir": "Stewie_Griffin",
        "pth": "Stewie_Griffin_400e_18400s.pth",
        "index": "Stewie_Griffin.index",
    },
    "naruto": {
        "dir": "Naruto",
        "pth": "naruto-uzumaki-by-mboisuper.pth",
        "index": "added_IVF102_Flat_nprobe_1_naruto-uzumaki-by-mboisuper_v2.index",
    },
    "goku": {
        "dir": "Goku",
        "pth": "Goku.pth",
        "index": "added_IVF373_Flat_nprobe_1_Goku_v2.index",
    },
    "luffy": {
        "dir": "Luffy",
        "pth": "Luffy-ENG-4Kids_fittest.pth",
        "index": "added_IVF293_Flat_nprobe_1_Luffy-ENG-4Kids_v2.index",
    },
    "gojo": {
        "dir": "Gojo2",
        "pth": "Satoru_Gojo_VA_Kaiji_Tang_English_Dub.pth",
        "index": "added_IVF158_Flat_nprobe_1_Satoru_Gojo_VA_Kaiji_Tang_English_Dub.index",
    },
    "jiraiya": {
        "dir": "Jiraiya",
        "pth": "Ero2333333.pth",
        "index": "added_IVF206_Flat_nprobe_1.index",
        "version": "v1",
    },
}

PER_CHARACTER_F0UP_KEY: dict[str, int] = {
    "naruto": 5,
    "luffy": 4,
    "goku": 0,
    "gojo": -1,  # -2 was too deep (RVC=141Hz vs Gojo=161Hz); -1 raises closer to Kaiji Tang's natural tone
    "jiraiya": 0,
    "peter_griffin": 0,
    "stewie_griffin": 0,
}

PER_CHARACTER_RVC_PARAMS: dict[str, dict] = {
    "naruto": {"rms_mix_rate": 0.5, "filter_radius": 1, "protect": 0.25},
    "luffy":  {"rms_mix_rate": 0.5, "filter_radius": 1, "protect": 0.25},
    "gojo":   {"rms_mix_rate": 0.75, "filter_radius": 1, "protect": 0.33, "f0method": "rmvpe"},
}

# TTS input voice per character — match source voice gender/pitch to RVC target
# Naruto (Maile Flanagan, female) and Luffy (Erica Schroeder, female 4Kids)
# need female TTS input so RVC doesn't strain converting deep male → high voice
# Pronunciation overrides for edge-tts (key: display text, value: phonetic spelling)
PRONUNCIATION_FIXES: dict[str, str] = {
    "Luffy": "Luffee",
    "LUFFY": "LUFFEE",
    "Kakuzu": "Kaakuzu",
    "KAKUZU": "KAAKUZU",
    "Nanami": "Nah-nah-mee",
    "NANAMI": "NAH-NAH-MEE",
    "Kento": "Ken-toh",
    "Mahito": "Mah-hee-toh",
    "MAHITO": "MAH-HEE-TOH",
}


def _fix_text(text: str) -> str:
    for wrong, correct in PRONUNCIATION_FIXES.items():
        text = text.replace(wrong, correct)
    return text


PER_CHARACTER_TTS_VOICE: dict[str, str] = {
    "naruto": "en-US-AriaNeural",
    "luffy": "en-US-AriaNeural",
    "goku": "en-US-SteffanNeural",
    "gojo": "en-US-EricNeural",  # youthful/energetic → better match for Gojo's arrogant fast-talking style
    "jiraiya": "en-US-SteffanNeural",
    "peter_griffin": "en-US-SteffanNeural",
    "stewie_griffin": "en-US-JennyNeural",
}

PER_CHARACTER_TTS_RATE: dict[str, str] = {
}

def get_rvc(model_name: str = "peter_griffin"):
    global _RVC_INSTANCES
    if model_name not in _RVC_INSTANCES:
        from rvc_python.infer import RVCInference
        cfg = MODEL_CONFIGS[model_name]
        base = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), 'rvc_models')
        model_path = os.path.join(base, cfg["dir"], cfg["pth"])
        index_path = os.path.join(base, cfg["dir"], cfg["index"]) if cfg.get("index") else ""
        f0up_key = PER_CHARACTER_F0UP_KEY.get(model_name, 0)
        logger.info(f"Initializing RVC with {model_name} model (f0up_key={f0up_key})...")
        version = cfg.get("version", "v2")
        _RVC_INSTANCES[model_name] = RVCInference(
            models_dir=os.path.dirname(os.path.dirname(model_path)),
            device="cpu:0",
            model_path=model_path,
            index_path=index_path,
            version=version,
        )
        extra_params = PER_CHARACTER_RVC_PARAMS.get(model_name, {})
        protect = extra_params.get("protect", 0.33)
        rms_mix_rate = extra_params.get("rms_mix_rate", 0.25)
        filter_radius = extra_params.get("filter_radius", 3)
        if not cfg.get("index"):
            _RVC_INSTANCES[model_name].set_params(f0up_key=f0up_key, protect=protect, index_rate=0)
        else:
            _RVC_INSTANCES[model_name].set_params(f0up_key=f0up_key, protect=protect)
        _RVC_INSTANCES[model_name].set_params(rms_mix_rate=rms_mix_rate, filter_radius=filter_radius)
        f0method = extra_params.get("f0method", "harvest")
        _RVC_INSTANCES[model_name].set_params(f0method=f0method)
        logger.info(f"RVC initialized for {model_name} (f0up_key={f0up_key}, protect={protect}, rms_mix_rate={rms_mix_rate}, filter_radius={filter_radius}, f0method={f0method}).")
    return _RVC_INSTANCES[model_name]


async def text_to_voice(text: str, output_path: str, model_name: str = "peter_griffin",
                        tts_segments: list[dict] | None = None) -> str:
    """Generate TTS with a given RVC voice model.

    1. Generates clean TTS via edge-tts (optionally multi-part with different prosody)
    2. Concatenates segments (if multi-part) and converts to target voice via RVC

    tts_segments: list of dicts with keys 'text', 'rate' (optional), 'pitch' (optional)
                  If provided, overrides single text and generates each segment separately.
    Returns output_path.
    """
    import edge_tts
    import subprocess

    tts_voice = PER_CHARACTER_TTS_VOICE.get(model_name, "en-US-SteffanNeural")

    if tts_segments:
        # Multi-part TTS with different prosody per segment
        segment_files = []
        for i, seg in enumerate(tts_segments):
            seg_text = _fix_text(seg["text"])
            seg_rate = seg.get("rate", PER_CHARACTER_TTS_RATE.get(model_name, "+0%"))
            seg_pitch = seg.get("pitch", "+0Hz")
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
                seg_path = f.name
            communicate = edge_tts.Communicate(seg_text, tts_voice, rate=seg_rate, pitch=seg_pitch)
            await communicate.save(seg_path)
            # edge-tts may not save as proper WAV; convert via ffmpeg
            converted = seg_path + ".conv.wav"
            subprocess.run(
                ["ffmpeg", "-y", "-i", seg_path, "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le", converted],
                capture_output=True, timeout=60,
            )
            segment_files.append(converted)
            os.unlink(seg_path)
            logger.info(f"TTS segment {i+1}/{len(tts_segments)}: rate={seg_rate}, pitch={seg_pitch}")

        # Concatenate all segments
        import wave
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            tts_path = f.name
        if len(segment_files) == 1:
            os.replace(segment_files[0], tts_path)
        else:
            frames = []
            params = None
            for sp in segment_files:
                with wave.open(sp, "rb") as w:
                    if params is None:
                        params = w.getparams()
                    frames.append(w.readframes(w.getnframes()))
            with wave.open(tts_path, "wb") as w:
                w.setparams(params)
                for frame in frames:
                    w.writeframes(frame)
            for sp in segment_files:
                try:
                    os.unlink(sp)
                except OSError:
                    pass
    else:
        # Single-part TTS (original behavior)
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f:
            tts_path = f.name
        fixed_text = _fix_text(text)
        rate = PER_CHARACTER_TTS_RATE.get(model_name, "+0%")
        communicate = edge_tts.Communicate(fixed_text, tts_voice, rate=rate)
        await communicate.save(tts_path)
        logger.info(f"TTS generated: {tts_path}")

    rvc = get_rvc(model_name)
    os.makedirs(os.path.dirname(output_path) or ".", exist_ok=True)
    rvc.infer_file(tts_path, output_path)

    try:
        os.unlink(tts_path)
    except OSError:
        pass

    logger.info(f"{model_name} voice saved: {output_path}")
    return output_path


async def text_to_peter_griffin(text: str, output_path: str) -> str:
    return await text_to_voice(text, output_path, "peter_griffin")


async def text_to_stewie_griffin(text: str, output_path: str) -> str:
    return await text_to_voice(text, output_path, "stewie_griffin")


def text_to_peter_griffin_sync(text: str, output_path: str) -> str:
    return asyncio.run(text_to_peter_griffin(text, output_path))


def text_to_stewie_griffin_sync(text: str, output_path: str) -> str:
    return asyncio.run(text_to_stewie_griffin(text, output_path))


def text_to_voice_sync(text: str, output_path: str, model_name: str = "peter_griffin",
                       tts_segments: list[dict] | None = None) -> str:
    return asyncio.run(text_to_voice(text, output_path, model_name, tts_segments=tts_segments))
