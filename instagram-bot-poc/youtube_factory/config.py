import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent
WORKSPACE = ROOT.parent


def load_env():
    env_path = WORKSPACE / ".env"
    if env_path.exists():
        for line in env_path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, _, val = line.partition("=")
                os.environ.setdefault(key.strip(), val.strip())


load_env()

CHANNEL_NAME = "Ancient World Uncovered"

FRESH = False

GEMINI_API_KEY = os.environ.get("GEMINI_API_KEY", "")
GEMINI_MODEL = "gemini-2.5-flash"
GEMINI_VISION_MODEL = "gemini-2.5-flash-lite"
GEMINI_FALLBACK_MODEL = "gemini-2.5-flash-lite"

VOICE = "en-US-ChristopherNeural"
VOICE_RATE = "+4%"
VOICE_PITCH = "-2Hz"

PIPER_VOICE = ROOT / "voices" / "en_US-ryan-high.onnx"
PIPER_LENGTH_SCALE = 0.85

VISION_CHECK = False
# Use local Ollama vision as primary when available (qwen3.5:4b with think=false
# verified reliable on this machine). Gemini is fallback only.
# DISABLED for now due to model API compatibility issues; quality checks + Gemini fallback used.
VISION_USE_LOCAL = False
LOCAL_VISION_MODEL = os.environ.get("LOCAL_VISION_MODEL", "qwen3.5:4b")
# Reject images that look like placeholder/abstract ovals (low edge/detail).
IMAGE_MIN_EDGE = 2.5
IMAGE_MIN_STD = 10.0
# Per-run Gemini vision budget. Gemini free tier = 20 req/day per model.
VISION_BUDGET = 9

# Render resolution presets. Higher = slower render + bigger upload, better quality.
RESOLUTIONS = {
    "1080": (1920, 1080),
    "1440": (2560, 1440),
    "2160": (3840, 2160),  # 4K
}
VIDEO_W = 1920
VIDEO_H = 1080
FPS = 30
RESOLUTION = "1080"

# Minimum source image width so 4K doesn't upscale blurry stock photos.
def min_image_width():
    if VIDEO_W >= 3840:
        return 3200
    if VIDEO_W >= 2560:
        return 2200
    return 1200

SCENE_COUNT = 6
SHORT_SCENE_COUNT = 3
IMAGE_MODEL = "flux"
IMAGE_WORKERS = 3

PRE_PAD = 0.35
POST_PAD = 0.55
FIRST_PRE_PAD = 0.60

MUSIC_VOLUME = 0.20
NARRATION_VOLUME = 1.0

SUB_STYLE = (
    "FontName=Arial,FontSize=15,PrimaryColour=&H00FFFFFF&,"
    "OutlineColour=&H00000000&,BorderStyle=1,Outline=2,Shadow=1,"
    "Bold=1,MarginV=46"
)

# Vertical (Shorts) captions sit higher and larger so they read on phones.
# NOTE: SRT burns use libass's default PlayRes (384x288) - MarginV is in that
# space, so 320 pushed text off-screen. 60 lands ~70% down a 1920-tall frame.
SUB_STYLE_VERTICAL = (
    "FontName=Arial,FontSize=13,PrimaryColour=&H00FFFFFF&,"
    "OutlineColour=&H00000000&,BorderStyle=1,Outline=2,Shadow=1,"
    "Bold=1,MarginV=60"
)

STYLE_SUFFIX = (
    "cinematic film still, dramatic volumetric lighting, photorealistic, "
    "hyper-detailed, atmospheric haze, 8k, no text, no watermark"
)


def slugify(text, maxlen=48):
    keep = "".join(c if c.isalnum() else "-" for c in text.lower())
    slug = "-".join(p for p in keep.split("-") if p)
    return slug[:maxlen].rstrip("-") or "episode"
