"""Search and download royalty-free stock images (Pexels, Pixabay, Unsplash, Openverse)."""

from __future__ import annotations

import re
from dataclasses import dataclass

from src.util import download_bytes

import requests

PEXELS_SEARCH = "https://api.pexels.com/v1/search"
PIXABAY_SEARCH = "https://pixabay.com/api/"
UNSPLASH_SEARCH = "https://api.unsplash.com/search/photos"
OPENVERSE_SEARCH = "https://api.openverse.engineering/v1/images/"


@dataclass(frozen=True)
class StockImage:
    """A royalty-free stock image from Pexels, Pixabay, Unsplash, or Openverse."""

    source: str  # pexels | pixabay | unsplash | openverse
    query: str
    page_url: str
    photographer: str
    image_bytes: bytes
    width: int
    height: int
    photo_id: int = 0
    attribution: str = ""


class StockImageError(Exception):
    """Raised when stock image fetching fails."""



def search_pexels(query: str, *, api_key: str, index: int = 0) -> StockImage:
    """Search Pexels for a stock image.

    Args:
        query: Search query.
        api_key: Pexels API key.
        index: Result index to fetch.

    Returns:
        A StockImage instance.
    """
    response = requests.get(
        PEXELS_SEARCH,
        params={"query": query, "per_page": 15, "page": 1},
        headers={"Authorization": api_key},
        timeout=30,
    )
    response.raise_for_status()
    photos = response.json().get("photos", [])
    if not photos:
        raise StockImageError(f"Pexels: no results for '{query}'")
    if index >= len(photos):
        raise StockImageError(f"Pexels: index {index} out of range ({len(photos)} results)")

    photo = photos[index]
    src = photo.get("src", {})
    url = src.get("large2x") or src.get("large") or src.get("original")
    if not url:
        raise StockImageError("Pexels: photo missing download URL")

    return StockImage(
        source="pexels",
        query=query,
        page_url=photo.get("url", "https://www.pexels.com"),
        photographer=photo.get("photographer", "Unknown"),
        image_bytes=download_bytes(url),
        width=photo.get("width", 0),
        height=photo.get("height", 0),
        photo_id=int(photo.get("id", 0)),
    )


def search_pixabay(query: str, *, api_key: str, index: int = 0) -> StockImage:
    """Search Pixabay for a stock image.

    Args:
        query: Search query.
        api_key: Pixabay API key.
        index: Result index to fetch.

    Returns:
        A StockImage instance.
    """
    response = requests.get(
        PIXABAY_SEARCH,
        params={
            "key": api_key,
            "q": query,
            "image_type": "photo",
            "per_page": 20,
            "safesearch": "true",
        },
        timeout=30,
    )
    response.raise_for_status()
    hits = response.json().get("hits", [])
    if not hits:
        raise StockImageError(f"Pixabay: no results for '{query}'")
    if index >= len(hits):
        raise StockImageError(f"Pixabay: index {index} out of range ({len(hits)} results)")

    hit = hits[index]
    url = hit.get("largeImageURL") or hit.get("webformatURL")
    if not url:
        raise StockImageError("Pixabay: hit missing download URL")

    return StockImage(
        source="pixabay",
        query=query,
        page_url=hit.get("pageURL", "https://pixabay.com"),
        photographer=hit.get("user", "Unknown"),
        image_bytes=download_bytes(url),
        width=hit.get("imageWidth", 0),
        height=hit.get("imageHeight", 0),
        photo_id=int(hit.get("id", 0)),
    )


