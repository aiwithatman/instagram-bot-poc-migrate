"""Fetch and organize anime scene packs from the web into B-Roll folders.

Sources supported:
  - SceneVault (talkiegen.me/anime-scenepacks/) — Mega.nz links
  - Anime Twixtor sites — direct download links
  - 411 Scenepacks (scenepacks.com) — requires account

Usage:
    python scripts/fetch_scenepack.py --anime "Jujutsu Kaisen" --category fights
    python scripts/fetch_scenepack.py --list-sources
    python scripts/fetch_scenepack.py --download-mega <mega_url> --target fights
"""
from __future__ import annotations

import argparse
import json
import logging
import re
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import urlparse

logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
log = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
BROLL_ROOT = ROOT / "data" / "broll"

# Category folders mirror the existing B-Roll system
CATEGORY_FOLDERS = {
    "fights": BROLL_ROOT / "fights",
    "swordsmen": BROLL_ROOT / "swordsmen",
    "power_ups": BROLL_ROOT / "power_ups",
    "sad_moments": BROLL_ROOT / "sad_moments",
    "heavy_flex": BROLL_ROOT / "heavy_flex",
    "reveals": BROLL_ROOT / "reveals",
    "comedy": BROLL_ROOT / "comedy",
}

SCENEVAULT_BASE = "https://talkiegen.me/anime-scenepacks/"


def _ensure_folders():
    for folder in CATEGORY_FOLDERS.values():
        folder.mkdir(parents=True, exist_ok=True)
    log.info("B-Roll folders ready (%d categories)", len(CATEGORY_FOLDERS))


def _check_dependencies():
    """Ensure required tools are installed."""
    try:
        subprocess.run(["mega-get", "--version"], capture_output=True, timeout=10)
        return True
    except FileNotFoundError:
        log.warning("mega-get (MEGAcmd) not found. Trying pip: megatools...")
        try:
            subprocess.run(["megatools", "--version"], capture_output=True, timeout=10)
            return True
        except FileNotFoundError:
            log.warning("No Mega CLI tool found. Install MEGAcmd or megatools for Mega downloads.")
            log.warning("  MEGAcmd: https://mega.nz/cmd")
            log.warning("  megatools: pip install megatools  (then use megadl)")
            return False


def download_mega(mega_url: str, target_dir: Path) -> list[Path]:
    """Download from a Mega.nz link using mega.py library."""
    target_dir.mkdir(parents=True, exist_ok=True)
    downloaded = []
    try:
        from mega import Mega
        mega = Mega()
        m = mega.login()
        log.info("Downloading: %s", mega_url[:60])
        # mega.py download_url returns the downloaded file path(s)
        result = m.download_url(mega_url, str(target_dir))
        if result:
            if isinstance(result, list):
                files = [Path(f) for f in result]
            else:
                files = [Path(result)]
            for f in files:
                if f.is_file() and f.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm", ".avi"):
                    downloaded.append(f)
            log.info("Downloaded %d file(s) via mega.py", len(downloaded))
            if downloaded:
                return downloaded
    except Exception as e:
        log.warning("mega.py failed: %s", e)

    # If it's a zip/archive, extract it
    for f in list(target_dir.iterdir()):
        if f.suffix.lower() == ".zip":
            import zipfile
            log.info("Extracting: %s", f.name)
            with zipfile.ZipFile(f, "r") as zf:
                zf.extractall(target_dir)
            f.unlink()
            log.info("Extracted to %s", target_dir)

    # Collect all video files
    for f in target_dir.rglob("*"):
        if f.is_file() and f.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm", ".avi"):
            if f not in downloaded:
                downloaded.append(f)
    if downloaded:
        log.info("Total: %d video files", len(downloaded))
        return downloaded

    log.error("Could not download Mega link via mega.py.")
    return downloaded


