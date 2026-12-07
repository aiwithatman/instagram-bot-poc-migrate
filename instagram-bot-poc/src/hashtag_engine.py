"""Hashtag engine — rotating 5-tag system for Instagram anime content.

Instagram enforces a hard 5-hashtag cap since Dec 2025.
Hashtags are now classification signals, not reach drivers.
"""
from __future__ import annotations

import json
import random
from pathlib import Path
from datetime import datetime, timezone

HISTORY_PATH = Path(__file__).resolve().parents[1] / "data" / "hashtag_history.json"

# Tier 1: Niche community (50K-500K posts) — connects to engaged micro-communities
NICHE_TAGS = [
    "#animeedit", "#animeedits", "#animereels", "#twixtor", "#animefanedit",
    "#animelovers", "#animecommunity", "#otaku", "#shonen", "#seinen",
    "#animelover", "#animememes", "#animevibes", "#animescene", "#animeclip",
    "#weebs", "#otakulife", "#animeart", "#animequotes", "#animerecommendations",
]

# Tier 2: Topic (100K-1M posts) — describes this specific post's subject
TOPIC_TAGS = [
    "#anime", "#manga", "#animeworld", "#animestyle", "#animefan",
    "#animedaily", "#animestyle", "#animeposting", "#animeonly",
    "#animesociety", "#animezone", "#animeforever",
]

# Tier 3: Franchise-specific (rotated per anime)
FRANCHISE_MAP = {
    "Bleach": ["#bleach", "#bleachedit", "#tybw", "#bankai", "#ichigo", "#soulsociety"],
    "Naruto": ["#naruto", "#narutoedit", "#boruto", "#shippuden", "#konoha"],
    "One Piece": ["#onepiece", "#luffy", "#gear5", "#strawhats", "#wano"],
    "Jujutsu Kaisen": ["#jjk", "#jujutsukaisen", "#gojo", "#sukuna", "#domainexpansion"],
    "Demon Slayer": ["#demonslayer", "#kimetsunoyaiba", "#tanjiro", "#hashira"],
    "My Hero Academia": ["#myheroacademia", "#mha", "#deku", "#bakugo", "#ofa"],
    "Attack on Titan": ["#attackontitan", "#aot", "#eren", "#titans", "#shingekinokyojin"],
    "Solo Leveling": ["#sololeveling", "#jinwoo", "#shadowmonarch", "#manhwa"],
    "Hunter x Hunter": ["#hunterxhunter", "#hxh", "#gon", "#killua", "#hisoka"],
    "Dragon Ball": ["#dragonball", "#goku", "#vegeta", "#dragonballz", "#ultrainstinct"],
    "Fullmetal Alchemist": ["#fma", "#fullmetalalchemist", "#edwardelric", "#alchemy"],
    "Mob Psycho 100": ["#mobpsycho100", "#mob", "#reigen", "#esper"],
    "Re:Zero": ["#rezero", "#subaru", "#emilia", "#returnbydeath"],
    "Code Geass": ["#codegeass", "#lelouch", "#zerorequiem", "#geass"],
    "Blue Lock": ["#bluelock", "#isagi", "#ego", "#striker"],
    "Chainsaw Man": ["#chainsawman", "#denji", "#makima", "#pochita"],
    "Spy x Family": ["#spyxfamily", "#anya", "#loid", "#yor"],
    "Overlord": ["#overlord", "#ainz", "#shalltear", "#nazarick"],
    "Wistoria": ["#wistoria", "#will", "#serfort"],
    "Lord of Mysteries": ["#lordofmysteries", "#klein", "#lotm"],
    "Dandadan": ["#dandadan", "#momoayase", "#okarun", "#turbogranny"],
    "Frieren": ["#frieren", "#frierenbeondjourneysend", "#fern", "#elffran"],
    "Frieren: Beyond Journey's End": ["#frieren", "#frierenbeondjourneysend", "#fern", "#elffran"],
    "Haikyuu": ["#haikyuu", "#hinata", "#kageyama", "#karasuno"],
    "Haikyuu!!": ["#haikyuu", "#hinata", "#kageyama", "#karasuno"],
    "Black Clover": ["#blackclover", "#asta", "#yuno", "#cloverkingdom"],
    "Oshi no Ko": ["#oshinoko", "#aihoshino", "#aquahoshino", "#starbegem"],
    "Vinland Saga": ["#vinlandsaga", "#thorfinn", "#askeladd", "#viking"],
    "Tokyo Revengers": ["#tokyorevengers", "#takemichi", "#mikey", "#gang"],
    "Kaiju No. 8": ["#kaijuno8", "#kaiju", "#kafka", "#defenseforce"],
    "Sakamoto Days": ["#sakamotodays", "#tarosakamoto", "#hitman", "#order"],
    "The Apothecary Diaries": ["#apothecarydiaries", "#maomao", "#kusuriya"],
    "Dr. Stone": ["#drstone", "#senku", "#science", "#stoneworld"],
    "Hell's Paradise": ["#hellsparadise", "#jigokuraku", "#gabimaru", "#shinobi"],
    "Mushoku Tensei": ["#mushokutensei", "#rudeus", "#eris", "#joblessreincarnation"],
    "Fate": ["#fate", "#fateseries", "#saber", "#arthur"],
    "JoJo's Bizarre Adventure": ["#jojo", "#jojosbizarreadventure", "#giorno", "#stand"],
    "Steel Ball Run": ["#steelballrun", "#jojo", "#jojosbizarreadventure", "#johnnyjoestar", "#gyrozeppeli"],
    "Fire Force": ["#fireforce", "#shinra", "#ennotron", "#soulsociety"],
    "The Eminence in Shadow": ["#eminenceinshadow", "#cid", "#shadowbrokers", "#isekai"],
    "Wind Breaker": ["#windbreaker", "#harukasakura", "#bofurin", "#deliquents"],
    "Shangri-La Frontier": ["#shangrilafrontier", "#sunraku", "#gamer", "#godgame"],
    "Medalist": ["#medalist", "#figure skating", "#skating"],
    "Porco Rosso": ["#studio ghibli", "#ghibli", "#porco", "#ghibliclips"],
    "The Beatles": ["#beatles", "#helpbeatles"],
}

