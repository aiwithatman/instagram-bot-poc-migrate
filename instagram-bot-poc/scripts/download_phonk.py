"""Download 50+ Brazilian Phonk tracks for Division 3 scene packs."""
from __future__ import annotations
import json, subprocess, sys, time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
YT_DLP = str(ROOT / ".venv" / "Scripts" / "yt-dlp.exe")
PHONK_DIR = ROOT / "assets" / "music" / "phonk"
CATALOG_PATH = ROOT / "assets" / "music" / "anime_ost_catalog.json"

PHONK_QUERIES = [
    "brazilian phonk aggressive bass 2024 no copyright",
    "brazilian funk phonk edit dark no copyright",
    "phonk drift cowbell aggressive no copyright 2024",
    "brazilian phonk rage bass boosted no copyright",
    "dark phonk synth aggressive no copyright",
    "phonk brazilian funk dark instrumental no copyright",
    "aggressive phonk workout bass boosted no copyright",
    "phonk dark electronic bass no copyright",
    "brazilian bass phonk dark aggressive 2024",
    "phonk drift aggressive cowbell dark no copyright",
    "brazilian phonk heavy bass drums no copyright",
    "phonk rage dark bass no copyright 2024",
    "drift phonk aggressive dark instrumental no copyright",
    "brazilian phonk edit aggressive 2024 no copyright",
    "phonk dark aggressive bass boosted no copyright",
    "brazilian funk phonk dark rage no copyright",
    "phonk aggressive bass dark cowbell no copyright",
    "brazilian phonk dark synth aggressive no copyright",
    "phonk drift bass boosted aggressive 2024",
    "dark brazilian phonk rage no copyright",
]

def download_track(query: str, output_dir: Path, max_results: int = 3) -> list[dict]:
    output_dir.mkdir(parents=True, exist_ok=True)
    tracks = []
    cmd = [
        YT_DLP,
        f"ytsearch{max_results}:{query}",
        "--extract-audio",
        "--audio-format", "mp3",
        "--audio-quality", "192K",
        "--output", str(output_dir / "%(id)s.%(ext)s"),
        "--no-playlist",
        "--no-warnings",
        "--socket-timeout", "30",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=180)
        if result.returncode != 0:
            return tracks
        for mp3 in output_dir.glob("*.mp3"):
            if mp3.stem not in [t["track_id"] for t in tracks]:
                tracks.append({"track_id": mp3.stem, "file": mp3.name})
    except (subprocess.TimeoutExpired, Exception):
        pass
    return tracks

def main() -> int:
    existing = {f.stem for f in PHONK_DIR.glob("*.mp3")}
    print(f"=== Downloading Phonk Tracks ===")
    print(f"Already have: {len(existing)} tracks")
    print(f"Target: 50+\n")

    new_count = 0
    for i, q in enumerate(PHONK_QUERIES):
        current_count = len(list(PHONK_DIR.glob("*.mp3")))
        if current_count >= 55:
            print(f"\nReached {current_count} tracks — stopping early")
            break

        print(f"[{i+1}/{len(PHONK_QUERIES)}] {q[:60]}...")
        new = download_track(q, PHONK_DIR, max_results=3)
        fresh = [t for t in new if t["track_id"] not in existing]
        for t in fresh:
            existing.add(t["track_id"])
            new_count += 1
        print(f"  +{len(fresh)} new (total: {current_count + len(fresh)})")
        time.sleep(0.5)

    # Rebuild catalog
    catalog = {"anime_ost": [], "phonk": []}
    if CATALOG_PATH.exists():
        try:
            old = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
            catalog["anime_ost"] = old.get("anime_ost", [])
        except Exception:
            pass

    for mp3 in sorted(PHONK_DIR.glob("*.mp3")):
        catalog["phonk"].append({
            "track_id": mp3.stem,
            "title": mp3.stem,
            "file": mp3.name,
            "mood": "phonk",
        })

    CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_PATH.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")

    total = len(list(PHONK_DIR.glob("*.mp3")))
    print(f"\n=== DONE: {total} phonk tracks on disk ({new_count} new) ===")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
