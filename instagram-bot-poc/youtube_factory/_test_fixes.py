import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).parent))
import research
import visuals

tests = [
    "The Platypus Is a Mammal That Lays Eggs and Has Venom Spurs",
    "The Tardigrade Survives Space, Volcanoes and Nuclear Bombs",
    "The Aztecs Built a Floating City and Lost It in Days",
    "The Great Emu War: The Australian Army Lost to Birds",
    "The Mantis Shrimp Punches So Fast It Boils Water",
    "The Oarfish: The Real Sea Serpent That Inspired Myth",
    "King Richard III Was Found Under a Parking Lot",
    "The Phaistos Disc: A Bronze Age Message Nobody Can Read",
    "The Octopus Has Three Hearts and Nine Brains",
]
for t in tests:
    print(f"  subject: {research.subject_phrase(t)!r}  <- {t[:52]}")

s = research._fallback_script("The Tardigrade Survives Space", 6, "animal", False)
print("  fallback long outro =", repr(s["outro"]))

s2 = research._fallback_script("Aztec test", 3, "history", True)
print("  fallback short scenes =", len(s2["scenes"]), "outro =", repr(s2["outro"]))
anch = research._anchor_subject(s2, "The Aztecs Built a Floating City and Lost It in Days", "history")
print("  anchored stock:", [x["stock"] for x in anch["scenes"][:3]])

assert visuals._vision_unavailable("test") is None
print("ALL OK")
