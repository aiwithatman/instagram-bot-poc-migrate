"""Generate a news-card reel and publish as Instagram Reel."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.client import InstagramAPIError, InstagramPublisher  # noqa: E402
from src.config import Settings  # noqa: E402
from src.content.anilist import fetch_anime_art, fetch_character_art  # noqa: E402
from src.content.image_gen import anime_news_card_pro, anime_news_text_card, spoiler_news_card  # noqa: E402
from src.content.post_analyzer import analyze_post, format_analysis  # noqa: E402
from src.content.rss import NewsItem, fetch_latest_news  # noqa: E402
from src.content.anilist_broll import gather_anime_broll  # noqa: E402
from src.content.video_gen import (  # noqa: E402
    image_to_reel_mp4,
    ken_burns_broll_bytes,
    stock_and_card_to_reel_mp4,
)
from src.media.music_credits import append_music_credit  # noqa: E402
from src.media.stock_video import (  # noqa: E402
    PRESET_VIDEO_QUERIES,
    StockVideoError,
    fetch_stock_video,
    video_query_for_title,
)
from src.content.writer import caption_from_template  # noqa: E402
from src.media.hero_image import fetch_hero_for_title  # noqa: E402
from src.media.music import PRESET_MUSIC_QUERIES, MusicError, fetch_reel_music  # noqa: E402
from src.media.tts import TTSError, generate_tts, mix_tts_with_music, script_from_preset, script_from_item  # noqa: E402
from src.media.video_hosting import VideoHostingError, host_video_public  # noqa: E402
from src.publish_pipeline import (  # noqa: E402
    DuplicateBlockedError,
    PublishMeta,
    SpoilerBlockedError,
    publish_with_guards,
)

# ── IG Audio helper ──────────────────────────────────────────────


def search_ig_audio(query: str, *, access_token: str, ig_user_id: str) -> dict | None:
    """Search Instagram Audio API and return the first matching track."""
    import requests

    r = requests.get(
        f"https://graph.facebook.com/v22.0/ig_audio",
        params={
            "audio_type": "music",
            "user_id": ig_user_id,
            "search_query": query,
            "access_token": access_token,
        },
        timeout=30,
    )
    data = r.json()
    audios = data.get("audio", [])
    if not audios:
        return None
    track = audios[0]
    print(f"IG Audio: {track['title']} (ID: {track['audio_id']})")
    return track


# Preset featured reels
PRESETS: dict[str, dict] = {
    "kaiju": {
        "title": "KAIJU NO. 8 — Why Everyone's Watching",
        "summary": "Monster #8 changed the shonen game. Here's why Kaiju No. 8 is trending harder than ever in 2026.",
        "caption": """🦖 KAIJU NO. 8 — 60 Second Breakdown

Kafka's transformation, Defense Force battles, and why this anime is blowing up right now.

Save this reel if you're catching up! 👇

#kaijuno8 #anime #reels #animenews #animeindia #animecommunity

— Anime News Daily""",
        "search": "Kaiju No. 8",
    },
    "big3": {
        "title": "THE BIG 3 — Still Running Anime",
        "summary": "One Piece. Naruto. Bleach. Three legends that still dominate every anime conversation worldwide.",
        "caption": """👑 THE BIG 3 — Quick History

Luffy. Naruto. Ichigo. The holy trinity that shaped shonen forever.

Who's your #1? Comment below 👇

#onepiece #naruto #bleach #big3 #anime #reels #animeindia

— Anime News Daily""",
        "search": "One Piece",
    },
    "frieren": {
        "title": "FRIEREN — BEYOND JOURNEY'S END",
        "summary": "The elf mage who outlived her heroes. Quiet, emotional, legendary — Frieren proved fantasy anime can make the entire internet cry.",
        "caption": """✨ FRIEREN — 60 Second Breakdown

Not every anime needs loud battles. Frieren's story about time, memory, and what we leave behind hit different.

Did you cry during Frieren? Be honest 😭👇

#frieren #sousounofrieren #anime #reels #fantasy #animeindia #animecommunity

