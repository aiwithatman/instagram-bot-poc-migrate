"""Download REAL anime OSTs for Division 2 cards.
Searches YouTube for specific Bleach/Naruto/One Piece soundtracks.
"""
from __future__ import annotations
import json, subprocess, sys, time
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
ROOT = Path(__file__).resolve().parents[1]
YT_DLP = str(ROOT / ".venv" / "Scripts" / "yt-dlp.exe")
OST_DIR = ROOT / "assets" / "music" / "anime_ost"
CATALOG_PATH = ROOT / "assets" / "music" / "anime_ost_catalog.json"

# Real OST tracks — specific searches for actual anime soundtracks
OST_TARGETS = [
    # ── BLEACH ──
    {"anime": "Bleach", "track": "Number One", "q": "Bleach OST Number One instrumental Hiroki Shibasaki"},
    {"anime": "Bleach", "track": "On the Precipice of Defeat", "q": "Bleach OST On the Precipice of Defeat instrumental"},
    {"anime": "Bleach", "track": "Low of Solitariness", "q": "Bleach OST Low of Solitariness instrumental"},
    {"anime": "Bleach", "track": "Nothing Can Be Explained", "q": "Bleach OST Nothing Can Be Explained instrumental"},
    {"anime": "Bleach", "track": "Invasion", "q": "Bleach OST Invasion instrumental shiro sagisu"},
    {"anime": "Bleach", "track": "Clavar La Espada", "q": "Bleach OST Clavar La Espada instrumental"},
    {"anime": "Bleach", "track": "Battle Theme", "q": "Bleach OST battle theme instrumental shiro sagisu"},
    {"anime": "Bleach", "track": "Seni no Kaze", "q": "Bleach TYBW OST Seni no Kaze instrumental"},
    {"anime": "Bleach", "track": "Soundscape from the South", "q": "Bleach TYBW OST soundscape from the south"},
    {"anime": "Bleach", "track": "The Dark Edge", "q": "Bleach OST The Dark Edge instrumental"},
    {"anime": "Bleach", "track": "Chokkaku", "q": "Bleach OST Chokkaku instrumental shiro sagisu"},
    {"anime": "Bleach", "track": "Treachery", "q": "Bleach OST Treachery instrumental"},
    {"anime": "Bleach", "track": "Number One (Vault Candidate Mix)", "q": "Bleach OST Number One Vault Candidate Mix"},
    {"anime": "Bleach", "track": "Steal the Soul", "q": "Bleach OST Steal the Soul instrumental"},
    {"anime": "Bleach", "track": "Raw Breath of Death", "q": "Bleach OST Raw Breath of Death instrumental"},
    # ── NARUTO ──
    {"anime": "Naruto", "track": "The Fighting Dreamers", "q": "Naruto OST The Fighting Dreamers instrumental"},
    {"anime": "Naruto", "track": "Sadness and Sorrow", "q": "Naruto OST Sadness and Sorrow piano instrumental"},
    {"anime": "Naruto", "track": "Samidare", "q": "Naruto Shippuden OST Samidare instrumental"},
    {"anime": "Naruto", "track": "Strong and Strike", "q": "Naruto OST Strong and Strike instrumental"},
    {"anime": "Naruto", "track": "Theme of Naruto Uzumaki", "q": "Naruto OST Theme of Naruto Uzumaki instrumental"},
    {"anime": "Naruto", "track": "Raising Fighting Spirit", "q": "Naruto OST Raising Fighting Spirit instrumental"},
    {"anime": "Naruto", "track": "Hyouhaku", "q": "Naruto Shippuden OST Hyouhaku instrumental"},
    {"anime": "Naruto", "track": "Kokuten", "q": "Naruto Shippuden OST Kokuten instrumental"},
    {"anime": "Naruto", "track": "My Name", "q": "Naruto Shippuden OST My Name instrumental"},
    {"anime": "Naruto", "track": "Wind", "q": "Naruto Shippuden OST Wind instrumental Akeboshi"},
    {"anime": "Naruto", "track": "Madata Tsurugi", "q": "Naruto Shippuden OST Madata Tsurugi instrumental"},
    {"anime": "Naruto", "track": "Shippu", "q": "Naruto Shippuden OST Shippu instrumental"},
    {"anime": "Naruto", "track": "Chunin Exam Theme", "q": "Naruto OST Chunin Exam theme instrumental"},
    {"anime": "Naruto", "track": "Akatsuki Theme", "q": "Naruto Shippuden OST Akatsuki theme instrumental"},
    # ── ONE PIECE ──
    {"anime": "One Piece", "track": "We Are!", "q": "One Piece OST We Are instrumental"},
    {"anime": "One Piece", "track": "Overtaken", "q": "One Piece OST Overtaken instrumental"},
    {"anime": "One Piece", "track": "The Very Very Very Strongest", "q": "One Piece OST The Very Very Very Strongest instrumental"},
    {"anime": "One Piece", "track": "Bon Kana", "q": "One Piece OST Bon Kana instrumental"},
    {"anime": "One Piece", "track": "Attached", "q": "One Piece OST Attached instrumental"},
    {"anime": "One Piece", "track": "New World", "q": "One Piece OST New World theme instrumental"},
    {"anime": "One Piece", "track": "Luffy's Moukou", "q": "One Piece OST Luffys Moukou instrumental"},
    {"anime": "One Piece", "track": "The Very Very Very Strongest (Film Red)", "q": "One Piece Film Red OST instrumentals"},
    {"anime": "One Piece", "track": "Hope", "q": "One Piece Film Z OST Hope instrumental"},
    {"anime": "One Piece", "track": "Pirate Alliance", "q": "One Piece OST Pirate Alliance theme instrumental"},
    {"anime": "One Piece", "track": "Going to be King", "q": "One Piece OST Going to be King instrumental"},
    {"anime": "One Piece", "track": "Zo Zo Zo", "q": "One Piece OST Zo Zo Zo instrumental"},
]

