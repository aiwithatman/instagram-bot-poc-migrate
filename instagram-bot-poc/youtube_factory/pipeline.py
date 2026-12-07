import argparse
import json
import sys
import threading
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config


def parse_args():
    p = argparse.ArgumentParser(description="Free AI faceless-video factory")
    p.add_argument("--topic", required=True)
    p.add_argument("--niche", default="history", choices=["history", "animal"])
    p.add_argument("--scenes", type=int, default=None,
                   help="scene count (default: 6 long, 3 Shorts)")
    p.add_argument("--ratio", default="16:9", choices=["16:9", "9:16"])
    p.add_argument("--shorts", action="store_true",
                   help="vertical YouTube Short: 1080x1920, under 60s, hook-first")
    p.add_argument("--resolution", default="1080", choices=list(config.RESOLUTIONS),
                   help="1080, 1440 or 2160 (4K)")
    p.add_argument("--outdir", default=None)
    p.add_argument("--fresh", action="store_true",
                   help="ignore cached artifacts and regenerate everything")
    p.add_argument("--allow-fallback", action="store_true",
                   help="build even if the script is a low-quality fallback")
    return p.parse_args()


def main():
    args = parse_args()
    if args.shorts:
        args.ratio = "9:16"
    if args.ratio == "9:16":
        config.VIDEO_W, config.VIDEO_H = 1080, 1920
        config.SUB_STYLE = config.SUB_STYLE_VERTICAL
    else:
        config.VIDEO_W, config.VIDEO_H = config.RESOLUTIONS[args.resolution]
    config.RESOLUTION = args.resolution
    config.FRESH = args.fresh

    import research
    import voice
    import visuals
    import assemble
    import thumbnail
    import seo

    slug = config.slugify(args.topic)
    if args.shorts:
        slug = "shorts_" + slug   # must match daily.py's expected directory name
    outdir = Path(args.outdir) if args.outdir else config.ROOT / "output" / slug
    outdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    print(f"[1/6] Researching + writing script: {args.topic}")
    script_file = outdir / "script.json"
    if script_file.exists() and not args.fresh:
        script = json.loads(script_file.read_text(encoding="utf-8"))
        print("       (resumed cached script)")
    else:
        script = research.generate_script(
        args.topic, args.scenes, niche=args.niche, shorts=args.shorts
    )
        script_file.write_text(json.dumps(script, indent=2), encoding="utf-8")
    if script.get("fallback") and not args.allow_fallback:
        print("  [pipeline] ABORT: fallback (low quality) script; "
              "pass --allow-fallback to build anyway")
        sys.exit(3)
    print(f"       title: {script.get('title')}")

    print("[2/6] Generating visuals (background) + voiceover...")
    img_result = {}

    def img_worker():
        nonlocal img_result
        _, img_result = visuals.generate_all(script, outdir)

    img_thread = threading.Thread(target=img_worker)
    img_thread.start()

    segments = voice.synthesize_all(script, outdir)

    offsets = []
    cursor = 0.0
    for i, seg in enumerate(segments):
        pre = config.FIRST_PRE_PAD if i == 0 else config.PRE_PAD
        offsets.append(cursor + pre)
        cursor += pre + seg["dur"] + config.POST_PAD
    total_dur = cursor
    print(f"       runtime: {total_dur:.1f}s")

    all_cues = []
    for i, seg in enumerate(segments):
        wf = Path(str(seg["mp3"]) + ".words.json")
        words = json.loads(wf.read_text(encoding="utf-8"))
        all_cues.extend(voice.build_cues(words, offsets[i]))
    srt_path = outdir / "captions.srt"
    voice.write_srt(all_cues, srt_path)

    narration_wav = outdir / "_narration.wav"
    voice.build_narration_track(segments, total_dur, narration_wav)

    img_thread.join()
    if not img_result:
        raise RuntimeError("visual generation failed completely")

    print(f"[3/6] Assembling video ({config.VIDEO_W}x{config.VIDEO_H})...")
    final = outdir / "video.mp4"
    assemble.assemble(outdir, segments, offsets, total_dur, srt_path, final,
                      hook_card=assemble.hook_card_text(script))
    narration_wav.unlink(missing_ok=True)

    print("[4/6] SEO metadata...")
    meta = seo.write_metadata(
        script, args.topic, outdir / "metadata.json",
        niche=args.niche, shorts=args.shorts,
    )
    credits_file = outdir / "image_credits.json"
    if credits_file.exists() and "Image credits:" not in meta.get("description", ""):
        credits = json.loads(credits_file.read_text(encoding="utf-8"))
        if credits:
            meta["description"] += "\n\nImage credits:\n- " + "\n- ".join(credits)
            (outdir / "metadata.json").write_text(
                json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            print(f"       image credits appended ({len(credits)})")

    print("[5/6] Thumbnail...")
    hero = outdir / "images" / "scene_00.png"
    if args.shorts:
        # Shorts pick their own frame; a 16:9 thumbnail is not used.
        print("       skipped (Shorts use an auto-selected frame)")
    else:
        thumbnail.create(hero, meta["thumbnail_text"], outdir / "thumbnail.jpg",
                         accent_word=meta.get("accent_word"))

    print("[6/6] Done.")
    print(f"       video:     {final}")
    if not args.shorts:
        print(f"       thumbnail: {outdir / 'thumbnail.jpg'}")
    print(f"       metadata:  {outdir / 'metadata.json'}")
    print(f"       elapsed:   {time.time() - t0:.0f}s")


if __name__ == "__main__":
    main()
