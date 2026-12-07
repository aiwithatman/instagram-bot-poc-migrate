"""Retry publishing Gojo reel via hosted video_url (bypass resumable upload)."""
import sys
sys.path.insert(0, '.')
import os
from pathlib import Path
from src.client import InstagramPublisher
from src.config import Settings
from src.publish_pipeline import publish_with_guards, PublishMeta
from src.media.video_hosting import host_video_public

mp4_path = Path('output/analysis_gojo_gojo_explains_nanami_20260627_194218.mp4')
if not mp4_path.exists():
    print('File not found!')
    sys.exit(1)

video_bytes = mp4_path.read_bytes()
print(f'Video: {mp4_path} ({len(video_bytes)//1024} KB)')

settings = Settings.from_env(require_meta=True)
prefix = settings.meta_access_token[:3] if settings.meta_access_token else 'None'
print(f'Token starts with: {prefix}')

with host_video_public(mp4_path, video_bytes=video_bytes, name=mp4_path.stem) as video_url:
    print(f'Video URL: {video_url}')

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    caption = 'Alright, gather around, kids. Time for a quick lesson on my favorite ex-salaryman — Kento Nanami. The Ratio Technique splits anything into tenths and creates a critical point at the seven-to-three mark. Simple math, really. Hit that exact spot and boom — critical damage. And Overtime? He restricts his power during work hours for a massive boost when he clocks out. That is working smarter, not harder. Nanamin is the kind of sorcerer who does not need to be the strongest — he just needs to be precise. #JujutsuKaisen #Gojo #Nanami #AnimeAnalysis'

    meta = PublishMeta(
        title='GOJO BREAKS DOWN \u2014 NANAMI\'S POWER',
        scene_key='gojo_explains_nanami'
    )

    result = publish_with_guards(
        publisher,
        caption=caption,
        video_url=video_url,
        media_type='REELS',
        meta=meta,
        force_duplicate=True,
    )
    print(f'Published: container={result.container_id}, media={result.media_id}')