def search_unsplash(query: str, *, access_key: str, index: int = 0) -> StockImage:
    """Search Unsplash for a stock image.

    Args:
        query: Search query.
        access_key: Unsplash API access key.
        index: Result index to fetch.

    Returns:
        A StockImage instance.
    """
    response = requests.get(
        UNSPLASH_SEARCH,
        params={"query": query, "per_page": 15, "page": 1},
        headers={"Authorization": f"Client-ID {access_key}"},
        timeout=30,
    )
    response.raise_for_status()
    results = response.json().get("results", [])
    if not results:
        raise StockImageError(f"Unsplash: no results for '{query}'")
    if index >= len(results):
        raise StockImageError(f"Unsplash: index {index} out of range ({len(results)} results)")

    photo = results[index]
    urls = photo.get("urls", {})
    url = urls.get("regular") or urls.get("full") or urls.get("raw")
    if not url:
        raise StockImageError("Unsplash: photo missing download URL")

    return StockImage(
        source="unsplash",
        query=query,
        page_url=f"https://unsplash.com/photos/{photo.get('id', '')}",
        photographer=photo.get("user", {}).get("name", "Unknown"),
        image_bytes=download_bytes(url),
        width=photo.get("width", 0),
        height=photo.get("height", 0),
        photo_id=abs(hash(photo.get("id", ""))),
    )


def search_openverse(query: str, *, index: int = 0) -> StockImage:
    """Search Openverse for openly-licensed images (no API key needed).

    Args:
        query: Search query.
        index: Result index to fetch.

    Returns:
        A StockImage instance.
    """
    response = requests.get(
        OPENVERSE_SEARCH,
        params={"q": query, "page_size": 15, "page": 1, "license": "cc0,ppdm"},
        timeout=30,
    )
    response.raise_for_status()
    results = response.json().get("results", [])
    if not results:
        raise StockImageError(f"Openverse: no results for '{query}'")
    if index >= len(results):
        raise StockImageError(f"Openverse: index {index} out of range ({len(results)} results)")

    photo = results[index]
    url = photo.get("url") or photo.get("thumbnail")
    if not url:
        raise StockImageError("Openverse: result missing URL")

    return StockImage(
        source="openverse",
        query=query,
        page_url=photo.get("foreign_landing_url", "https://openverse.org"),
        photographer=photo.get("creator", "Unknown"),
        image_bytes=download_bytes(url),
        width=photo.get("width", 0),
        height=photo.get("height", 0),
        photo_id=abs(hash(photo.get("id", ""))),
    )


def fetch_stock_image(
    query: str,
    *,
    pexels_api_key: str = "",
    pixabay_api_key: str = "",
    unsplash_access_key: str = "",
    index: int = 0,
    prefer: str = "pexels",
) -> StockImage:
    """Try Pexels first, then Pixabay, then Unsplash, then Openverse."""
    order = ["pexels", "pixabay", "unsplash", "openverse"] if prefer == "pexels" else ["pixabay", "pexels", "unsplash", "openverse"]
    errors: list[str] = []

    for source in order:
        try:
            if source == "pexels" and pexels_api_key:
                return search_pexels(query, api_key=pexels_api_key, index=index)
            if source == "pixabay" and pixabay_api_key:
                return search_pixabay(query, api_key=pixabay_api_key, index=index)
            if source == "unsplash" and unsplash_access_key:
                return search_unsplash(query, access_key=unsplash_access_key, index=index)
            if source == "openverse":
                return search_openverse(query, index=index)
        except (StockImageError, requests.RequestException) as exc:
            errors.append(f"{source}: {exc}")

    raise StockImageError(" | ".join(errors) or "No stock provider available")


_STOP_WORDS = frozenset({
    "the", "a", "an", "is", "are", "was", "were", "be", "been", "being",
    "have", "has", "had", "do", "does", "did", "will", "would", "could",
    "should", "may", "might", "shall", "can", "need", "dare", "ought",
    "used", "to", "of", "in", "for", "on", "with", "at", "by", "from",
    "as", "into", "through", "during", "before", "after", "above", "below",
    "between", "out", "off", "over", "under", "again", "further", "then",
    "once", "here", "there", "when", "where", "why", "how", "all", "each",
    "every", "both", "few", "more", "most", "other", "some", "such", "no",
    "nor", "not", "only", "own", "same", "so", "than", "too", "very",
    "just", "because", "but", "and", "or", "if", "while", "that", "this",
    "these", "those", "it", "its", "new", "get", "gets", "got",
    "reveals", "announces", "drops", "teases", "returns", "coming",
    "first", "look", "watch", "trailer", "clip", "teaser", "preview",
})