def download_gdrive(url: str, target_dir: Path) -> list[Path]:
    """Download from Google Drive (file or folder)."""
    target_dir.mkdir(parents=True, exist_ok=True)
    try:
        import gdown
        # gdown handles both file and folder URLs
        log.info("GDrive: %s", url[:80])
        output = gdown.download_folder(url, output=str(target_dir), quiet=False) if "folder" in url else gdown.download(url, output=str(target_dir), quiet=False)
        downloaded = []
        if output:
            files = [output] if isinstance(output, str) else output
            for f in files:
                p = Path(f)
                if p.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm", ".avi"):
                    downloaded.append(p)
            log.info("GDrive: downloaded %d video file(s)", len(downloaded))
        return downloaded
    except ImportError:
        log.warning("gdown not installed. Run: pip install gdown")
        return []
    except Exception as e:
        log.warning("GDrive download failed: %s", e)
        return []


def split_compilation_video(video_path: Path, target_dir: Path, min_scene_s: float = 2.0) -> list[Path]:
    """Split a compilation video into individual clips using FFmpeg scene detection.

    Uses ffmpeg's 'select' filter with scene detection to find scene cuts,
    then extracts each scene as a separate clip.
    """
    log.info("Splitting: %s", video_path.name)

    # Get total duration first
    dur_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)]
    dur_result = subprocess.run(dur_cmd, capture_output=True, text=True, timeout=30)
    total_dur = float(dur_result.stdout.strip())

    # Use ffmpeg scene detection via metadata output
    # The 'scene' filter outputs frame metadata when scene changes above threshold
    import re as _re
    cmd = [
        "ffmpeg", "-i", str(video_path),
        "-filter:v", "select='gt(scene,0.3)',showinfo",
        "-f", "null", "-",
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=300)
        # Parse pts_time from showinfo output
        timestamps = []
        for line in result.stderr.split("\n"):
            m = _re.search(r"pts_time:([\d.]+)", line)
            if m:
                ts = float(m.group(1))
                if ts > 0.5:  # Skip first frame
                    timestamps.append(ts)
    except Exception as e:
        log.warning("Scene detection failed: %s", e)
        return [video_path]

    # Step 2: Split at each timestamp
    # Build a segment list from timestamps
    # Get total duration first
    dur_cmd = ["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=noprint_wrappers=1:nokey=1", str(video_path)]
    dur_result = subprocess.run(dur_cmd, capture_output=True, text=True, timeout=30)
    total_dur = float(dur_result.stdout.strip())

    splits = []
    prev = 0.0
    for t in timestamps:
        if t - prev >= min_scene_s:
            splits.append((prev, t))
        prev = t
    if total_dur - prev >= min_scene_s:
        splits.append((prev, total_dur))

    base_name = video_path.stem[:20]
    extracted = []
    for i, (start, end) in enumerate(splits):
        out_name = f"{base_name}_scene{i + 1:03d}.mp4"
        out_path = target_dir / out_name
        cmd = [
            "ffmpeg", "-y", "-ss", str(start),
            "-i", str(video_path),
            "-t", str(end - start),
            "-c", "copy", "-map", "0:v:0",
            "-an",
            str(out_path),
        ]
        subprocess.run(cmd, capture_output=True, timeout=120)
        if out_path.exists():
            if out_path.stat().st_size > 500 * 1024:
                extracted.append(out_path)
                log.debug("  Scene %d: %.1fs-%.1fs -> %s (%.1fMB)", i + 1, start, end, out_name, out_path.stat().st_size / 1_048_576)
            else:
                out_path.unlink()

    log.info("Split into %d clips", len(extracted))
    return extracted if extracted else [video_path]