def download_track(query: str, output_dir: Path, max_results: int = 1) -> dict | None:
    output_dir.mkdir(parents=True, exist_ok=True)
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
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        if result.returncode != 0:
            return None
        # Find newly downloaded file
        for mp3 in output_dir.glob("*.mp3"):
            return {"track_id": mp3.stem, "file": mp3.name}
    except (subprocess.TimeoutExpired, Exception):
        return None
    return None

def main() -> int:
    print(f"=== Downloading Real Anime OSTs ===")
    print(f"Target: {len(OST_TARGETS)} tracks")
    print(f"Output: {OST_DIR}\n")

    # Load existing to avoid re-download
    existing = {f.stem for f in OST_DIR.glob("*.mp3")}
    print(f"Already have: {len(existing)} tracks\n")

    new_tracks = []
    for i, t in enumerate(OST_TARGETS):
        anime = t["anime"]
        track = t["track"]
        q = t["q"]
        print(f"[{i+1}/{len(OST_TARGETS)}] {anime} — {track}")

        if any(tid in existing for tid in [track.lower().replace(" ", "_")]):
            print(f"  (skipped — already exists)")
            continue

        result = download_track(q, OST_DIR)
        if result:
            new_tracks.append({
                "track_id": result["track_id"],
                "anime": anime,
                "title": track,
                "file": result["file"],
                "mood": "anime_ost",
            })
            print(f"  OK: {result['file']}")
            existing.add(result["track_id"])
        else:
            print(f"  FAILED — skipping")
        
        time.sleep(0.5)  # Rate limit

    # Rebuild catalog
    catalog = {"anime_ost": [], "phonk": []}

    # Load existing phonk catalog if exists
    if CATALOG_PATH.exists():
        try:
            old = json.loads(CATALOG_PATH.read_text(encoding="utf-8"))
            catalog["phonk"] = old.get("phonk", [])
        except Exception:
            pass

    # Add all tracks on disk
    for mp3 in sorted(OST_DIR.glob("*.mp3")):
        tid = mp3.stem
        # Check if already in new_tracks
        existing_entry = next((t for t in new_tracks if t["track_id"] == tid), None)
        if existing_entry:
            catalog["anime_ost"].append({
                "track_id": tid,
                "anime": existing_entry["anime"],
                "title": existing_entry["title"],
                "file": mp3.name,
                "mood": "anime_ost",
            })
        else:
            # Pre-existing track
            anime = "Unknown"
            for t in OST_TARGETS:
                if t["track"].lower().replace(" ", "_") == tid:
                    anime = t["anime"]
                    break
            catalog["anime_ost"].append({
                "track_id": tid,
                "anime": anime,
                "title": tid,
                "file": mp3.name,
                "mood": "anime_ost",
            })

    CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    CATALOG_PATH.write_text(json.dumps(catalog, indent=2, ensure_ascii=False), encoding="utf-8")

    total = len(catalog["anime_ost"])
    print(f"\n=== DONE: {total} OST tracks in catalog ({len(new_tracks)} new) ===")
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
