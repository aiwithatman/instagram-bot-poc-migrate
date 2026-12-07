import json
from pathlib import Path

p = Path("output/shorts_the-aztecs-built-a-floating-city-and-lost-it-in")
meta = json.loads((p / "metadata.json").read_text(encoding="utf-8"))
desc = meta["description"].split("\n\nImage credits:")[0]
credits = json.loads((p / "image_credits.json").read_text(encoding="utf-8"))
meta["description"] = desc + "\n\nImage credits:\n- " + "\n- ".join(credits)
(p / "metadata.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False),
                                 encoding="utf-8")
print("ok,", len(credits), "credits; is_short:", meta.get("is_short"))