def download_direct(url: str, target_dir: Path, split: bool = False) -> list[Path]:
    """Download from a direct HTTP/HTTPS link.
    If split=True and file is a compilation, auto-split with ffmpeg scene detection.
    """
    target_dir.mkdir(parents=True, exist_ok=True)
    result = []
    try:
        import requests
        filename = url.split("/")[-1].split("?")[0] or "clip.mp4"
        if "." not in filename:
            filename += ".mp4"
        out_path = target_dir / filename
        log.info("Downloading: %s", url[:80])
        resp = requests.get(url, stream=True, timeout=120)
        resp.raise_for_status()
        total = int(resp.headers.get("content-length", 0))
        downloaded = 0
        with open(out_path, "wb") as f:
            for chunk in resp.iter_content(chunk_size=8192):
                f.write(chunk)
                downloaded += len(chunk)
                if total:
                    pct = downloaded / total * 100
                    print(f"\r  Progress: {pct:.0f}% ({downloaded//1024//1024}MB/{total//1024//1024}MB)", end="")
        print()
        file_size_mb = out_path.stat().st_size / 1_048_576
        log.info("Saved: %s (%.1f MB)", out_path.name, file_size_mb)

        # If it's a large compilation, auto-split
        if split and file_size_mb > 50:
            log.info("Large file (%.1fMB) — auto-splitting with scene detection", file_size_mb)
            clips = split_compilation_video(out_path, target_dir)
            out_path.unlink()  # Remove original compilation
            result = clips
        else:
            result = [out_path] if out_path.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm") else []
    except Exception as e:
        log.error("Direct download failed: %s", e)
    return result


def scrape_scenevault(anime_query: str) -> list[dict]:
    """Scrape SceneVault for scene pack links matching anime_query."""
    import requests
    from html.parser import HTMLParser

    class LinkFinder(HTMLParser):
        def __init__(self):
            super().__init__()
            self.links = []
            self.in_btn = False

        def handle_starttag(self, tag, attrs):
            attrs_dict = dict(attrs)
            if tag == "a" and "btn-dl" in attrs_dict.get("class", ""):
                href = attrs_dict.get("href", "")
                if href and "mega.nz" in href:
                    self.links.append(href)

    try:
        search_url = f"{SCENEVAULT_BASE}?q={anime_query.replace(' ', '+')}"
        log.info("Searching SceneVault: %s", search_url)
        resp = requests.get(search_url, timeout=30)
        if resp.status_code != 200:
            log.warning("SceneVault returned status %d", resp.status_code)
            return []

        finder = LinkFinder()
        finder.feed(resp.text)
        log.info("Found %d Mega links on SceneVault", len(finder.links))
        return [{"source": "scenevault", "url": url} for url in finder.links]
    except Exception as e:
        log.warning("SceneVault scrape failed: %s", e)
        return []


def search_youtube_scenepack(anime: str, character: str = "") -> list[dict]:
    """Search YouTube for 'anime twixtor scene pack' type videos."""
    query = f"{anime} {character} twixtor scene pack 4k".strip()
    try:
        from yt_dlp import YoutubeDL
        opts = {
            "quiet": True,
            "extract_flat": "in_playlist",
            "default_search": "ytsearch10",
        }
        with YoutubeDL(opts) as ydl:
            info = ydl.extract_info(f"ytsearch10:{query}", download=False)
            entries = info.get("entries", [])
            results = []
            for e in entries:
                url = f"https://youtube.com/watch?v={e['id']}"
                results.append({
                    "source": "youtube",
                    "url": url,
                    "title": e.get("title", ""),
                    "duration": e.get("duration", 0),
                })
            log.info("YouTube: %d results for '%s'", len(results), query)
            return results
    except Exception as e:
        log.warning("YouTube search failed: %s", e)
        return []


