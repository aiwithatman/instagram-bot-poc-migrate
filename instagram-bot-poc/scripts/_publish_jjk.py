import sys, os
sys.path.insert(0, 'C:\\Users\\Ashish\\Desktop\\instagram-bot-poc-migrate\\instagram-bot-poc')
os.chdir('C:\\Users\\Ashish\\Desktop\\instagram-bot-poc-migrate\\instagram-bot-poc')
os.environ["PYTHONIOENCODING"] = "utf-8"
from pathlib import Path
from dotenv import load_dotenv
load_dotenv()
from src.client import InstagramPublisher
from src.publish_pipeline import publish_with_guards, PublishMeta
from src.config import Settings
from scripts.publish_scene_reel import log_reel
video_path = 'C:\\Users\\Ashish\\Desktop\\instagram-bot-poc-migrate\\instagram-bot-poc\\output\\jjk_good_20260701_001246.mp4'
caption = 'JJK is one of the new anime that has an awesome character development, agreed ? 🔥\n\nYuji, Megumi, Nobara, Gojo — each one grows in their own way.\n\n#JujutsuKaisen #JJK #YujiItadori #MegumiFushiguro #NobaraKugisaki #GojoSatoru #Anime #AnimeEdit #JJKEdit #Phonk #PhonkEdit #AnimeReels #FYP #Reels'
settings = Settings.from_env()
pub = InstagramPublisher(access_token=settings.meta_access_token,
    ig_user_id=settings.ig_user_id, api_version=settings.graph_api_version)
result = publish_with_guards(pub, caption=caption,
    video_bytes=Path(video_path).read_bytes(), media_type="REELS",
    meta=PublishMeta(post_type="reel", title="JJK Main Cast", batch_key="jjk_main_cast"),
    force_spoilers=False)
log_reel(media_id=result.media_id, title="JJK Main Cast", caption=caption, duration_s=15, dubbed=True)
print(f"Published! media_id={result.media_id}")