# Tier 4: Format tags
FORMAT_REEL = ["#animereels", "#animeedit", "#reels", "#fyp", "#foryou"]
FORMAT_CARD = ["#animenews", "#animeupdate", "#animecommunity"]
FORMAT_PACK = ["#animescene", "#scenepack", "#animcompilation"]

# Post-type specific rotation
ROTATION_TAGS = [
    "#animedaily", "#animepost", "#animecontent", "#otakucontent",
    "#weebcontent", "#animeclips", "#bestanime", "#topanime",
]


def _load_history() -> list[str]:
    if HISTORY_PATH.exists():
        try:
            return json.loads(HISTORY_PATH.read_text(encoding="utf-8"))
        except Exception:
            pass
    return []


def _save_history(history: list[str]) -> None:
    HISTORY_PATH.parent.mkdir(parents=True, exist_ok=True)
    HISTORY_PATH.write_text(json.dumps(history[-200:]), encoding="utf-8")


def get_hashtags(anime: str, post_type: str = "reel") -> str:
    """Generate 5 rotating hashtags for a post.

    Args:
        anime: Anime title (e.g. "Bleach", "Jujutsu Kaisen")
        post_type: "reel", "card", or "pack"

    Returns:
        String of 5 hashtags (e.g. "#bleach #animeedit #tybw #animereels #fyp")
    """
    history = _load_history()
    recent = set(history[-50:])  # last 50 hashtags used

    selected = []

    # 1. Franchise tag (1-2)
    franchise_tags = FRANCHISE_MAP.get(anime, [])
    if not franchise_tags:
        for key, tags in FRANCHISE_MAP.items():
            if key.lower() in anime.lower() or anime.lower() in key.lower():
                franchise_tags = tags
                break
    if franchise_tags:
        available = [t for t in franchise_tags if t not in recent]
        if not available:
            available = franchise_tags
        selected.append(random.choice(available))

    # 2. Niche community tag (1)
    available_niche = [t for t in NICHE_TAGS if t not in recent]
    if not available_niche:
        available_niche = NICHE_TAGS
    selected.append(random.choice(available_niche))

    # 3. Topic tag (1)
    available_topic = [t for t in TOPIC_TAGS if t not in recent]
    if not available_topic:
        available_topic = TOPIC_TAGS
    selected.append(random.choice(available_topic))

    # 4. Format tag (1)
    format_pool = FORMAT_REEL if post_type == "reel" else FORMAT_CARD if post_type == "card" else FORMAT_PACK
    available_format = [t for t in format_pool if t not in recent]
    if not available_format:
        available_format = format_pool
    selected.append(random.choice(available_format))

    # 5. Rotating discovery tag (1)
    available_rotation = [t for t in ROTATION_TAGS if t not in recent]
    if not available_rotation:
        available_rotation = ROTATION_TAGS
    selected.append(random.choice(available_rotation))

    result = " ".join(selected)

    # Track usage
    history.extend(selected)
    _save_history(history)

    return result