def _extract_gdrive_from_post(post_url: str) -> str | None:
    """Visit a moviestwixtor post page and extract the Google Drive DRIVE button link."""
    import requests
    from html.parser import HTMLParser

    class DriveButtonFinder(HTMLParser):
        def __init__(self):
            super().__init__()
            self._in_button = False
            self._button_depth = 0
            self.gdrive_url = None

        def handle_starttag(self, tag, attrs):
            attrs_dict = dict(attrs)
            if tag == "div" and "wp-block-button" in attrs_dict.get("class", ""):
                self._in_button = True
                self._button_depth = 1
            if self._in_button and tag == "a":
                href = attrs_dict.get("href", "")
                if "drive.google.com" in href:
                    self.gdrive_url = href.split("?")[0]
            if self._in_button:
                self._button_depth += 1

        def handle_endtag(self, tag):
            if self._in_button:
                self._button_depth -= 1
                if self._button_depth <= 0:
                    self._in_button = False

    try:
        resp = requests.get(post_url, timeout=20, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        if resp.status_code != 200:
            return None
        finder = DriveButtonFinder()
        finder.feed(resp.text)
        return finder.gdrive_url
    except Exception:
        return None


def _extract_post_urls_from_search(search_url: str) -> list[str]:
    """Extract individual post URLs from a moviestwixtor search results page."""
    import requests
    from html.parser import HTMLParser
    from urllib.parse import urljoin

    class PostLinkFinder(HTMLParser):
        def __init__(self):
            super().__init__()
            self.urls = set()
            self._in_article = False
            self._article_depth = 0

        def handle_starttag(self, tag, attrs):
            attrs_dict = dict(attrs)
            if tag == "article":
                self._in_article = True
                self._article_depth = 1
            if self._in_article and tag == "a":
                href = attrs_dict.get("href", "")
                if href and "moviestwixtor.com" in href and "/?s=" not in href:
                    self.urls.add(href)
            if self._in_article:
                self._article_depth += 1

        def handle_endtag(self, tag):
            if self._in_article:
                self._article_depth -= 1
                if self._article_depth <= 0:
                    self._in_article = False

    try:
        resp = requests.get(search_url, timeout=20, headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
        })
        if resp.status_code != 200:
            return []
        finder = PostLinkFinder()
        finder.feed(resp.text)
        return list(finder.urls)
    except Exception:
        return []


def fetch_from_animetwixtor(anime: str) -> list[dict]:
    """Check anime twixtor aggregation sites.
    Scrapes moviestwixtor.com search results, then extracts Google Drive links from post pages.
    """
    sites = [
        f"https://moviestwixtor.com/?s={anime.replace(' ', '+')}",
    ]

    results = []
    for search_url in sites:
        post_urls = _extract_post_urls_from_search(search_url)
        log.info("moviestwixtor: %d post(s) found for '%s'", len(post_urls), anime)
        for post_url in post_urls:
            gdrive = _extract_gdrive_from_post(post_url)
            if gdrive:
                results.append({"source": "moviestwixtor", "url": gdrive, "post_url": post_url})
                log.info("  Found GDrive link: %s", gdrive[:60])

    if not results:
        # Fallback: try the old direct-link approach on other sites
        fallback_sites = [
            f"https://www.animeworldtwixtor.com/?s={anime.replace(' ', '+')}",
            f"https://animetwixtor.com/?s={anime.replace(' ', '+')}",
        ]
        import requests
        from html.parser import HTMLParser

        class FallbackLinkFinder(HTMLParser):
            def __init__(self):
                super().__init__()
                self.links = []

            def handle_starttag(self, tag, attrs):
                attrs_dict = dict(attrs)
                if tag == "a":
                    href = attrs_dict.get("href", "")
                    if any(ext in href.lower() for ext in [".mp4", ".mkv", ".webm",
                             "mega.nz", "drive.google.com", "download"]):
                        self.links.append(href)

        for site_url in fallback_sites:
            try:
                resp = requests.get(site_url, timeout=20, headers={
                    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
                })
                if resp.status_code != 200:
                    continue
                finder = FallbackLinkFinder()
                finder.feed(resp.text)
                for link in finder.links:
                    results.append({"source": site_url.split("/")[2], "url": link})
            except Exception:
                continue

    log.info("Twixtor sites: %d links found", len(results))
    return results


