import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
import assemble, config
print("assemble from:", assemble.__file__)
print("has hook_card_text:", hasattr(assemble, "hook_card_text"))
print("card:", assemble.hook_card_text({"title": "T", "hook_card": "Glass teeth that shatter"}))

config.VIDEO_W, config.VIDEO_H = 1080, 1920
img = Path(__file__).resolve().parent / "output" / "shorts_the-goblin-shark-has-teeth-like-glass-and-cannot" / "images" / "hook.png"
out = Path(__file__).resolve().parent / "_hook_test.mp4"
assemble.render_scene_clip(img, 6.0, out, zoom_in=True, hook_card="GLASS TEETH THAT SHATTER")
print("rendered ok:", out.exists(), out.stat().st_size)
