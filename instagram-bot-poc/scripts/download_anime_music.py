"""Download royalty-free anime-style music for cards and scene packs."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

ANIME_OST_DIR = ROOT / "assets" / "music" / "anime_ost"
PHONK_DIR = ROOT / "assets" / "music" / "phonk"
CATALOG_PATH = ROOT / "assets" / "music" / "anime_ost_catalog.json"
YT_DLP = str(ROOT / ".venv" / "Scripts" / "yt-dlp.exe")

DOWNLOAD_TARGETS = {
    "anime_ost": {
        "dir": ANIME_OST_DIR,
        "mood": "anime_ost",
        "queries": [
            "no copyright anime epic orchestral music 2024",
            "royalty free anime battle music epic",
            "no copyright anime opening instrumental orchestral",
            "epic anime fight scene music no copyright",
            "anime dramatic piano violin emotional no copyright",
            "no copyright cinematic anime theme orchestral",
            "royalty free anime action music intense drums",
            "no copyright anime sad emotional piano music",
        ],
        "max_per_query": 2,
    },
    "phonk": {
        "dir": PHONK_DIR,
        "mood": "phonk",
        "queries": [
            "brazilian phonk no copyright 2024",
            "brazilian funk phonk edit no copyright",
            "aggressive phonk music no copyright bass boosted",
            "drift phonk cowbell no copyright",
            "brazilian bass phonk dark no copyright",
        ],
        "max_per_query": 2,
    },
}


def _download_track(query: str, output_dir: Path, max_results: int = 2) -> list[dict]:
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

    print(f"  Searching: {query}")
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)

    if result.returncode != 0:
        err = (result.stderr or "").strip()
        if err:
            print(f"  [WARN] {err[:200]}")
        return tracks

    # Check what files were downloaded
    for mp3 in output_dir.glob("*.mp3"):
        stem = mp3.stem
        if any(t["track_id"] == stem for t in tracks):
            continue
        tracks.append({
            "track_id": stem,
            "title": mp3.stem,
            "file": mp3.name,
        })
        print(f"    ✓ {mp3.name}")

    return tracks


def main() -> int:
    print("=== Downloading anime-style music pool ===\n")

    # Get existing tracks to avoid re-downloading
    existing = set()
    for category, config in DOWNLOAD_TARGETS.items():
        for f in config["dir"].glob("*.mp3"):
            existing.add(f.stem)

    catalog: dict[str, list[dict]] = {}

    for category, config in DOWNLOAD_TARGETS.items():
        print(f"\n--- {category.upper()} ---")
        before = set(f.stem for f in config["dir"].glob("*.mp3"))

        for query in config["queries"]:
            _download_track(query, config["dir"], max_results=config["max_per_query"])

        after = set(f.stem for f in config["dir"].glob("*.mp3"))
        new_files = after - before

        catalog[category] = [
            {"track_id": f, "mood": config["mood"], "file": f + ".mp3"}
            for f in sorted(new_files)
        ]
        print(f"  New {category}: {len(new_files)} tracks")

    # Also include pre-existing tracks
    for category, config in DOWNLOAD_TARGETS.items():
        existing_in_dir = [f.stem for f in config["dir"].glob("*.mp3")]
        for track_id in existing_in_dir:
            if not any(t["track_id"] == track_id for t in catalog.get(category, [])):
                catalog.setdefault(category, []).append({
                    "track_id": track_id,
                    "mood": config["mood"],
                    "file": track_id + ".mp3",
                })

    CATALOG_PATH.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")
    total = sum(len(v) for v in catalog.values())
    print(f"\n=== Done! {total} tracks in catalog ===")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
