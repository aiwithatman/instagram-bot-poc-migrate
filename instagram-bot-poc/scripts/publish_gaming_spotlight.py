"""Publish gaming spotlight feed posts (Elden Ring, Black Myth Wukong, etc.)."""

from __future__ import annotations

import argparse
import logging
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from src.client import InstagramAPIError, InstagramPublisher  # noqa: E402
from src.config import Settings  # noqa: E402
from src.content.image_gen import anime_news_card_pro  # noqa: E402
from src.content.rss import NewsItem  # noqa: E402
from src.media.hero_image import fetch_hero_for_title  # noqa: E402
from src.media.hosting import upload_to_imgbb  # noqa: E402
from src.media.image_reuse import count_prior_posts, fetch_fresh_stock_image  # noqa: E402
from src.publish_pipeline import DuplicateBlockedError, PublishMeta, publish_with_guards  # noqa: E402

GAMING: dict[str, dict] = {
    "elden_ring": {
        "title": "ELDEN RING — Still the GOAT Soulslike",
        "summary": (
            "FromSoftware's open-world masterpiece — brutal bosses, cryptic lore, "
            "and that feeling when you finally beat Malenia. Elden Ring still owns 2026 gaming timelines."
        ),
        "caption": """⚔️ ELDEN RING — Why We're Still Not Over It

Open world. Impossible bosses. Lore so deep you need a YouTube essay to understand it.

Elden Ring didn't just win GOTY — it changed how every soulslike gets made.

What's your hardest boss? 👇
Malenia? Radahn? Or something worse you discovered in the DLC?

#eldenring #fromsoftware #soulslike #gaming #gamer #gamingindia #pcgaming #ps5 #xbox #animecommunity

— Anime News Daily""",
        "stock_query": "elden ring tarnished knight golden armor dark fantasy battlefield",
        "category": "GAMING",
    },
    "elden_ring_mimic_veil": {
        "title": "ELDEN RING — Mimic's Veil is the Best Tool for Thin Beams",
        "summary": (
            "Game changer discovered: use Mimic's Veil on narrow beams and your movement "
            "changes to sliding instead of drifting — no more falling off!"
        ),
        "caption": """🎭 ELDEN RING — The Mimic's Veil Beam Hack You NEED to Know

You know those soul-crushing thin beams in catacombs and castles where one wrong step sends you plummeting?

Here's the secret: EQUIP THE MIMIC'S VEIL.

When you use it on a narrow beam, your character's motion CHANGES. Instead of the usual drift-and-fall-off walk, you enter a sliding movement that tracks perfectly along the beam. No more fighting the camera. No more controller-tossing deaths.

🟡 HOW IT WORKS:
• Equip Mimic's Veil (found in Stormveil Castle)
• Stand on the thin beam
• Use the item (6 FP)
• Your character mimics a nearby object → your movement becomes a controlled SLIDE
• Cross beams that were literally impossible before

This works because the disguise animation overrides your standard walking physics. Your character stops "balancing" and starts "sliding" — and sliding is way more stable on narrow surfaces.

I discovered this by accident and it changed EVERYTHING. Try it on the Divine Tower of Caelid beam runs. Thank me later.

Tag a Tarnished friend who needs to see this 🔥

#eldenring #eldenringhack #mimicsveil #fromsoftware #soulslike #gaming #gamingindia #eldenringtips #gamer #erdtree #shadowoftheerdtree
#animationcommunity
#animation

— Anime News Daily""",
        "stock_query": "elden ring golden armor tarnished dark fantasy cathedral beams",
        "local_image": "output/game_art/elden_ring_ss2.jpg",
        "category": "GAMING",
    },
    "elden_ring_facts": {
        "title": "ELDEN RING — 5 Fun Facts You Missed",
        "summary": (
            "Hidden lore, cut content, developer secrets — "
            "Elden Ring's world is deeper than you think. Here are 5 facts that blew our minds."
        ),
        "caption": """🗡️ ELDEN RING — 5 Fun Facts You Probably Missed

1️⃣ Malenia was originally going to have a third phase — cut content reveals a rot goddess form that never made it.

2️⃣ Torrent's name comes from Japanese "tōrē" (wind) — he's literally a spirit of the wind.

3️⃣ The Tarnished are canonically undead — you're not reviving, you're returning. Death is a suggestion.

4️⃣ Godwyn's corpse is still alive under the capital — his flesh grows through the roots of the Erdtree.

5️⃣ Miyazaki confirmed the "age of stars" ending is the TRUE ending — Ranni's path is canon.

Which fact surprised you most? 👇
Tag a fellow Tarnished!

#eldenring #eldenringlore #fromsoftware #soulslike #gaming #gamer #eldenringfacts #gamingindia
#eldenringcommunity
#animationcommunity
#animation

— Anime News Daily""",
        "stock_query": "elden ring cathedral divine tower dark souls fantasy art",
        "category": "GAMING",
    },
    "black_myth_wukong": {
        "title": "BLACK MYTH: WUKONG — Peak Mythology Gaming",
        "summary": (
            "Game Science delivered a AAA Journey to the West — Sun Wukong's staff, "
            "stunning Chinese mythology, and combat that feels like a playable anime epic."
        ),
        "caption": """🐵 BLACK MYTH: WUKONG — Gaming Meets Legend

Sun Wukong. The staff. The transformations. The boss rush of Chinese mythology.

This isn't just a game — it feels like watching a myth unfold in real time.

Have you finished it? Rate it 1–10 👇

Tag a friend who needs to play this!

#blackmythwukong #wukong #gaming #gamer #gamingindia #pcgaming #ps5 #journeytothewest #animecommunity #indiegaming

— Anime News Daily""",
        "stock_query": "sun wukong monkey king jade staff chinese mythology temple",
        "category": "GAMING",
    },
    "god_of_war_laufey": {
        "title": "GOD OF WAR — Laufey's Legacy",
        "summary": (
            "Faye — Laufey the Just — shaped all of Ragnarök before Kratos and Atreus ever left home. "
            "Her ashes, her secrets, and the path she carved through Norse prophecy remain the emotional core of God of War."
        ),
        "caption": """🪓 GOD OF WAR — Remembering Laufey

Laufey the Just. Faye. The warrior who chose peace — and left a trail that changed gods, giants, and fate itself.

Her story hits harder every replay. Who else still thinks about that mountain carving? 👇

Tag someone who cried during the boat scene 🛶

#godofwar #gow #laufey #kratos #atreus #gaming #gamer #gamingindia #ps5 #norse #animecommunity

— Anime News Daily""",
        "stock_query": "god of war norse snowy mountains warrior axe mythology",
        "category": "GAMING",
    },
    "assassins_creed_shadows": {
        "title": "ASSASSIN'S CREED SHADOWS — What We Know",
        "summary": (
            "Feudal Japan setting, dual protagonists Naoe (shinobi) and Yasuke (samurai), "
            "dynamic seasons, destructible environments — Ubisoft's biggest AC since Odyssey drops soon."
        ),
        "caption": """🗡️ ASSASSIN'S CREED SHADOWS — The Hype is Real
Feudal Japan. Two warriors. One brotherhood.
Naoe's stealth meets Yasuke's brute force in the most ambitious AC in years.
Dynamic seasons change the map. Destructible environments. Parkour that actually works.
Are you team shinobi or samurai? 👇
Tag a friend who's been waiting for Japan AC since 2007! 🏯
#assassinscreed #acshadows #ubisoft #gaming #gamer #gamingindia #pcgaming #ps5 #feudaljapan #naoe #yasuke

— Anime News Daily""",
        "stock_query": "assassins creed shadows feudal japan samurai stealth shinobi",
        "category": "GAMING",
    },
    "clair_obscur": {
        "title": "CLAIR OBSCUR: EXPEDITION 33 — Characters We Love",
        "summary": (
            "Sandfall Interactive's stunning turn-based RPG — a painterly world where "
            "Gustave, Maël, Sciel, and the Expedition 33 crew fight the Paintress's apocalypse. "
            "Who's your favorite?"
        ),
        "caption": """🎨 CLAIR OBSCUR: EXPEDITION 33 — The Year's Most Beautiful RPG
Sandfall Interactive delivered something special — a turn-based RPG that looks like a moving oil painting.
The Paintress erases humanity one year at a time. Expedition 33 is humanity's last hope.
Gustave's resolve. Maël's mystery. Sciel's heart. The whole cast is unforgettable.
Who's your favorite Expedition 33 character? 👇
#clairobscur #expedition33 #sandfallinteractive #gaming #rpg #gamer #gamingindia #ps5 #xbox #turnbasedrpg

— Anime News Daily""",
        "stock_query": "clair obscur expedition 33 rpg painterly fantasy art",
        "category": "GAMING",
    },
    "cyberpunk_2077": {
        "title": "CYBERPUNK 2077 — Night City Never Sleeps",
        "summary": (
            "CD Projekt Red's comeback story. From rocky launch to one of the best RPGs ever — "
            "Cyberpunk 2077 with Phantom Liberty is a must-play in 2026."
        ),
        "caption": """🔷 CYBERPUNK 2077 — Night City Still Owns 2026
From disaster to masterpiece — CDPR rebuilt Cyberpunk into the game we always deserved.
Phantom Liberty's spy thriller story. Dogtown's chaos. And Johnny Silverhand being Johnny Silverhand.
Street kid, corpo, or nomad — which life path did you pick? 👇

#cyberpunk2077 #nightcity #phantomliberty #cdpr #gaming #rpg #gamingindia #ps5 #pcgaming

— Anime News Daily""",
        "stock_query": "cyberpunk 2077 night city neon futuristic blade runner",
        "category": "GAMING",
    },
    "baldurs_gate_3": {
        "title": "BALDUR'S GATE 3 — The RPG That Changed Everything",
        "summary": (
            "Larian Studios made the definitive CRPG. 17,000 endings, infinite possibilities, "
            "and the most unhinged community in gaming."
        ),
        "caption": """🎲 BALDUR'S GATE 3 — 17,000 Endings and Still Finding New Ones
Larian broke the mold. Every decision matters. Every run is different.
Who did you romance? Which Dark Urge choices did you make? Did you save or destroy the grove?
The fact that we're STILL discovering new content in 2026 says it all.

#baldursgate3 #bg3 #larianstudios #dnd #rpg #gaming #gamingindia #crpg #goty

— Anime News Daily""",
        "stock_query": "baldur's gate 3 fantasy rpg dnd characters party adventure",
        "category": "GAMING",
    },
    "ghost_of_tsushima": {
        "title": "GHOST OF TSUSHIMA — The Samurai World We Needed",
        "summary": (
            "Sucker Punch's open-world samurai epic — stunning visuals, lethal combat, "
            "and Jin Sakai's journey from samurai to ghost."
        ),
        "caption": """🗡️ GHOST OF TSUSHIMA — Still the Best Samurai Game
Jin Sakai's story of honor vs. survival. The wind as your guide. Combat so satisfying it ruined other games.
Iki Island expansion. The multiplayer legends mode. And that ending that still hurts.
Honor died on the beach. What did you choose? 👇

#ghostoftsushima #jinsakai #suckerpunch #samurai #gaming #gamingindia #ps5 #opencity

— Anime News Daily""",
        "stock_query": "ghost of tsushima samurai jin sakai feudal japan bamboo forest",
        "category": "GAMING",
    },
    "rdr2": {
        "title": "RED DEAD REDEMPTION 2 — Arthur Morgan's Legacy",
        "summary": (
            "Rockstar's magnum opus — the most detailed open world ever made. "
            "Arthur's redemption arc is gaming's greatest story."
        ),
        "caption": """🤠 RED DEAD REDEMPTION 2 — Still the Gold Standard
A game that makes you slow down, breathe, and live in its world.
Arthur Morgan's journal. The camp conversations. The hunting. The fishing. THAT ending.
No game has come close to this level of detail in 2026.
Did you play high or low honor? 👇

#rdr2 #reddeadredemption #arthurmorgan #rockstar #gaming #opencity #gamingindia #western

— Anime News Daily""",
        "stock_query": "red dead redemption 2 cowboy arthur morgan wild west landscape",
        "category": "GAMING",
    },
    "sekiro": {
        "title": "SEKIRO — The Hardest Game Ever Made",
        "summary": (
            "FromSoftware's parry-based masterpiece. No summons, no grinding — just you, "
            "your sword, and the most satisfying combat system ever created."
        ),
        "caption": """⚔️ SEKIRO — Hesitation is Defeat
The only FromSoftware game where you can't grind your way to victory.
Master the parry. Learn the rhythm. Deflect everything — including lightning.
Isshin the Sword Saint is still the hardest boss in gaming history.
How many tries did Isshin take you? 👇

#sekiro #shadowsdietwice #fromsoftware #wolf #isshin #gaming #soulslike #gamingindia

— Anime News Daily""",
        "stock_query": "sekiro wolf shinobi japanese temple bamboo forest katana",
        "category": "GAMING",
    },
    "stellar_blade": {
        "title": "STELLAR BLADE — Action Gaming at Its Finest",
        "summary": (
            "Shift Up's stylish action RPG — fluid combat, incredible visuals, "
            "and a soundtrack that goes harder than it has any right to."
        ),
        "caption": """⚡ STELLAR BLADE — The Sleeper Hit of 2024
Eve's journey to save humanity from the Naytiba is pure action gaming bliss.
The parry timing. The perfect dodge. The boss design. The BGM that turns every fight into a music video.
Lily's engineering. Adam's mystery. And that ending that leaves you wanting more.

#stellarblade #eve #shiftup #actionrpg #gaming #gamingindia #ps5 #stylishaction

— Anime News Daily""",
        "stock_query": "stellar blade eve action rpg sci fi neon futuristic warrior",
        "category": "GAMING",
    },
    "spider_man_2": {
        "title": "SPIDER-MAN 2 — The Best Superhero Game Ever",
        "summary": (
            "Insomniac's web-swinging masterpiece — two Spiders, one city, "
            "and the best Venom we've ever seen outside the comics."
        ),
        "caption": """🕷️ SPIDER-MAN 2 — Insomniac Did It Again
Miles and Peter. Kraven's hunt. Venom's rage. The symbiote suit corruption arc.
Web wings. Fast travel that's actually instant. And a story that hits HARD.
Who played better — Miles or Peter? And did you cry during THAT scene? 👇

#spiderman2 #spiderman #milesmorales #insomniac #marvel #gaming #gamingindia #ps5

— Anime News Daily""",
        "stock_query": "spider man miles morales peter parker new york city skyline",
        "category": "GAMING",
    },
    "witcher_3": {
        "title": "THE WITCHER 3 — Still the King of RPGs",
        "summary": (
            "CDPR's open-world RPG classic — Geralt's hunt for Ciri through "
            "a war-torn continent of monsters, politics, and heart-wrenching choices."
        ),
        "caption": """🐺 THE WITCHER 3 — Winds Howling... Still the GOAT
Blood and Wine alone is better than most full games.
Gwent. The baron's story. Skellige's music. Toussaint's beauty. And every single side quest feeling meaningful.
Who did you end up with — Yen, Triss, or the path of solitude? 👇

#thewitcher3 #geralt #cirilla #cdpr #rpg #gaming #gamingindia #witcher #opencity

— Anime News Daily""",
        "stock_query": "the witcher 3 geralt white wolf medieval fantasy monster hunter",
        "category": "GAMING",
    },
    "re4_remake": {
        "title": "RESIDENT EVIL 4 REMAKE — Survival Horror Perfection",
        "summary": (
            "Capcom did the impossible — improved on a masterpiece. "
            "The del lago fight, the castle, the island — all reimagined flawlessly."
        ),
        "caption": """🧟 RESIDENT EVIL 4 REMAKE — Where Do We Even Start?
Leon's back. The ganados are smarter. The parry mechanic changes everything.
Separate Ways with Ada. Mercenaries mode. VR mode. And Ashley being an actual character now.
Best remake ever made? Or best game ever made? Discuss 👇

#residentevil4 #re4remake #leonkennedy #capcom #survivalhorror #gaming #gamingindia

— Anime News Daily""",
        "stock_query": "resident evil 4 remake leon kennedy survival horror village ganado",
        "category": "GAMING",
    },
    "final_fantasy_rebirth": {
        "title": "FINAL FANTASY VII REBIRTH — The Gold Saucer Awaits",
        "summary": (
            "Square Enix's open-world FF7 continuation — the journey across the Planet, "
            "Queen's Blood, Chocobo racing, and a story that redefines fate."
        ),
        "caption": """⭐ FINAL FANTASY VII REBIRTH — The Gold Standard for Remakes
An open world that respects your time. Combat that blends action and strategy perfectly.
Queen's Blood is the best minigame since Gwent. And the Gongaga reactor sequence is PEAK gaming.
Aerith's theme still makes us emotional. Cloud's hair still defies physics.

#ff7rebirth #finalfantasy #cloudstrife #tifa #aerith #squareenix #rpg #gaming #gamingindia

— Anime News Daily""",
        "stock_query": "final fantasy vii rebirth cloud strife fantasy adventure chocobo",
        "category": "GAMING",
    },
}