— Anime News Daily""",
        "search": "Frieren: Beyond Journey's End",
    },
    "elbaph": {
        "type": "spoiler",
        "title": "Elbaph Arc — Giant Kingdom Secrets",
        "summary": "Rare manga spoiler: the Elbaph arc reveals why the giants' homeland is the key to Laugh Tale — connections to Nika, the World Government, and Shanks that most fans haven't pieced together yet.",
        "caption": """SPOILER ALERT — ONE PIECE MANGA

🏴‍☠️ RARE DEEP LORE: Elbaph Arc

Chapter spoilers reveal a major twist about the giant kingdom — Elbaph arc secrets tied to Joy Boy and the Void Century that most Big 3 pages never cover.

Do NOT read if you're not caught up past Egghead!

What's your Elbaph theory? 👇

#onepiece #onepiecespoilers #elbaph #manga #spoiler #reels #animeindia

— Anime News Daily""",
        "hero": "anime:One Piece",
        "force_spoilers": True,
    },
    "brook": {
        "type": "spoiler",
        "title": "Brook's Past — The Rumbar Truth",
        "summary": "Rare spoiler deep-dive: Brook's flashback reveals what really happened to the Rumbar Pirates before Laboon — the tragedy that hits different on re-read.",
        "caption": """SPOILER ALERT — ONE PIECE LORE

🎻 RARE DEEP DIVE: Brook's Past

The Rumbar Pirates tragedy — chapter spoilers show what really happened before Laboon. First-time readers scroll past!

Did Brook's backstory break you? 🎻👇

#onepiece #brook #laboon #onepiecespoilers #reels #animeindia #manga

— Anime News Daily""",
        "hero": "character:Brook",
        "music_query": "cello violin sad emotional orchestra live",
        "force_spoilers": True,
    },
    "jjk": {
        "title": "JUJUTSU KAISEN — Why It's Still #1",
        "summary": "Domain expansions, cursed energy, and Gojo vs Sukuna debates — JJK owns every anime timeline in 2026.",
        "caption": """⚡ JUJUTSU KAISEN — 60 Second Hype

Domain expansions. Cursed energy. Pure chaos every episode.

Gojo or Sukuna — who's winning the fandom war? 👇

#jjk #jujutsukaisen #gojo #sukuna #anime #reels #animeindia #shonen

— Anime News Daily""",
        "search": "Jujutsu Kaisen",
        "music_query": "epic rock drums live band concert",
    },
    "dandadan": {
        "title": "DANDADAN — Breakout Anime of 2026",
        "summary": "Aliens, ghosts, and pure chaos — Dandadan is the breakout hit fans can't stop recommending.",
        "caption": """👽 DANDADAN — Why Everyone's Obsessed

Aliens. Ghosts. Zero chill. Dandadan went from sleeper hit to timeline domination overnight.

Team Momo or Team Okarun? 👇

#dandadan #anime #reels #trendinganime #animeindia #animecommunity

— Anime News Daily""",
        "search": "Dandadan",
        "music_query": "energetic rock band live concert hype",
    },
    "god_of_war_laufey": {
        "title": "GOD OF WAR — Laufey's Legacy",
        "summary": (
            "Faye — Laufey the Just — shaped all of Ragnarök before Kratos and Atreus ever left home. "
            "Her ashes, her secrets, and the path she carved through Norse prophecy remain the emotional core of God of War."
        ),
        "caption": """🪓 GOD OF WAR — Laufey in 60 Seconds

The warrior who chose peace. The mother who mapped Ragnarök. Faye's legacy runs through every step Kratos and Atreus take.

Save this if God of War still owns your heart 👇

#godofwar #gow #laufey #kratos #atreus #gaming #reels #gamingindia #ps5 #norse

— Anime News Daily""",
        "search": "God of War Ragnarok",
        "video_query": "god of war norse warrior snow axe cinematic",
        "music_query": "epic nordic orchestra drums cinematic live",
    },
    "dbz": {
        "title": "DRAGON BALL DAIMA — Goku Returns Mini",
        "summary": "Akira Toriyama final Dragon Ball story is here. Daima turns Goku into a kid again with all-new transformations, demon realm lore, and the deepest world-building since the original series.",
        "caption": """🐉 DRAGON BALL DAIMA — 60 Second Hype
