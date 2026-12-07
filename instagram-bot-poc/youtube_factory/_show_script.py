import json
import io

base = "youtube_factory/output/the-tardigrade-survives-space-volcanoes-and-nucl"
s = json.load(io.open(base + "/script.json", encoding="utf-8"))
print("fallback:", s.get("fallback"), "| title:", s.get("title"))
print("hook:", s["hook"][:130])
for i, sc in enumerate(s.get("scenes") or []):
    print("-- scene_%02d stock=%r" % (i, sc.get("stock")))
    print("   vis :", (sc.get("visual") or "")[:110])
    print("   narr:", sc["narration"][:160])
print("outro:", s["outro"])

c = json.load(io.open(base + "/image_credits.json", encoding="utf-8"))
print()
for x in c:
    print(" credit:", x[:110])