def main() -> int:
    load_dotenv(ROOT / ".env")
    logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")

    parser = argparse.ArgumentParser(description="Publish gaming spotlight post")
    parser.add_argument("--slug", choices=list(GAMING), required=True)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument(
        "--force-duplicate",
        action="store_true",
        help="Publish even if same topic was posted recently",
    )
    args = parser.parse_args()

    entry = GAMING[args.slug]
    pexels = os.getenv("PEXELS_API_KEY", "").strip()
    pixabay = os.getenv("PIXABAY_API_KEY", "").strip()
    unsplash = os.getenv("UNSPLASH_ACCESS_KEY", "").strip()
    settings = Settings.from_env(require_meta=not args.dry_run)

    hero_bytes: bytes | None = None
    hero_source = "none"
    hero_label = entry["stock_query"]
    image_ids: list[str] = []

    local_image = entry.get("local_image")
    if local_image:
        img_path = ROOT / local_image
        if img_path.exists():
            hero_bytes = img_path.read_bytes()
            hero_source = "local"
            hero_label = img_path.stem
            logging.info("Using local hero image: %s", img_path)
    try:
        if hero_bytes is None:
            stock, image_id = fetch_fresh_stock_image(
                entry["stock_query"],
                pexels_api_key=pexels,
                pixabay_api_key=pixabay,
                unsplash_access_key=unsplash,
                start_index=count_prior_posts(f"gaming:{args.slug}"),
            )
            hero_bytes = stock.image_bytes
            hero_source = stock.source
            hero_label = stock.query
            image_ids = [image_id]
            logging.info("Fresh hero from %s: %s (%s)", stock.source, stock.query, image_id)
    except Exception as exc:
        logging.warning("Stock hero failed (%s)", exc)

    item = NewsItem(title=entry["title"], summary=entry["summary"], link="", published="")
    image_bytes = anime_news_card_pro(
        item,
        brand=settings.ig_brand_name,
        category=entry["category"],
        featured_image_bytes=hero_bytes,
    )

    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = ROOT / "output" / f"gaming_{args.slug}_{stamp}.jpg"
    out_path.write_bytes(image_bytes)
    print(f"Image saved: {out_path}")

    if args.dry_run:
        print("Dry run — not publishing.")
        return 0

    image_url = upload_to_imgbb(image_bytes, api_key=settings.imgbb_api_key, name=out_path.stem)
    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    try:
        result = publish_with_guards(
            publisher,
            caption=entry["caption"],
            image_url=image_url,
            meta=PublishMeta(
                post_type="gaming",
                title=entry["title"],
                local_image=str(out_path),
                hero_source=hero_source,
                hero_label=hero_label,
                batch_key=f"gaming:{args.slug}",
                image_ids=tuple(image_ids),
            ),
            force_duplicate=args.force_duplicate,
        )
    except DuplicateBlockedError as exc:
        print(exc)
        return 1
    except (InstagramAPIError, TimeoutError) as exc:
        print(f"Publish failed: {exc}")
        return 1

    print(f"Published! media_id={result.media_id}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
