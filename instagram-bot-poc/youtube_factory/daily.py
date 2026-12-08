"""Daily runner: 1 history + 1 animal fact video/day -> build, upload public, playlist.

Safety: never deletes anything. Ledger (posted_topics.json) prevents double posting.
Lock file prevents two runs overlapping (Task Scheduler + manual run).
"""
import argparse
import json
import os
import subprocess
import sys
import time
from datetime import datetime, date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import config
import topics

ROOT = Path(__file__).resolve().parent
LOG_FILE = ROOT / "daily.log"
LOCK_FILE = ROOT / "daily.lock"
PLAYLISTS = {"history": "Historical Facts", "animal": "Animal Facts"}


def log(msg):
    line = f"[{datetime.now():%Y-%m-%d %H:%M:%S}] {msg}"
    print(line, flush=True)
    with LOG_FILE.open("a", encoding="utf-8") as f:
        f.write(line + "\n")


def acquire_lock(max_age_hours=6):
    if LOCK_FILE.exists():
        try:
            age = time.time() - LOCK_FILE.stat().st_mtime
            pid = LOCK_FILE.read_text(encoding="utf-8").strip()
            if age < max_age_hours * 3600:
                log(f"ABORT: another run is active (pid {pid}, {age/60:.0f} min old)")
                sys.exit(1)
            log(f"clearing stale lock from pid {pid} ({age/60:.0f} min old)")
            LOCK_FILE.unlink()
        except Exception:
            LOCK_FILE.unlink(missing_ok=True)
    LOCK_FILE.write_text(str(os.getpid()), encoding="utf-8")
    return True


def release_lock():
    LOCK_FILE.unlink(missing_ok=True)


def run_video(niche, topic, resolution, dry_run, skip_upload, shorts=False):
    slug = config.slugify(topic)
    outdir = config.ROOT / "output" / (("shorts_" if shorts else "") + slug)
    playlist = ("Fact Shorts" if shorts else PLAYLISTS[niche])
    ledger = topics.load_ledger()
    ledger_key = topic.lower() + ("::short" if shorts else "")
    prior = ledger["posted"].get(ledger_key)

    log(f"--- {niche.upper()}{' SHORT' if shorts else ''} | {topic} ---")
    if prior and prior.get("video_id"):
        log(f"  already posted as {prior['video_id']}, skipping")
        return prior["video_id"]

    if dry_run:
        kind = "shorts" if shorts else resolution
        log(f"  [dry-run] would build {outdir.name} ({kind}) -> playlist '{playlist}'")
        return None

    cmd = [
        sys.executable, "-u", str(ROOT / "pipeline.py"),
        "--topic", topic, "--niche", niche, "--resolution", resolution,
        "--allow-fallback",
    ]
    if shorts:
        cmd.append("--shorts")
    log(f"  building: {' '.join(cmd[1:])}")
    t0 = time.time()
    build_log = ROOT / "output" / "_last_build.log"
    build_log.parent.mkdir(parents=True, exist_ok=True)
    with build_log.open("w", encoding="utf-8") as bf:
        proc = subprocess.Popen(cmd, cwd=str(ROOT), stdout=subprocess.PIPE,
                                stderr=subprocess.STDOUT, text=True,
                                encoding="utf-8", errors="replace", bufsize=1)
        for line in proc.stdout:
            bf.write(line)
            bf.flush()
            print("    " + line.rstrip(), flush=True)
        rc = proc.wait()
    if rc != 0:
        log(f"  BUILD FAILED after {time.time()-t0:.0f}s (see output/_last_build.log)")
        raise RuntimeError(f"pipeline failed for {topic} (exit {rc})")

    video = outdir / "video.mp4"
    meta_p = outdir / "metadata.json"
    if not video.exists() or video.stat().st_size < 1_000_000:
        raise RuntimeError(f"video.mp4 missing/too small for {topic}")
    try:
        meta = json.loads(meta_p.read_text(encoding="utf-8"))
    except Exception:
        meta = {"video_title": topic, "description": topic, "tags": []}
    if not meta.get("video_title"):
        meta["video_title"] = topic
    try:
        script_meta = json.loads((outdir / "script.json").read_text(encoding="utf-8"))
    except Exception:
        script_meta = {}
    if script_meta.get("fallback"):
        log("  [fallback script] uploading anyway (Gemini was unavailable)")

    log(f"  build ok in {time.time()-t0:.0f}s: {video.stat().st_size/1e6:.0f} MB, "
        f"title={meta['video_title'][:50]!r}")

    if skip_upload:
        log("  [skip-upload] not uploading")
        return None

    import upload as yt_upload
    vid = yt_upload.upload(video, meta_p, "public", playlist=playlist)
    topics.record_post(niche, topic, vid, playlist,
                       ("short" if shorts else resolution), key_suffix="::short" if shorts else "")
    log(f"  UPLOADED https://youtu.be/{vid} -> playlist '{playlist}'")
    return vid


def main():
    p = argparse.ArgumentParser(description="Daily 2-video YouTube runner")
    p.add_argument("--resolution", default="1080", choices=list(config.RESOLUTIONS))
    p.add_argument("--dry-run", action="store_true")
    p.add_argument("--skip-upload", action="store_true",
                   help="build only, do not upload")
    p.add_argument("--niche", default="both", choices=["history", "animal", "both"])
    p.add_argument("--shorts", action="store_true",
                   help="build ONLY vertical Shorts instead of long videos")
    p.add_argument("--with-shorts", action="store_true",
                   help="each niche gets a long video AND a vertical Short")
    p.add_argument("--topic", default=None, help="force a specific topic")
    args = p.parse_args()

    acquire_lock()
    log(f"RUN START niche={args.niche} res={args.resolution} shorts={args.shorts} "
        f"with_shorts={args.with_shorts} dry={args.dry_run}")

    niches = ["history", "animal"] if args.niche == "both" else [args.niche]
    jobs = []
    if args.shorts:
        for niche in niches:
            jobs.append((niche, True))
    else:
        for niche in niches:
            jobs.append((niche, False))
        if args.with_shorts:
            for niche in niches:
                jobs.append((niche, True))

    results, failures = {}, []
    used_this_run = []
    for niche, is_short in jobs:
        label = f"{niche}{'-short' if is_short else ''}"
        forced = args.topic if (args.topic and len(jobs) == 1) else None
        topic = forced or topics.pick_topic(niche, avoid=used_this_run)
        used_this_run.append(topic.lower())
        try:
            results[label] = run_video(niche, topic, args.resolution,
                                       args.dry_run, args.skip_upload, shorts=is_short)
        except Exception as e:
            import traceback
            log(f"  ERROR [{label}] {type(e).__name__}: {e}")
            log(traceback.format_exc())
            failures.append(label)

    log("RUN SUMMARY: " + ", ".join(
        f"{k}={'https://youtu.be/'+str(v) if v else 'not uploaded'}"
        for k, v in results.items()))
    if failures:
        log(f"FAILED: {', '.join(failures)}")
        release_lock()
        sys.exit(1)
    release_lock()
    log("RUN OK")


if __name__ == "__main__":
    main()