Goku's back, smaller but deadlier. Toriyama's final gift to the fandom is packed with demon realm secrets, SSJ4-level surprises, and fights that honor the Z legacy.
Dragon Ball is NOT over. It never will be.
#dragonball #daima #dragonballdaima #goku #anime #reels #dbz #animeindia #toriyama
— Anime News Daily""",
        "search": "Dragon Ball Daima",
        "video_query": "dragon ball z fight energy aura cinematic epic",
        "music_query": "epic rock orchestra hype drums live concert",
    },
    "mha": {
        "title": "MY HERO ACADEMIA — Why It's Still the Peak",
        "summary": "Deku's journey from quirkless dreamer to the world's greatest hero changed shonen forever. MHA's final arc proves why this series still dominates anime in 2026.",
        "caption": """💥 MY HERO ACADEMIA — 60 Second Breakdown
Deku. Bakugo. Todoroki. The war arc. Plus Ultra isn't just a catchphrase — it's the soul of shonen.
All Might's legacy, Class 1-A's growth, and a finale that made the entire fandom emotional.
Plus Ultra forever 👊
#myheroacademia #mha #bokunoheroacademia #anime #reels #deku #allmight #animeindia #shonen
— Anime News Daily""",
        "search": "My Hero Academia",
        "video_query": "my hero academia anime superhero fight cinematic",
        "music_query": "epic rock orchestra hype live concert drums",
    },
    "boruto": {
        "title": "BORUTO — Underrated But Actually Good",
        "summary": "Hated by the fandom, ignored by the algorithm — but Boruto's anime delivers solid fights, emotional Naruto legacy moments, and a story that deserves a second look.",
        "caption": """🍥 BORUTO — Give It Another Chance

Everyone trashes Boruto… but the anime hits different when you watch it for what it is — not what Naruto was.

Karma arc. Kawaki. Father-son moments that still go hard.

Is Boruto underrated? Drop your take 👇

#boruto #naruto #borutonarutonextgenerations #anime #reels #underrated #animeindia #shonen

— Anime News Daily""",
        "search": "Boruto",
        "music_query": "epic japanese taiko drums live concert",
    },
    "beastars": {
        "title": "BEASTARS — More Than Just Furries",
        "summary": "A dark world of herbivores and carnivores — Beastars is a masterpiece of tension, identity, and what it means to be a monster in a civilized society.",
        "caption": """🐺 BEASTARS — 60 Second Breakdown
