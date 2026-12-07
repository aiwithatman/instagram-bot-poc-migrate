"""Curated topic pools per niche, ranked by 'juice' (curiosity gap) + posted-ledger.

Tier A = strong curiosity gap / absurd / shocking  -> picked first
Tier B = solid but flatter                     -> used once A runs out
"""
import json
import random
from pathlib import Path

import config

LEDGER_PATH = config.ROOT / "posted_topics.json"

# Tier A (juicy)
HISTORY_A = [
    "The Dancing Plague of 1518: Hundreds Danced Until They Collapsed",
    "A Roman Emperor Committed Suicide in a Volcano",
    "The Lost Army of Cambyses: 50,000 Men Vanished in the Sand",
    "The Mary Celeste: A Crewless Ship Found Perfectly Afloat",
    "Roanoke: A Whole Colony Vanished and Nobody Knows Why",
    "The Great Emu War: The Australian Army Lost to Birds",
    "King Richard III Was Found Under a Parking Lot",
    "Titanic's Band Played On While the Ship Sank",
    "The Bronze Age Collapse: Every Civilization Fell at Once",
    "The Hundred Year War Fought on One Remote Island",
    "The Forbidden City Was Built by a 14 Year Old Emperor",
    "The Phaistos Disc: A Bronze Age Message Nobody Can Read",
    "The Spanish Flu Killed More People Than World War One",
    "The Aztecs Built a Floating City and Lost It in Days",
    "The Giant Cats That Roamed Europe After Humans Died Out",
    "Cleopatra Died One Day After the Roman Invasion Began",
    "The Volcano That Made a Year Last 18 Months",
    "The Great Emu War Veteran Animals Trained for War",
    "An Army Marched Into a Cave and Never Came Out",
    "The Battle Where 300 Spartans Held Off a Persian Army",
]

HISTORY_B = [
    "Antikythera Mechanism: The Ancient Computer",
    "The Herculaneum Villa Scrolls",
    "The Nazca Lines and Why the Desert Slopes Matter",
    "The Terracotta Army and the Tomb of Qin Shi Huang",
    "Tollund Man: The Preserved Prehistoric Bog Body",
    "The Library of Alexandria: What Really Happened",
    "The Great Plague of Justinian",
    "The Antonine Plague: Rome's First Recorded Pandemic",
    "The Fall of Tenochtitlan",
    "The Viking Ship That Was Found Frozen in Norway",
    "Hindenburg: The Dirigible That Should Have Been Safe",
    "The Wright Brothers Spent Years Failing Before Flight",
    "The First Thanksgiving Almost Never Happened",
    "Life Expectancy in Ancient Rome Was 20 to 30 Years",
    "Gutenberg and the Printing Press That Changed Everything",
    "The Undersea Cables Mapping the World's Seabed",
    "Blackbeard: The Pirate King Blockaded Charleston",
    "The Mongol Empire: The Largest Land Empire Ever",
    "Samurai: The Warriors Who Refused to Surrender",
    "The Space Race and the Race to the Moon",
]

# Tier A (juicy)
ANIMAL_A = [
    "The Oarfish: The Real Sea Serpent That Inspired Myth",
    "The Immortal Jellyfish That Literally Cannot Die",
    "The Goblin Shark Has Teeth Like Glass and Cannot Stop Growing",
    "The Mantis Shrimp Punches So Fast It Boils Water",
    "The Tardigrade Survives Space, Volcanoes and Nuclear Bombs",
    "The Octopus Has Three Hearts and Nine Brains",
    "The Archerfish Shoots Water at Insects to Knock Them Down",
    "The Bombardier Beetle Is a Living Gun That Fires Acid",
    "The Platypus Is a Mammal That Lays Eggs and Has Venom Spurs",
    "The Mimic Octopus Changes Shape to Imitate Its Prey",
    "The Naked Mole Rat Barely Gets Cancer and Lives 30 Years",
    "The Greenland Shark Lives Centuries in Total Darkness",
    "The Vampire Squid Lives in the Lightless Deep Sea",
    "The Sea Slug Carries Weapons on Its Back",
    "The Cuttlefish Can Edit Its Own Skin and Dream in Colour",
    "The Fanged Deer That Greets You With Actual Fangs",
]

