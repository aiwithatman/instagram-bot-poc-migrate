"""Download game soundtracks for Division 4 gaming posts."""
from __future__ import annotations
import json, subprocess, sys, time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
YT_DLP = str(ROOT / ".venv" / "Scripts" / "yt-dlp.exe")
GAME_DIR = ROOT / "assets" / "music" / "game"
CATALOG_PATH = ROOT / "assets" / "music" / "game_catalog.json"

GAME_TARGETS = [
    # ── DEATH STRANDING ──
    {"game": "Death Stranding", "track": "BBs Theme", "q": "Death Stranding BBs Theme instrumental Ludvig Forssell"},
    {"game": "Death Stranding", "track": "Path", "q": "Death Stranding Path OST instrumental"},
    {"game": "Death Stranding", "track": "Once Upon a Time in the West", "q": "Death Stranding Once Upon a Time in the West instrumental"},
    {"game": "Death Stranding", "track": "Bridges", "q": "Death Stranding Bridges theme OST instrumental"},
    {"game": "Death Stranding", "track": "Cliff", "q": "Death Stranding Cliff theme OST instrumental"},
    # ── ALAN WAKE 2 ──
    {"game": "Alan Wake 2", "track": "Herald of Darkness", "q": "Alan Wake 2 Herald of Darkness OST instrumental"},
    {"game": "Alan Wake 2", "track": "Dark Ocean Summoning", "q": "Alan Wake 2 Dark Ocean Summoning instrumental"},
    {"game": "Alan Wake 2", "track": "This Road", "q": "Alan Wake 2 This Road OST instrumental Poets of the Fall"},
    {"game": "Alan Wake 2", "track": "Writer", "q": "Alan Wake 2 Writer theme OST instrumental"},
    {"game": "Alan Wake 2", "track": "Old Gods of Asgard", "q": "Alan Wake 2 Old Gods of Asgard instrumental"},
    # ── GHOST OF YOTEI ──
    {"game": "Ghost of Yotei", "track": "Main Theme", "q": "Ghost of Yotei main theme OST instrumental"},
    {"game": "Ghost of Yotei", "track": "Combat Theme", "q": "Ghost of Yotei combat music OST instrumental"},
    {"game": "Ghost of Yotei", "track": "Exploration", "q": "Ghost of Yotei exploration music OST"},
    # ── GHOST OF TSUSHIMA (backup for Yotei) ──
    {"game": "Ghost of Tsushima", "track": "The Way of the Ghost", "q": "Ghost of Tsushima The Way of the Ghost instrumental"},
    {"game": "Ghost of Tsushima", "track": "Tsushima", "q": "Ghost of Tsushima main theme OST instrumental"},
    {"game": "Ghost of Tsushima", "track": "Standoff", "q": "Ghost of Tsushima standoff music OST instrumental"},
]

def download_track(query: str, output_dir: Path) -> dict | None:
    output_dir.mkdir(parents=True, exist_ok=True)
    cmd = [
        YT_DLP,
        f"ytsearch1:{query}",
        "--extract-audio",
        "--audio-format", "mp3",
        "--audio-quality", "192K",
        "--output", str(output_dir / "%(id)s.%(ext)s"),
        "--no-playlist",
        "--no-warnings",
        "--socket-timeout", "30",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            return None
        for mp3 in output_dir.glob("*.mp3"):
            return {"track_id": mp3.stem, "file": mp3.name}
    except (subprocess.TimeoutExpired, Exception):
        pass
    return None

def main() -> int:
    existing = {f.stem for f in GAME_DIR.glob("*.mp3")}
    print(f"=== Downloading Game Soundtracks ===")
    print(f"Already have: {len(existing)} tracks")
    print(f"Target: {len(GAME_TARGETS)} tracks\n")

    new_tracks = []
    for i, t in enumerate(GAME_TARGETS):
        game = t["game"]
        track = t["track"]
        q = t["q"]
        print(f"[{i+1}/{len(GAME_TARGETS)}] {game} — {track}")

        result = download_track(q, GAME_DIR)
        if result:
            new_tracks.append({
                "track_id": result["track_id"],
                "game": game,
                "title": track,
                "file": result["file"],
                "mood": "game",
            })
            print(f"  OK: {result['file']}")
        else:
            print(f"  FAILED")
        time.sleep(0.5)

    # Save catalog
    catalog = {"game": []}
    for mp3 in sorted(GAME_DIR.glob("*.mp3")):
        entry = next((t for t in new_tracks if t["track_id"] == mp3.stem), None)
        catalog["game"].append({
            "track_id": mp3.stem,
            "game": entry["game"] if entry else "Unknown",
            "title": entry["title"] if entry else mp3.stem,
            "file": mp3.name,
            "mood": "game",
        })

    CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_PATH.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")

    total = len(list(GAME_DIR.glob("*.mp3")))
    print(f"\n=== DONE: {total} game tracks on disk ===")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
