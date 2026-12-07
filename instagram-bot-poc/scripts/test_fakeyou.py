"""Test FakeYou with login."""
from fakeyou import FakeYou
import sys

fy = FakeYou()
login = fy.login("atmanashish1996@gmail.com", "G.kz*2*8t6iPiXD")
print(f"Logged in as: {login.username}, plan: {login.plan}")

text = "Hey there! Who do you think is Why-Man? The man sending messages from the moon!"

models = [
    ("Modern_New", "weight_ymc3szhr46qbfgbyed9fp33cf"),
    ("Classic_v2", "weight_zyadhwrc3bspetkxcma5300gs"),
    ("Classic_v1", "weight_883h5cw4q48cpsmjvjypxs0dc"),
    ("Modern_Old", "weight_yxfxrvfa2vgeds2neh5sr4qfk"),
]

for label, token in models:
    print(f"\n=== {label} ===")
    sys.stdout.flush()
    try:
        result = fy.say(text=text, tts_model_token=token)
        has_content = hasattr(result, "content") and result.content is not None
        print(f"Has content: {has_content}")
        if has_content and result.content:
            path = f"output/fakeyou_peter_{label}.wav"
            open(path, "wb").write(result.content)
            print(f"Saved: {path} ({len(result.content)} bytes)")
            break
        else:
            print(f"No content. Result type: {type(result)}")
            try:
                print(f"  dir: {[x for x in dir(result) if not x.startswith('_')]}")
            except:
                pass
    except Exception as e:
        import traceback
        print(f"FAILED: {type(e).__name__}: {e}")
        traceback.print_exc()