ANIMAL_B = [
    "The Axolotl: A Salamander That Regrows Its Brain",
    "The Goliath Birdeater: A Tarantula the Size of a Hand",
    "The Blue Whale: The Largest Animal That Ever Lived",
    "The Glass Frog Is Almost Completely Transparent",
    "The Arctic Tern Sees Two Summers Every Year",
    "The Ravens That Remember Human Faces for Years",
    "The Meerkat Colony and Its Sentinel System",
    "The Poison Dart Frog's Bright Colours Mean Death",
    "The Whale Shark: A Gentle Giant With Spots",
    "The Electric Eel Delivers 800 Volts",
    "The Snow Leopard Is a Ghost in the Mountains",
    "The Pangolin Is the Most Trafficked Animal on Earth",
    "The Sperm Whale Dives Deeper Than Any Other Predator",
    "The Albatross Flies for Months Without Landing",
    "The Sea Otter Holds Hands While It Sleeps",
    "The Coyote Took Over a Whole Continent",
    "The Kookaburra Is the Laughing Bird of Australia",
    "The Horned Viper Wears a Horn on Its Head",
    "The Wood Frog Survives Being Frozen Solid",
    "The Ant Colony That Builds Its Own Medicine",
]

HISTORY_TOPICS = HISTORY_A + HISTORY_B
ANIMAL_TOPICS = ANIMAL_A + ANIMAL_B
NICHE_TIERS = {
    "history": {"A": HISTORY_A, "B": HISTORY_B},
    "animal": {"A": ANIMAL_A, "B": ANIMAL_B},
}


def load_ledger():
    if not LEDGER_PATH.exists():
        return {"posted": {}}
    try:
        data = json.loads(LEDGER_PATH.read_text(encoding="utf-8"))
    except Exception as e:
        print(f"[topics] LEDGER CORRUPT ({e}), starting fresh")
        return {"posted": {}}
    if not isinstance(data, dict) or not isinstance(data.get("posted"), dict):
        print("[topics] LEDGER WRONG SHAPE, starting fresh")
        return {"posted": {}}
    return data


def save_ledger(data):
    LEDGER_PATH.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def _unposted(niche):
    ledger = load_ledger()
    used = set()
    for key, ts in ledger["posted"].items():
        used.add(str(key).lower())
        if isinstance(ts, dict):
            used.add(str(ts.get("topic", "")).lower())
    tiers = NICHE_TIERS[niche]
    return {
        "A": [t for t in tiers["A"] if t.lower() not in used],
        "B": [t for t in tiers["B"] if t.lower() not in used],
    }


def pick_topic(niche="history", shorts=False, avoid=()):
    """Prefer juicy tier A. Shorts and long videos draw from separate pools so a
    Short does not burn the topic a long video would have used."""
    fresh = _unposted(niche)
    avoid = {a.lower() for a in avoid}
    for tier in ("A", "B"):
        pool = [t for t in fresh[tier] if t.lower() not in avoid]
        if pool:
            return random.choice(pool)
    print(f"[topics] {niche} pool exhausted, allowing reuse")
    return random.choice(NICHE_TIERS[niche]["A"])


def preview(niche, count=5):
    """What today's picks look like without building anything."""
    fresh = _unposted(niche)
    pool = (fresh["A"] or fresh["B"])[:count]
    return pool


def record_post(niche, topic, video_id, playlist, resolution, key_suffix=""):
    ledger = load_ledger()
    import time as _t
    ledger["posted"][topic.lower() + key_suffix] = {
        "niche": niche,
        "topic": topic,
        "video_id": video_id,
        "playlist": playlist,
        "resolution": resolution,
        "at": _t.strftime("%Y-%m-%d %H:%M:%S"),
    }
    save_ledger(ledger)


if __name__ == "__main__":
    for n in ("history", "animal"):
        print(f"== {n}: A={len(NICHE_TIERS[n]['A'])} B={len(NICHE_TIERS[n]['B'])}")
        print("   next few juicy:", preview(n, 5))