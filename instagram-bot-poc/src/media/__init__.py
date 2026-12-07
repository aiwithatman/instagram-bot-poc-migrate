"""Media utilities — image/video hosting, stock media, music, TTS, and hero images."""

from src.media.hero_image import HeroImage, fetch_hero_for_title
from src.media.hosting import upload_public, upload_to_imgbb
from src.media.image_reuse import record_used_images
from src.media.music import MusicTrack, fetch_reel_music
from src.media.video_hosting import host_video_public
from src.media.gemini_image import generate_card

__all__ = [
    "HeroImage",
    "fetch_hero_for_title",
    "upload_public",
    "upload_to_imgbb",
    "record_used_images",
    "MusicTrack",
    "fetch_reel_music",
    "host_video_public",
    "generate_card",
]