def _extract_keywords(title: str, max_words: int = 3) -> str:
    """Extract meaningful keywords from a title for image search."""
    t = re.sub(r"[^\w\s'-]", " ", title.lower())
    words = [w for w in t.split() if len(w) > 2 and w not in _STOP_WORDS]
    seen = set()
    unique = []
    for w in words:
        if w not in seen:
            seen.add(w)
            unique.append(w)
    return " ".join(unique[:max_words])


def _keyword_in_text(keyword: str, text: str) -> bool:
    """Check if keyword appears in text with word-boundary matching for short keywords."""
    if len(keyword) <= 3:
        return bool(re.search(rf"\b{re.escape(keyword)}\b", text))
    return keyword in text


def stock_query_for_news(title: str) -> str:
    """Pick a stock photo query from headline keywords (for template hero images).

    Returns a search query relevant to the title — series-specific when
    possible, otherwise constructed from meaningful keywords.
    """
    t = title.lower()
    rules: list[tuple[list[str], str]] = [
        # === One Piece ===
        (["one piece", "luffy", "gear 5", "straw hat", "pirate", "nami", "zoro", "sanji", "buggy", "shanks", "mihawk", "kaido", "big mom", "trafalgar law", "kidd", "yamato", "roger", "whitebeard", "portgas d ace", "sabo", "vegapunk", "imu", "gorosei", "seraphim", "ponoglyph", "grand line", "wano", "egghead", "elbaph", "davy back", "silver medal"], "one piece anime key art"),
        # === Naruto / Boruto ===
        (["naruto", "boruto", "hokage", "konoha", "sasuke", "sakura", "kakashi", "itachi", "obito", "madara", "hashirama", "minato", "jiraya", "orochimaru", "tsunade", "gaara", "rock lee", "neji", "hinata", "shikamaru", "akatsuki", "team 7", "rasengan", "chidori", "sharingan", "rinnegan", "byakugan", "ten tails", "kaguya"], "naruto anime key art"),
        # === Demon Slayer ===
        (["demon slayer", "kimetsu", "tanjiro", "nezuko", "zenitsu", "inosuke", "giyu", "rengoku", "shinobu", "mitsuri", "obanai", "muzan", "kokushibo", "akaza", "doma", "hashira", "upper moon", "lower moon", "sun breathing", "water breathing", "tsugikuni"], "demon slayer anime key art"),
        # === Dragon Ball ===
        (["dragon ball", "goku", "vegeta", "saiyan", "kakarot", "frieza", "cell", "majin buu", "beerus", "whis", "jiren", "gohan", "piccolo", "trunks", "goten", "super saiyan", "ultra instinct", "kamehameha", "dragon balls", "namek", "turles", "broly", "zamasu", "toppo", "granolah", "moro"], "dragon ball anime key art"),
        # === Attack on Titan ===
        (["attack on titan", "shingeki", "aot", "eren", "mikasa", "armin", "levi", "hange", "erwin", "titan", "founding titan", "attack titan", "colossal", "beast titan", "armored titan", "female titan", "jaw titan", "cart titan", "war hammer titan", "paradis", "marley", "rumbling", "ymir"], "attack on titan anime key art"),
        # === Jujutsu Kaisen ===
        (["jujutsu", "kaisen", "jjk", "gojo", "sukuna", "yuji", "megumi", "nobara", "maki", "toji", "geto", "nanami", "yuta", "hakari", "kashimo", "kenjaku", "mahito", "domain expansion", "hollow purple", "dismantle", "cleave", "mahoraga", "shibuya", "culling games", "special grade"], "jujutsu kaisen anime key art"),
        # === Chainsaw Man ===
        (["chainsaw man", "fujimoto", "denji", "power", "aki", "makima", "pochita", "kobeni", "himeno", "reze", "quanxi", "angel", "beam", "kishibe", "yoru", "asa", "yoshida", "famine", "war devil", "gun devil", "chainsaw devil", "darkness devil", "control devil"], "chainsaw man anime key art"),
        # === Studio Ghibli ===
        (["studio ghibli", "ghibli", "miyazaki", "spirited away", "totoro", "howl moving castle", "mononoke", "kiki delivery", "porco rosso", "nausica", "castle in the sky", "arrietty", "whisper of heart", "ocean waves", "pom poko", "earwig", "boy and heron", "wind rises", "only yesterday", "ponyo", "tales of earthsea", "marnie"], "studio ghibli film scene"),
        # === Solo Leveling ===
        (["solo leveling", "solo level", "jinwoo", "sung jin", "jin-woo", "shadow monarch", "system", "arise", "beru", "igris", "hunters guild", "double dungeon", "demon castle", "red gate", "jeju island"], "solo leveling anime key art"),
        # === Bleach ===
        (["bleach", "ichigo", "rukia", "byakuya", "kenpachi", "toshiro", "hitsugaya", "aizen", "yoruichi", "ulquiorra", "gin ichimaru", "tosen", "yamamoto", "renji", "orihime", "uryu", "bankai", "shikai", "zanpakutou", "hueco mundo", "soul society", "quincies", "yhawach", "tybw"], "bleach anime key art"),
        # === My Hero Academia ===
        (["my hero academia", "mha", "bnha", "deku", "all might", "bakugo", "shoto", "todoroki", "uraraka", "ochaco", "iida", "erasehead", "aizawa", "all for one", "shigaraki", "dabi", "hawks", "endeavor", "midnight", "mirio", "lemillion", "overhaul", "gentle", "one for all", "quirk"], "my hero academia anime key art"),
        # === One Punch Man ===
        (["one punch man", "opm", "saitama", "genos", "tatsumaki", "fubuki", "king", "bang", "atomic samurai", "flashy flash", "zombieman", "watchdog man", "metal bat", "garou", "boros", "god level", "hero association", "monster association"], "one punch man anime key art"),
        # === Fullmetal Alchemist ===
        (["fullmetal", "fma", "brotherhood", "edward", "alphonse", "winry", "mustang", "hughes", "scar", "king bradley", "wrath", "pride", "greed", "envy", "lust", "sloth", "gluttony", "father", "homunculus", "philosopher stone"], "fullmetal alchemist anime key art"),
        # === Hunter x Hunter ===
        (["hunter x hunter", "hxh", "gon", "killua", "kurapika", "leorio", "hisoka", "chrollo", "meruem", "netero", "ging", "silva", "zeno", "illumi", "phantom troupe", "chimera ant", "greed island", "nen", "zoldyck", "dark continent"], "hunter x hunter anime key art"),
        # === Mob Psycho ===
        (["mob psycho", "mob", "reigen", "dimple", "teruki", "shigeo", "claw", "spirit consulting", "psycho helmet", "toichiro", "mogami"], "mob psycho 100 anime key art"),
        # === Evangelion ===
        (["evangelion", "eva", "shinji", "rei", "asuka", "misato", "gendo", "kaworu", "nerv", "seele", "angel", "unit 01", "unit 02", "lilith", "adam", "instrumentality"], "evangelion anime key art"),
        # === Cowboy Bebop ===
        (["cowboy bebop", "bebop", "spike spiegel", "jet black", "faye valentine", "edward wong", "vicious", "ein dog", "swordfish", "bebop crew"], "cowboy bebop anime key art"),
        # === Death Note ===
        (["death note", "light", "kira", "l lawliet", "ryuk", "misa", "near", "mello", "watari", "shinigami", "death note"], "death note anime key art"),
        # === Tokyo Revengers (long keywords only to avoid false substring matches) ===
        (["tokyo revengers", "toman", "takemichi", "mikey", "draken", "chifuyu", "baji", "kisaki", "haitani", "kanto", "valhalla", "black dragon", "tokyo manji"], "tokyo revengers anime key art"),
        # === Vinland Saga ===
        (["vinland saga", "thorfinn", "askeladd", "canute", "thorkell", "einarr", "hild", "leif", "bjorn"], "vinland saga anime key art"),
        # === Spy x Family ===
        (["spy x family", "spy family", "spyxfamily", "loid", "yor", "anya", "bond", "franky", "waku waku", "strix", "garden", "twilight", "thorn princess"], "spy x family anime key art"),
        # === Higurashi / When They Cry ===
        (["higurashi", "when they cry", "whentheycry", "nakukoro"], "higurashi anime key art"),
        # === Re:Zero ===
        (["rezero", "re:zero", "subaru", "emilia", "beako", "beatrice", "roswal", "petelgeuse", "puck", "felix", "crusch", "provisions", "witch cult"], "rezero anime key art"),
        # === Dandadan ===
        (["dandadan", "danda dan", "momo", "okarun", "turbo granny", "acrobatic silky", "evil eye", "serpo"], "dandadan anime art"),
        # === Frieren ===
        (["frieren", "frieren beyond journey", "sousou no frieren", "fern", "stark", "heiter", "sein", "aureole", "demon king", "himme"], "frieren anime art"),
        # === Oshi no Ko ===
        (["oshi no ko", "oshinoko", "aqua", "ruby", "kana", "akane", "mem cho", "ai hoshino", "idol"], "oshi no ko anime art"),
        # === Kaiju No. 8 ===
        (["kaiju", "kaijuu", "kafka", "mina", "reno", "hoshino", "defense force", "kaiju no 8"], "kaiju no 8 anime key art"),
        # === Witch Hat Atelier ===
        (["witch hat", "atelier", "tongari boushi", "coco", "qifrey", "agott", "tetia", "olruggio"], "witch hat atelier anime art"),
        # === Wistoria ===
        (["wistoria", "wand and sword", "will serfort", "elfaria", "colette", "workshop"], "wistoria wand sword anime art"),
        # === Farming Life in Another World ===
        (["farming life", "farming another world", "hiraku", "noa", "ru", "boulder", "bear cub"], "farming life another world anime art"),
        # === Blue Lock ===
        (["blue lock", "bluelock", "isagi", "yuki", "nagi", "kunigami", "chigiri", "barou", "rin itoshi", "sae itoshi", "ego jinpachi", "blue lock man"], "blue lock anime key art"),
        # === Classroom of the Elite ===
        (["classroom elite", "youzitsu", "ayanokoji", "kiyotaka", "kei", "suzune", "honami", "koenji", "ryuen", "sakurako"], "classroom elite anime key art"),
        # === Kaguya-sama: Love is War ===
        (["kaguya", "love is war", "shinomiya", "miyuki shirogane", "chika", "yu ishigami", "miko", "hayasaka"], "kaguya sama love is war anime art"),
        # === That Time I Got Reincarnated as a Slime ===
        (["tensei", "slime", "tensura", "rimuru", "tempest", "benimaru", "shion", "diablo", "milim", "veldora", "shizu", "hinata", "guy crimson"], "tensura slime anime key art"),
        # === Overlord ===
        (["overlord", "ainz ooal", "satoru", "albedo", "shalltear", "demiurge", "cocytus", "sebas", "pandora actor", "nazarick", "guardian"], "overlord anime key art"),
        # === Bocchi the Rock ===
        (["bocchi", "bocchi rock", "hitori gotoh", "kita", "ryo", "nijika", "kessoku band"], "bocchi the rock anime art"),
        # === Hell's Paradise ===
        (["hell paradise", "jigokuraku", "gabimaru", "sagiri", "yuzuriha", "shugen", "chobe", "rantetsu", "tenza", "horai", "tensen"], "hell paradise anime key art"),
        # === Sakamoto Days ===
        (["sakamoto days", "sakamoto", "shin", "lu", "osaragi", "nagumo", "kindaka", "order"], "sakamoto days anime key art"),
        # === Wind Breaker ===
        (["wind breaker", "haruka sakura", "akihiko", "kyotaro", "kiryu", "furin", "bofurin"], "wind breaker anime key art"),
        # === Alya Sometimes Hides Her Feelings in Russian ===
        (["alya", "russian", "masachika", "kuze", "mariya", "yuki"], "alya russian anime art"),
        # === Makeine: Too Many Losing Heroines ===
        (["makeine", "losing heroine", "kazuhiko", "anna", "remon", "shikiya"], "makeine too many losing heroines anime art"),
        # === Shangri-La Frontier ===
        (["shangri frontier", "shangrila frontier", "rakuro", "sunraku", "psyger-0", "arthur", "thermite"], "shangri la frontier anime key art"),
        # === Dungeon Meshi / Delicious in Dungeon ===
        (["dungeon meshi", "delicious dungeon", "laios", "marcille", "chilchuck", "senshi", "izutsumi", "falin", "thistle"], "dungeon meshi anime art"),
        # === Mushoku Tensei ===
        (["mushoku tensei", "mushoku", "rudeus", "roxy", "eris", "ghislaine", "sylphie", "orsted", "hitogami", "dead end"], "mushoku tensei anime key art"),
        # === Black Clover ===
        (["black clover", "asta", "yuno", "noelle", "yami", "jack", "finral", "luck", "magna", "zora", "licht", "demon king", "clover kingdom", "spade kingdom", "diamond kingdom"], "black clover anime key art"),
        # === Fate ===
        (["fate", "stay night", "fgo", "fate series", "gilgamesh", "artoria", "saber", "shirou", "rin", "sakura", "kirei", "emiya", "archer", "cu chulainn", "merlin", "jeanne", "mash", "heroic spirit", "command seal", "holy grail", "chaldea"], "fate anime key art"),
        # === Sword Art Online ===
        (["sword art online", "kirito", "asuna", "sinon", "leafa", "lizbeth", "silica", "kayaba", "akihiko", "heathcliff", "alicization", "underworld", "eugeo", "admin"], "sword art online figure"),
        # === JoJo ===
        (["jojo", "joestar", "jotaro", "dio", "giorno", "joseph", "kira", "kars", "diavolo", "polnareff", "stand", "star platinum", "za warudo", "gold experience", "golden wind", "phantom blood", "battle tendency", "stardust crusaders", "diamond unbreakable", "stone ocean", "steel ball run"], "jojo bizarre adventure figure"),
        # === Code Geass ===
        (["code geass", "lelouch", "c.c.", "suzaku", "kallen", "zero", "suzaku kurugui", "suzaku kururugi", "euphemia", "nunnally", "charles", "schnizel", "cornelia", "guilford", "orange", "geass", "knightmare", "black knights", "britannia"], "code geass figure"),
        # === Steins;Gate ===
        (["steins gate", "steinsgate", "okabe", "kurisu", "mayuri", "daru", "moeka", "luka", "feris", "braun", "el psy congroo", "world line", "divergence", "sern", "future gadget"], "steins gate anime key art"),
        # === AOT / Gaming ===
        (["clair obscur", "clairobscur"], "clair obscur game poster"),
        (["elden ring", "beckoning", "tarnished", "lands between"], "elden ring poster"),
        (["cyberpunk", "night city", "johnny silverhand"], "cyberpunk 2077 art"),
        (["black myth wukong", "wukong"], "black myth wukong poster"),
        (["god of war", "kratos", "atreus"], "god of war poster"),
        (["spider man", "spiderman", "miles morales", "peter parker"], "spider man ps5 art"),
        (["ghost of tsushima", "tsushima", "jin sakai"], "ghost of tsushima art"),
        (["baldur gate", "baldur's gate", "bg3"], "baldur gate 3 poster"),
        (["red dead", "redemption", "rdr2", "arthur morgan"], "red dead redemption 2 poster"),
        (["starfield"], "starfield spaceship art"),
        (["helldivers", "super earth", "democracy"], "helldivers 2 poster"),
        (["lies of p", "krat"], "lies of p poster"),
        (["armored core", "raven", "621"], "armored core mech art"),
        (["dragons dogma", "dragon's dogma", "arisen"], "dragons dogma 2 art"),
        (["hogwarts legacy", "hogwarts"], "hogwarts legacy dark art"),
        (["palworld", "pals"], "palworld monster art"),
        (["uncharted", "nathan drake"], "uncharted treasure hunter art"),
        (["zelda", "breath of wild", "tears of kingdom", "link", "hyrule"], "zelda art poster"),
        # === Dr. Stone ===
        (["dr stone", "dr.stone", "drstone", "senku", "kohaku", "chrome", "tsukasa", "gen asagiri", "why-man", "whyman", "medusa", "petrification", "science future"], "dr stone anime key art"),

        # === Anime news / industry ===
        (["crunchyroll", "anime expo", "convention", "anime nyc", "anime expo", "comic con"], "anime convention crowd"),
        (["manga", "comic", "graphic novel", "shonen jump", "jump", "shueisha", "kodansha", "square enix", "weekly shonen"], "manga display bookshelf"),
        (["cosplay"], "cosplay anime event"),
        (["film", "movie", "theatrical", "live-action"], "anime cinema premiere"),
        (["voice actor", "seiyuu", "voice actress"], "voice actor microphone recording studio"),
        (["studio", "animation studio", "production", "kyoto animation", "ufotable", "bones", "madhouse", "mappa", "toei", "wit studio", "production ig", "a-1 pictures", "cloverworks", "trigger", "science saru", "kinema citrus"], "animation studio workspace"),
        (["merch", "figure", "action figure", "statue", "nendroid", "figma", "scale figure", "trading card", "art book"], "anime key art collection shelf"),
        (["streaming", "netflix", "hulu", "prime video", "hidive", "funimation", "crunchyroll"], "streaming anime watch screen"),
        (["collectible", "limited edition", "exclusive", "pre-order", "rerun"], "anime merchandise display"),
        (["video game", "rpg", "jrpg", "open world"], "japanese video game poster"),
        (["soundtrack", "ost", "opening", "ending", "theme song", "ost album"], "musical instrument headphones"),

        # === Type-specific topics ===
        (["season", "upcoming", "anticipated", "summer", "winter", "fall", "spring"], "japanese anime key art"),
        (["award", "critics", "anime of the year", "best", "ranking", "ranked", "top 10", "watchlist", "recommend"], "trophy award ceremony"),
        (["boop", "boost of", "boost", "opening on", "crunchyroll"], "anime streaming on laptop"),
        (["interview", "talk", "creator"], "interview microphone japan"),
    ]
    for patterns, query in rules:
        if any(_keyword_in_text(p, t) for p in patterns):
            return query

    keywords = _extract_keywords(title)
    if keywords:
        return f"{keywords} anime key art"
    # Ultimate fallback — still better than "anime convention japan"
    return "anime key art illustration"


def attribution_line(image: StockImage) -> str:
    """Return an attribution line for a stock image.

    Args:
        image: The stock image.

    Returns:
        Attribution text.
    """
    labels = {
        "pexels": "Pexels",
        "pixabay": "Pixabay",
        "unsplash": "Unsplash",
        "openverse": "Openverse",
    }
    label = labels.get(image.source, image.source.title())
    return f"📷 Photo: {image.photographer} on {label}"