Legosi. Haru. Louis. A high school drama where the stakes are life and death — literally.
The wolf who wants to be tamed, the rabbit who refuses to be prey, and the red deer who'll claw his way to the top.
This is NOT a kids' show. This is psychological thriller wrapped in fur.
Music: Le Zoo — Yurika 🎵
#beastars #anime #reels #seinen #animeindia #animecommunity #beastarslegosi
— Anime News Daily""",
        "search": "Beastars",
        "video_query": "beastars wolf anime forest moonlight cinematic",
        "music_query": "jazz noir orchestral dramatic live",
    },
}


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish Instagram Reel from template card")
    parser.add_argument("--preset", choices=list(PRESETS), help="Use a preset topic")
    parser.add_argument("--rss-index", type=int, help="Use RSS news item")
    parser.add_argument("--duration", type=float, default=6.0, help="Reel length in seconds (3–90)")
    parser.add_argument(
        "--no-video",
        action="store_true",
        help="Static image reel only (no B-roll)",
    )
    parser.add_argument(
        "--video-source",
        choices=["anilist", "stock", "auto"],
        default="anilist",
        help="anilist = official anime art Ken Burns (default); stock = cosplay B-roll; auto = anilist then stock",
    )
    parser.add_argument("--video-query", help="Override stock video search query")
    parser.add_argument(
        "--video-layout",
        choices=["split", "overlay"],
        default="split",
        help="split = B-roll top + card bottom; overlay = full-bleed video + centered card",
    )
    parser.add_argument("--no-music", action="store_true", help="Reel without background audio")
    parser.add_argument(
        "--no-music-credit",
        action="store_true",
        help="Skip Spotify OST credit block in caption",
    )
    parser.add_argument("--music-query", help="Override royalty-free music search query")
    parser.add_argument("--music-file", type=Path, help="Local .mp3/.m4a for background music")
    parser.add_argument("--music-volume", type=float, default=0.45, help="Background music level 0–1")
    parser.add_argument("--ig-music", action="store_true", help="Use Instagram Audio API (licensed music) instead of royalty-free")
    parser.add_argument("--audio-id", help="Instagram audio ID for licensed music (auto-searched if --ig-music without this)")
    parser.add_argument("--audio-offset", type=float, default=0.0, help="Skip N seconds into the audio track (e.g. 30 for chorus)")
    parser.add_argument("--text-only", action="store_true", help="Fullscreen text card (no hero image, bigger text)")
    parser.add_argument("--with-tts", action="store_true", help="Add AI voiceover narration")
    parser.add_argument("--tts-backend", choices=["edge", "gtts", "elevenlabs"], default="edge", help="TTS engine: edge (free, natural), gtts (free, robotic), elevenlabs (paid)")
    parser.add_argument("--tts-voice", default="jenny", help="Voice name (edge: jenny/guy/aria/davis/sonia/ryan; elevenlabs: bella/rachel/antoni/adam/sam)")
    parser.add_argument("--tts-rate", default="+20%", help="Speech rate adjustment, e.g. +20% (faster) or -10% (slower)")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--analyze", action="store_true")
    parser.add_argument("--video-url", help="Skip hosting — use this public MP4 URL")
    parser.add_argument("--force-spoilers", action="store_true")
    parser.add_argument(
        "--force-duplicate",
        action="store_true",
        help="Publish even if duplicate checker finds same topic",
    )
    args = parser.parse_args()

    settings = Settings.from_env(require_meta=not args.dry_run)

    if args.preset:
        p = PRESETS[args.preset]
        item = NewsItem(title=p["title"], summary=p["summary"], link="", published="")
        caption = p["caption"]
        search = p.get("search", p["title"])
        if p.get("force_spoilers"):
            args.force_spoilers = True
    elif args.rss_index is not None:
        item = fetch_latest_news(index=args.rss_index)
        caption = caption_from_template(item, brand=settings.ig_brand_name)
        search = item.title
    else:
        parser.error("Provide --preset or --rss-index")
        return 1

    preset = PRESETS.get(args.preset or "", {})
    hero_bytes: bytes | None = None
    hero_source = "none"
    hero_label = ""

    use_text_only = args.text_only or args.no_video

    if use_text_only:
        args.no_video = True
        image_bytes = anime_news_text_card(
            item,
            brand=settings.ig_brand_name,
            category="REEL",
        )
        hero_source = "none"
        hero_label = ""
    elif preset.get("type") == "spoiler" and preset.get("hero"):
        kind, name = preset["hero"].split(":", 1)
        try:
            if kind == "character":
                art = fetch_character_art(name)
            else:
                art = fetch_anime_art(name, prefer_banner=True)
            if art:
                hero_bytes = art.image_bytes
                hero_source = "anilist"
                hero_label = art.title
        except Exception as exc:
            logging.warning("Hero fetch failed: %s", exc)
        image_bytes = spoiler_news_card(
            headline=preset["title"],
            summary=preset["summary"],
            series="ONE PIECE",
            featured_image_bytes=hero_bytes,
        )
    else:
        hero = fetch_hero_for_title(
            search,
            pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
            pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
            unsplash_access_key=os.getenv("UNSPLASH_ACCESS_KEY", "").strip(),
            prefer_banner=True,
        )
        hero_bytes = hero.image_bytes if hero else None
        hero_source = hero.source if hero else "none"
        hero_label = hero.label if hero else ""
        image_bytes = anime_news_card_pro(
            item,
            brand=settings.ig_brand_name,
            category="REEL",
            featured_image_bytes=hero_bytes,
        )

    audio_path: Path | None = None
    music_label = ""
    ig_audio_track: dict | None = None

    if args.ig_music:
        ig_query = args.music_query or preset.get("music_query") or ""
        if not ig_query:
            ig_query = item.title
        try:
            ig_audio_track = search_ig_audio(
                ig_query,
                access_token=settings.meta_access_token,
                ig_user_id=settings.ig_user_id,
            )
            if not ig_audio_track:
                print(f"IG Audio: no track found for '{ig_query}'")
        except Exception as exc:
            print(f"IG Audio search failed: {exc}")

    if not args.no_music and not args.ig_music:
        music_query = (
            args.music_query
            or preset.get("music_query")
            or PRESET_MUSIC_QUERIES.get(args.preset or "", "epic orchestra live concert anime")
        )
        try:
            track = fetch_reel_music(
                music_query,
                preset=args.preset or "",
                pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
                pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
                music_file=args.music_file,
            )
            audio_path = track.path
            music_label = f"{track.source}: {track.title}"
            print(f"Music: {music_label} [{track.track_id}]")
        except MusicError as exc:
            if args.music_file:
                print(f"Music failed: {exc}")
                return 1
            logging.warning("Music unavailable (%s) — rendering silent reel", exc)

    if not args.no_music_credit and args.preset:
        caption = append_music_credit(
            caption,
            args.preset,
            spotify_client_id=os.getenv("SPOTIFY_CLIENT_ID", "").strip(),
            spotify_client_secret=os.getenv("SPOTIFY_CLIENT_SECRET", "").strip(),
        )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    tts_duration: float | None = None
    if args.with_tts:
        eleven_key = os.getenv("ELEVENLABS_API_KEY", "").strip()
        backend = args.tts_backend
        if backend == "elevenlabs" and not eleven_key:
            print("ERROR: Set ELEVENLABS_API_KEY in .env for elevenlabs TTS backend")
            return 1
        script = script_from_preset(item.title, item.summary) if args.preset else script_from_item(item.title, item.summary, brand=settings.ig_brand_name)
        print(f"TTS script: {script}")
        print(f"TTS: backend={backend}, voice={args.tts_voice}, rate={args.tts_rate}")
        try:
            tts_bytes = generate_tts(script, api_key=eleven_key or None, voice=args.tts_voice, backend=backend, rate=args.tts_rate)
            tts_mixed = ROOT / "output" / f"tts_{stamp}.m4a"
            mix_tts_with_music(tts_bytes, audio_path, output_path=tts_mixed, music_volume=0.08)
            audio_path = tts_mixed
            from src.media.tts import _audio_duration_ffprobe
            tts_duration = _audio_duration_ffprobe(tts_mixed)
            args.duration = max(tts_duration + 1.0, args.duration)
            print(f"TTS: {backend}/{args.tts_voice} duration={tts_duration:.1f}s, reel={args.duration:.1f}s")
        except TTSError as exc:
            print(f"TTS failed: {exc}")
            if not audio_path:
                return 1
    mp4_path = ROOT / "output" / f"reel_{stamp}.mp4"
    video_label = "static image"
    use_broll = not args.no_video

    if use_broll:
        broll_bytes: bytes | None = None
        source_mode = args.video_source

        if source_mode in {"anilist", "auto"}:
            broll_images, broll_label = gather_anime_broll(
                search=search,
                preset=preset,
                hero_bytes=hero_bytes,
                hero_label=hero_label,
            )
            if broll_images:
                try:
                    broll_bytes = ken_burns_broll_bytes(
                        broll_images,
                        duration_seconds=args.duration,
                    )
                    video_label = f"anilist: {broll_label}"
                    print(f"B-roll: official anime art -> {video_label}")
                except Exception as exc:
                    logging.warning("AniList Ken Burns failed (%s)", exc)
                    broll_bytes = None

        if broll_bytes is None and source_mode in {"stock", "auto"}:
            video_query = (
                args.video_query
                or preset.get("video_query")
                or PRESET_VIDEO_QUERIES.get(args.preset or "")
                or video_query_for_title(item.title, preset=args.preset or "")
            )
            try:
                stock = fetch_stock_video(
                    video_query,
                    preset=args.preset or "",
                    pexels_api_key=os.getenv("PEXELS_API_KEY", "").strip(),
                    pixabay_api_key=os.getenv("PIXABAY_API_KEY", "").strip(),
                )
                broll_bytes = stock.video_bytes
                video_label = f"{stock.source} cosplay B-roll: {stock.creator} ({stock.track_id})"
                print(f"B-roll fallback: {video_query} -> {video_label}")
            except StockVideoError as exc:
                logging.warning("Stock video unavailable (%s)", exc)

        if broll_bytes:
            stock_and_card_to_reel_mp4(
                broll_bytes,
                image_bytes,
                output_path=mp4_path,
                duration_seconds=args.duration,
                audio_path=audio_path,
                music_volume=args.music_volume,
                layout=args.video_layout,
                audio_offset=args.audio_offset,
            )
        else:
            logging.warning("No B-roll available — static reel fallback")
            image_to_reel_mp4(
                image_bytes,
                output_path=mp4_path,
                duration_seconds=args.duration,
                audio_path=audio_path,
                music_volume=args.music_volume,
                audio_offset=args.audio_offset,
            )
    else:
        image_to_reel_mp4(
            image_bytes,
            output_path=mp4_path,
            duration_seconds=args.duration,
            audio_path=audio_path,
            music_volume=args.music_volume,
            audio_offset=args.audio_offset,
        )

    video_bytes = mp4_path.read_bytes()
    print(f"Reel video: {mp4_path} ({len(video_bytes) // 1024} KB) [{video_label}]")

    jpg_path = ROOT / "output" / f"reel_{stamp}.jpg"
    jpg_path.write_bytes(image_bytes)

    if args.analyze:
        print(format_analysis(analyze_post(
            title=item.title,
            caption=caption,
            image_path=jpg_path,
            hero_source=hero_source,
            hero_label=hero_label,
        )))

    if args.dry_run:
        print("\nDry run — video saved, not published.")
        return 0

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    audio_config = None
    if ig_audio_track:
        audio_config = {
            "audio_id": ig_audio_track["audio_id"],
            "audio_volume": 100,
            "video_volume": 0,
        }

    def _publish(video_url: str | None = None, video_bytes: bytes | None = None) -> PublishResult:
        """Publish with guards, returning result. Pass video_url or video_bytes."""
        return publish_with_guards(
            publisher,
            caption=caption,
            video_url=video_url,
            video_bytes=video_bytes,
            media_type="REELS",
            meta=PublishMeta(
                post_type="reel",
                title=item.title,
                local_image=str(mp4_path),
                hero_source=hero_source,
                hero_label=hero_label,
                batch_key=f"reel:{args.preset}" if args.preset else "",
            ),
            force_spoilers=args.force_spoilers,
            force_duplicate=args.force_duplicate,
            audio_configuration=audio_config,
        )

    try:
        if args.video_url:
            result = _publish(video_url=args.video_url)
        else:
            try:
                result = _publish(video_bytes=video_bytes)
            except InstagramAPIError as exc:
                if "IGA" in str(exc):
                    print(f"Resumable upload not supported ({exc}) — falling back to hosted video_url")
                    with host_video_public(mp4_path, video_bytes=video_bytes, name=mp4_path.stem) as video_url:
                        print(f"Video URL: {video_url}")
                        result = _publish(video_url=video_url)
                else:
                    raise
    except DuplicateBlockedError as exc:
        print(exc)
        return 1
    except SpoilerBlockedError as exc:
        print(exc)
        return 1
    except (InstagramAPIError, VideoHostingError, TimeoutError) as exc:
        print(f"Publish failed: {exc}")
        return 1

    print(f"\nReel published! media_id={result.media_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
