# youtube_factory — Free AI Faceless Video Factory ($0/month)

Faceless YouTube documentary channel pipeline in the style of
"Ancient World Uncovered" — script → voice → visuals → edited video,
fully automated, zero paid services.

## Free stack (researched Aug 2026)

| Stage | Tool | Why | Cost |
|---|---|---|---|
| Script + SEO | Gemini API free tier | JSON-structured documentary scripts | $0 |
| Voiceover | edge-tts `en-US-ChristopherNeural` | Deep documentary voice, **word-level timestamps** for captions | $0 |
| Visuals | Pollinations.ai (Flux, turbo fallback) | Cinematic AI images, no API key | $0 |
| Assembly | ffmpeg zoompan Ken Burns + concat | Deterministic, no editor needed | $0 |
| Music | ffmpeg-synthesized ambient drone | Brown noise + 52/78Hz drones, ducked to -14dB | $0 |
| Captions | Word timestamps → burned SRT (libass) | Biggest retention lever | $0 |
| Thumbnail | Pillow (Impact font, accent color) | CTR driver | $0 |
| Upgrade paths | ElevenLabs voice · gpt-image-1 · YouTube Data API upload | Keys already in `.env` when you want them | optional |

Paid stacks compared (why we didn't use them): InVideo/Pictory/Fliki
($15–40/mo) produce generic stock-footage look; HeyGen avatars wrong fit for
documentaries; AutoShorts is set-and-forget but low quality ceiling. The free
pipeline matches or beats their output quality.

## Models (multi-provider, no single point of failure)

`models.py` picks the first provider that works. Everything is free.

| Job | Primary | Fallbacks |
|---|---|---|
| Script + SEO (text) | Gemini 2.5 Flash (best quality, 20/day) | Pollinations `openai-fast` (unlimited) -> Ollama local |
| Image verification | **Commons filename match (free, no API)** | Gemini flash-lite -> disabled local model |

Measured facts, not guesses:

- Gemini free tier = **20 requests/day per model**, resets on a rolling 24h window.
- With 2 videos/day the *text* cost is 4 calls/day, which fits comfortably.
- Vision used to be 18 calls/day (the real bottleneck). Commons file names are
  curated metadata (`Regalecus_glesne_NZ.jpg` = oarfish), so those images are now
  verified **for free** and Gemini vision is only used for generic stock photos.
- Local Ollama vision (`moondream`, installed) was tested and is **unreliable** -
  it rejects verified real photos - so it ships disabled (`VISION_USE_LOCAL=False`).
- Pollinations is unlimited but throttles/timeouts on long generations, so the
  free path builds scripts in small chunks (plan + one call per scene) instead of
  one huge request, and validates every scene (>=30 words) before accepting.

## Daily auto-posting (2 videos/day)

```powershell
# one-shot: 1 history + 1 animal video -> build, upload PUBLIC, add to playlist
python youtube_factory\daily.py

# options
python youtube_factory\daily.py --dry-run              # show topics, build nothing
python youtube_factory\daily.py --skip-upload          # build only
python youtube_factory\daily.py --niche animal         # only one niche
python youtube_factory\daily.py --resolution 2160      # 4K
```

Install the Windows scheduled task (runs daily at 06:30, machine must be ON):

```powershell
youtube_factory\schedule_task.bat
```

How it works:

- `topics.py` holds 51 history + 48 animal topics, picks randomly, and skips
  anything in `posted_topics.json` so you never repeat a video.
- Each video goes to its playlist: history -> **Historical Facts**, animal -> **Animal Facts**.
- `daily.lock` prevents two runs overlapping; stale locks (>6h) auto-clear.
- **Safety:** never deletes anything. If Gemini is quota-blocked the script is a
  generic fallback, and `daily.py` refuses to upload it (fails loud, logs, exits 1).
- Logs: `daily.log` (runner) and `output\_last_build.log` (pipeline tail).

## Usage (single video)

```powershell
python youtube_factory\pipeline.py --topic "TOPIC HERE" --scenes 6
# options:
#   --niche history|animal   script + SEO style per niche (default history)
#   --ratio 9:16             vertical Shorts version
#   --resolution 1080|1440|2160   2160 = 4K (slower render, bigger upload)
#   --fresh                  ignore cached artifacts, regenerate all
```

Output lands in `youtube_factory\output\<slug>\`:

```
video.mp4        final video with burned captions + score
thumbnail.jpg    1280x720 CTR thumbnail
metadata.json    titles / description / tags / upload-ready fields
script.json      editable script (edit + re-run to re-use cache)
captions.srt     standalone subtitles
image_manifest.json  per-image source + CC-BY credit
audio/, images/, clips/
```

Resume support: re-running the same topic reuses cached script/audio/images/clips.
Delete artifacts or use `--fresh` to force regeneration.

## Images (how "relevant photos" are guaranteed)

1. Search order per scene: **Wikimedia Commons** -> Unsplash -> Pexels -> Pixabay
   (Commons first because it has real photos of rare subjects like oarfish).
2. Every downloaded photo is checked by **Gemini vision**: "does this actually show
   the subject?" Rejected images fall through to the next candidate.
3. If all stock fails, an AI image is generated via Pollinations.
4. CC-BY credits are collected into `image_manifest.json` / `image_credits.json`
   and appended to the YouTube description automatically.

## Gemini quota (important)

Free tier = **20 requests/day per model** (measured, not guessed):

| Model | Used for | Calls/video |
|---|---|---|
| gemini-2.5-flash | script, SEO | 2 |
| gemini-2.5-flash-lite | image vision checks (fallback for both) | up to `VISION_BUDGET` (9) |

2 videos/day = 4 script/SEO calls + up to 18 vision calls. That fits in 20/day
only if vision stays under budget — `config.VISION_BUDGET` exists for that.
Keep `VISION_BUDGET <= 9`. Quota resets roughly every 24h (observed ~05:30 IST).

## Requirements

Python 3.11, ffmpeg on PATH (`pip install edge-tts pillow piper-tts requests`).
Gemini key read from workspace `.env`. Voice falls back edge-tts -> Piper
(offline neural) -> gTTS, so the pipeline still runs when edge-tts is blocked.