def main() -> int:
    parser = argparse.ArgumentParser(description="Fetch anime scene packs into B-Roll folders")
    parser.add_argument("--anime", help="Anime name to search for")
    parser.add_argument("--character", default="", help="Character name filter")
    parser.add_argument("--category", default="fights",
                        choices=list(CATEGORY_FOLDERS.keys()),
                        help="B-Roll category folder to place clips into")
    parser.add_argument("--download-mega", help="Direct Mega.nz URL to download")
    parser.add_argument("--download-url", help="Direct HTTP URL to download")
    parser.add_argument("--download-gdrive", help="Google Drive URL to download")
    parser.add_argument("--split", action="store_true", help="Auto-split compilation videos with ffmpeg scene detection")
    parser.add_argument("--list-sources", action="store_true", help="List available sources")
    parser.add_argument("--dry-run", action="store_true", help="Show what would be downloaded")
    args = parser.parse_args()

    _ensure_folders()

    if args.list_sources:
        print("Scene pack sources:")
        print("  1. SceneVault (talkiegen.me) — Mega.nz links, free, no signup")
        print("  2. MoviesTwixtor (moviestwixtor.com) — Google Drive links for individual anime/character packs")
        print("  3. 411 Scenepacks (scenepacks.com) — requires account (not automated)")
        print("  4. YouTube — searches for 'twixtor scene pack 4k' videos")
        print("\nB-Roll folders:")
        for cat, path in CATEGORY_FOLDERS.items():
            existing = len(list(path.glob("*.mp4")))
            print(f"  {cat:15s} -> {path.name}/ ({existing} clips)")
        return 0

    if args.download_mega:
        target = CATEGORY_FOLDERS.get(args.category, BROLL_ROOT / args.category)
        files = download_mega(args.download_mega, target)
        print(f"Downloaded {len(files)} file(s) to {target}")
        return 0

    if args.download_gdrive:
        target = CATEGORY_FOLDERS.get(args.category, BROLL_ROOT / args.category)
        files = download_gdrive(args.download_gdrive, target)
        print(f"Downloaded {len(files)} file(s) to {target}")
        return 0

    if args.download_url:
        target = CATEGORY_FOLDERS.get(args.category, BROLL_ROOT / args.category)
        files = download_direct(args.download_url, target, split=args.split)
        print(f"Downloaded {len(files)} file(s) to {target}")
        return 0

    if not args.anime:
        parser.print_help()
        return 1

    target = CATEGORY_FOLDERS.get(args.category, BROLL_ROOT / args.category)

    # Gather links from all sources
    all_links: list[dict] = []

    log.info("Searching for '%s' scene packs...", args.anime)
    all_links.extend(scrape_scenevault(args.anime + " " + args.character))
    all_links.extend(fetch_from_animetwixtor(args.anime + " " + args.character))
    all_links.extend(search_youtube_scenepack(args.anime, args.character))

    # Deduplicate
    seen_urls: set[str] = set()
    unique_links = []
    for link in all_links:
        if link["url"] not in seen_urls:
            seen_urls.add(link["url"])
            unique_links.append(link)

    if not unique_links:
        log.warning("No scene packs found for '%s'. Try a different search.", args.anime)
        return 1

    print(f"\nFound {len(unique_links)} scene pack link(s):")
    for i, link in enumerate(unique_links, 1):
        print(f"  [{i}] [{link['source']}] {link['url'][:90]}")

    if args.dry_run:
        return 0

    print(f"\nDownloading to: {target}")
    downloaded = 0
    for link in unique_links:
        url = link["url"]
        if "mega.nz" in url:
            files = download_mega(url, target)
            downloaded += len(files)
        elif "drive.google.com" in url:
            files = download_gdrive(url, target)
            downloaded += len(files)
        elif url.startswith("http") and any(ext in url for ext in [".mp4", ".mkv", ".webm"]):
            files = download_direct(url, target, split=args.split)
            downloaded += len(files)
        elif "youtube.com" in url or "youtu.be" in url:
            log.info("YouTube link: %s — use yt-dlp to download manually", url)

    print(f"\nDownloaded {downloaded} clip(s) to {target}")
    print(f"Total clips in '{args.category}': {len(list(target.glob('*.mp4')))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
