"""Run a gaming batch with randomized content: posts, carousels, and reels.

Each night picks 2-3 items from a rotating pool so the feed stays fresh.
Content types:
  - post:     1080×1080 fact-card with game screenshot
  - carousel: multi-slide character showcase
  - reel:     short video clip from game trailer (yt-dlp + blur stack)

Usage:
    python scripts/run_gaming_batch.py              # dry-run
    python scripts/run_gaming_batch.py --publish    # live publish
"""

from __future__ import annotations

import hashlib
import json
import logging
import os
import random
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv

from PIL import Image, ImageDraw, ImageFont, ImageOps

from src.client import InstagramPublisher
from src.config import Settings
from src.content.image_gen import anime_news_card_pro
from src.content.rss import NewsItem
from src.media.hosting import upload_to_imgbb
from src.media.image_reuse import fetch_fresh_stock_image
from src.media.video_hosting import host_video_public
from src.publish_pipeline import PublishMeta, publish_with_guards

load_dotenv(ROOT / ".env")
logging.basicConfig(level=logging.INFO, format="%(levelname)s  %(message)s")
logger = logging.getLogger(__name__)

CARD_SIZE = (1080, 1080)
GAME_ART = ROOT / "output" / "game_art"
GAMING_LOG = ROOT / "data" / "gaming_batch_log.json"

# ── Content Pool ────────────────────────────────────────────────────────

# Slugs already posted via other scripts (publish_gaming_spotlight.py etc.)
# so the batch should skip them until fresh content is added.
PREVIOUSLY_POSTED: set[str] = {
    "elden_ring_facts", "black_myth_wukong", "gta_series_facts",
    "kojima_facts", "alan_wake2_facts", "alan_wake_showcase",
    "elden_ring_gameplay", "gta_v_gameplay", "wukong_gameplay", "ds2_reveal",
    "clair_obscur_crew", "ac_shadows",
    "elden_ring", "elden_ring_mimic_veil",
    "god_of_war_laufey", "god_of_war_ragnarok_facts",
    "assassins_creed_shadows", "uncharted_4_facts_v1",
    "zelda_totk_facts_v1", "rdr2_facts", "final_fantasy_16_facts",
    "lies_of_p_facts", "baldurs_gate_3_facts", "hogwarts_legacy_facts",
    "ghost_tsushima_facts", "palworld_facts", "helldivers_2_facts",
    "cyberpunk_2077_facts", "starfield_facts", "dragons_dogma_2_facts",
    "sekiro_facts", "spider_man_2_facts", "armored_core_6_facts",
}

POSTS = {
    "elden_ring_facts": {
        "title": "ELDEN RING \u2014 5 Fun Facts You Missed",
        "summary": "Hidden lore, cut content, developer secrets \u2014 Elden Ring\u2019s world is deeper than you think.",
        "caption": (
            "5 ELDEN RING Fun Facts That Will Blow Your Mind \U0001f9f8\n\n"
            "1\ufe0f\u20e3 TORRENT means \u2018wind\u2019 in Japanese \u2014 the spectral steed\u2019s name is a poetic nod to speed.\n\n"
            "2\ufe0f\u20e3 MALENIA was nearly CUT CONTENT \u2014 FromSoft almost removed her boss fight due to difficulty concerns.\n\n"
            "3\ufe0f\u20e3 THE LANDS BETWEEN is only 1/3 of the total map \u2014 the rest was scrapped during development.\n\n"
            "4\ufe0f\u20e3 GODFREY is HOARAH LOUX \u2014 the first Elden Lord was a barbarian chieftain before Marika.\n\n"
            "5\ufe0f\u20e3 MOHG\u2019s SPEAR was meant for Miquella \u2014 the Lord of Blood\u2019s weapon was designed to be the Unalloyed Gold\u2019s tool.\n\n"
            "Which fact surprised you most? \U0001f447\n\n"
            "#eldenring #fromsoftware #eldenringfacts #gaming #rpg #eldenringlore"
        ),
        "category": "GAMING",
        "image_slug": "elden_ring_ss1",
    },
    "ac_shadows": {
        "title": "ASSASSIN\u2019S CREED SHADOWS \u2014 Naoe & Yasuke",
        "summary": "Feudal Japan, dual protagonists, dynamic seasons \u2014 the biggest AC since Odyssey. Here is Naoe the shinobi and Yasuke the samurai.",
        "caption": (
            "The wait for a Japan-set AC is finally over \u2014 and it delivers.\n\n"
            "NAOE: Shinobi master, swift and silent. Her parkour through Osaka Castle is a highlight.\n\n"
            "YASUKE: The legendary African samurai. His combat is brute force, unstoppable.\n\n"
            "Dynamic seasons change the map \u2014 spring blossoms hide traps, winter ice cracks underfoot.\n\n"
            "Who will you main? \U0001f447\n\n"
            "#assassinscreed #acshadows #naoe #yasuke #gaming #feudaljapan"
        ),
        "category": "GAMING",
        "image_slug": "ac_shadows_ss3",
    },
    "black_myth_wukong": {
        "title": "BLACK MYTH: WUKONG \u2014 5 Epic Facts",
        "summary": "China\u2019s first AAA game, based on Journey to the West, built in Unreal Engine 5 \u2014 a visual and cultural milestone.",
        "caption": (
            "5 Things You Didn\u2019t Know About Black Myth: Wukong \U0001f98a\n\n"
            "1\ufe0f\u20e3 INDIE BEGINNINGS \u2014 Game Science started with just 7 people. No publisher. All passion.\n\n"
            "2\ufe0f\u20e3 UNREAL ENGINE 5 SHOWCASE \u2014 One of the first games to ship on UE5 at this fidelity.\n\n"
            "3\ufe0f\u20e3 81 BOSSES \u2014 Not counting mini-bosses. Each is uniquely designed with roots in Chinese mythology.\n\n"
            "4\ufe0f\u20e3 4 MILLION PRE-ORDERS in China alone \u2014 broke regional records before launch.\n\n"
            "5\ufe0f\u20e3 SEQUEL CONFIRMED \u2014 The Black Myth universe is just getting started.\n\n"
            "Would you survive all 81 bosses? \U0001f447\n\n"
            "#blackmythwukong #wukong #gamescience #ue5 #gaming #jrpg #actionrpg"
        ),
        "category": "GAMING",
        "image_slug": "wukong_ss1",
    },
    "gta_series_facts": {
        "title": "GTA SERIES \u2014 5 Wild Facts",
        "summary": "From GTA 1 pixel-heists to GTA VI\u2019s Vice City rebirth \u2014 Rockstar\u2019s crime saga is packed with secrets.",
        "caption": (
            "Grand Theft Auto: 5 Facts That\u2019ll Blow Your Mind \U0001f4a5\n\n"
            "1\ufe0f\u20e3 GTA V made $1 BILLION in 3 days \u2014 faster than any movie in history at the time.\n\n"
            "2\ufe0f\u20e3 VICE CITY was nearly a MOBILE GAME \u2014 Rockstar considered a Java phone port in 2006.\n\n"
            "3\ufe0f\u20e3 SAN ANDREAS has a hidden JETPACK \u2014 the most famous cheat code easter egg in gaming.\n\n"
            "4\ufe0f\u20e3 GTA VI\u2019s map is reportedly 2\u00d7 the size of GTA V \u2014 with multiple cities.\n\n"
            "5\ufe0f\u20e3 THE ZEBRA in GTA V \u2014 a glitched NPC model that became a cult legend.\n\n"
            "Which GTA is YOUR favorite? \U0001f447\n\n"
            "#gta #gta5 #gtav #rockstar #vicecity #sanandreas #gaming #opencity"
        ),
        "category": "GAMING",
        "image_slug": "gta_screenshot_1",
    },
    "kojima_facts": {
        "title": "HIDEO KOJIMA \u2014 5 Mind-Bending Facts",
        "summary": "The man behind Metal Gear, Death Stranding, and the most auteur games ever made. Kojima\u2019s career is legendary.",
        "caption": (
            "Hideo Kojima: Gaming\u2019s Most Iconic Auteur \U0001f3ac\n\n"
            "1\ufe0f\u20e3 PSYCHO MANTIS reads your MEMORY CARD \u2014 in MGS1 he \u2018predicts\u2019 your save data. Mind = blown.\n\n"
            "2\ufe0f\u20e3 DEATH STRANDING was Kojima\u2019s \u2018walking simulator\u2019 revenge \u2014 and it won Game of the Year.\n\n"
            "3\ufe0f\u20e3 MGSV\u2019s HALLUCINATION WHALE \u2014 a hidden whale appears in the desert. Kojima magic.\n\n"
            "4\ufe0f\u20e3 KOJIMA founded his own STUDIO in 2015 \u2014 after 30 years at Konami. Took 0 days off.\n\n"
            "5\ufe0f\u20e3 DEATH STRANDING 2 features a GUITAR-WIELDING robot \u2014 played by the designer of \u014ckami.\n\n"
            "What\u2019s your favorite Kojima moment? \U0001f447\n\n"
            "#hideo #kojima #metalgearsolid #deathstranding #konami #mgs #gaminglegends"
        ),
        "category": "GAMING",
        "image_slug": "ds_screenshot_1",
    },
    "alan_wake2_facts": {
        "title": "ALAN WAKE 2 \u2014 5 Dark Secrets",
        "summary": "Remedy\u2019s survival horror masterpiece is packed with hidden details, meta narratives, and a musical number you won\u2019t forget.",
        "caption": (
            "Alan Wake 2: 5 Things That Make It a Masterpiece \U0001f4e1\n\n"
            "1\ufe0f\u20e3 IT WON GOTY 2023 \u2014 Against Baldur\u2019s Gate 3 and Spider-Man 2. Remedy\u2019s risk paid off.\n\n"
            "2\ufe0f\u20e3 THE MUSICAL EPISODE \u2014 \u2018Herald of Darkness\u2019 is one of the most bonkers, brilliant sequences in gaming history.\n\n"
            "3\ufe0f\u20e3 SAGA\u2019s MIND PLACE \u2014 A 3D menu where you solve cases by pinning clues. Genius game design.\n\n"
            "4\ufe0f\u20e3 ALAN\u2019s WRITER\u2019S ROOM \u2014 Rewrite the story to change reality. The meta-commentary on game writing is chef\u2019s kiss.\n\n"
            "5\ufe0f\u20e3 REMEDY CONNECTED UNIVERSE \u2014 AW2 is full of Control references, setting up a shared Remedyverse.\n\n"
            "Did you catch all the Control easter eggs? \U0001f447\n\n"
            "#alanwake2 #remedy #survivalhorror #alanwake #control #remedyverse #gaming #horrorgaming"
        ),
        "category": "GAMING",
        "image_slug": "alan_wake2_ss1",
    },
    "cyberpunk_2077_facts": {
        "title": "CYBERPUNK 2077 \u2014 5 Wild Facts",
        "summary": "From a troubled launch to the best comeback in gaming history \u2014 CDPR\u2019s Night City saga is legendary.",
        "caption": (
            "5 Cyberpunk 2077 Facts That Will Blow Your Mind \U0001f4a1\n\n"
            "1\ufe0f\u20e3 KEANU REEVES improvised half of Johnny\u2019s lines \u2014 including the iconic \u2018You\u2019re breathtaking\u2019 moment.\n\n"
            "2\ufe0f\u20e3 NIGHT CITY has 6 DISTRICTS you barely see \u2014 Pacifica was supposed to be a full combat zone.\n\n"
            "3\ufe0f\u20e3 PHANTOM LIBERTY sold 5M copies in a week \u2014 the expansion saved the game\u2019s legacy.\n\n"
            "4\ufe0f\u20e3 THE GAME was originally THIRD PERSON \u2014 CDPR switched to first person 2 years before launch.\n\n"
            "5\ufe0f\u20e3 MISTY\u2019S tarot cards are ACTUAL predictions \u2014 each card placement foreshadows a story event.\n\n"
            "Which life path did you choose? \U0001f447\n\n"
            "#cyberpunk2077 #nightcity #phantomliberty #cdpr #gaming #rpg"
        ),
        "category": "GAMING",
        "image_slug": "cyberpunk_ss1",
        "stock_query": "cyberpunk 2077 night city neon futuristic blade runner",
    },
    "baldurs_gate_3_facts": {
        "title": "BALDUR\u2019S GATE 3 \u2014 5 Incredible Facts",
        "summary": "Larian\u2019s magnum opus \u2014 17,000 endings, a bear romance, and the most unhinged RPG community in gaming.",
        "caption": (
            "5 Baldur\u2019s Gate 3 Facts That Explain the Hype \U0001f3b2\n\n"
            "1\ufe0f\u20e3 17,000 ENDING VARIATIONS \u2014 Larian wrote more dialogue than the entire Harry Potter series.\n\n"
            "2\ufe0f\u20e3 THE BEAR ROMANCE went VIRAL \u2014 Halsin\u2019s bear scene was just a fraction of what Larian originally planned.\n\n"
            "3\ufe0f\u20e3 EVERY NPC can be TALKED TO \u2014 and they all have unique dialogue. Even the squirrels.\n\n"
            "4\ufe0f\u20e3 KARLACH\u2019s ENGINE was supposed to KILL HER \u2014 her story was rewritten based on player feedback.\n\n"
            "5\ufe0f\u20e3 DARK URGE was a LATE ADDITION \u2014 it was inspired by a dev\u2019s evil playthrough during testing.\n\n"
            "Who did you romance? \U0001f447\n\n"
            "#baldursgate3 #bg3 #larianstudios #rpg #dnd #gaming"
        ),
        "category": "GAMING",
        "image_slug": "bg3_ss1",
        "stock_query": "baldurs gate 3 fantasy rpg party dnd",
    },
    "ghost_tsushima_facts": {
        "title": "GHOST OF TSUSHIMA \u2014 5 Secrets Revealed",
        "summary": "Sucker Punch\u2019s samurai epic is full of hidden details \u2014 from Mongol accuracy to the wind mechanic\u2019s origin.",
        "caption": (
            "5 Ghost of Tsushima Secrets You Probably Missed \U0001f3ad\n\n"
            "1\ufe0f\u20e3 THE WIND was originally a BIRD \u2014 Sucker Punch changed it because playtesters kept shooting the bird.\n\n"
            "2\ufe0f\u20e3 MONGOL ARMOR is historically ACCURATE \u2014 the devs consulted actual historians for every stitch.\n\n"
            "3\ufe0f\u20e3 THE HAiku locations are REAL places \u2014 Sucker Punch mapped actual Japanese gardens.\n\n"
            "4\ufe0f\u20e3 JIN\u2019s HORSE name matters \u2014 your choice affects a cutscene in Act 2. Yes, \u2018that\u2019 cutscene.\n\n"
            "5\ufe0f\u20e3 LEGENDS MODE has a SECRET BOSS \u2014 the \u2018Eternal Rival\u2019 is only unlockable on Nightmare difficulty.\n\n"
            "Samurai or Ghost \u2014 which path did you pick? \U0001f447\n\n"
            "#ghostoftsushima #jinsakai #suckerpunch #samurai #gaming"
        ),
        "category": "GAMING",
        "image_slug": "ghost_ss1",
        "stock_query": "ghost of tsushima samurai japanese garden bamboo forest",
    },
    "sekiro_facts": {
        "title": "SEKIRO \u2014 5 Brutal Facts",
        "summary": "FromSoftware\u2019s parry-based masterpiece is the hardest game they ever made \u2014 and the most rewarding.",
        "caption": (
            "5 Sekiro Facts That Prove Hesitation IS Defeat \U0001f5e1\ufe0f\n\n"
            "1\ufe0f\u20e3 ISSHIN was added AFTER launch \u2014 the final boss was originally going to be a giant demon.\n\n"
            "2\ufe0f\u20e3 WOLF has a CANON name \u2014 it\u2019s just \u2018Wolf\u2019. No secret revealed. That IS the reveal.\n\n"
            "3\ufe0f\u20e3 THE LIGHTNING REVERSAL was a BUG \u2014 playtesters liked it so much they kept it as a feature.\n\n"
            "4\ufe0f\u20e3 GENICHIRO was DESIGNED to be easy \u2014 he\u2019s a skill-check, not a wall. Isshin is the wall.\n\n"
            "5\ufe0f\u20e3 SEKIRO has ZERO loading screens \u2014 even fast travel is seamless. FromSoft tech is unreal.\n\n"
            "How many tries for Isshin? \U0001f447\n\n"
            "#sekiro #shadowsdietwice #fromsoftware #wolf #gaming #soulslike"
        ),
        "category": "GAMING",
        "image_slug": "sekiro_ss1",
        "stock_query": "sekiro wolf shinobi japanese temple bamboo forest katana",
    },
    "rdr2_facts": {
        "title": "RED DEAD REDEMPTION 2 \u2014 5 Secrets",
        "summary": "Rockstar\u2019s magnum opus is the most detailed game ever made. These secrets will make you want to replay it.",
        "caption": (
            "5 RDR2 Secrets That Make It Unmatched \U0001f434\n\n"
            "1\ufe0f\u20e3 YOUR HORSE\u2019s testicles SHRINK in cold weather \u2014 Rockstar modeled horse anatomy down to the detail.\n\n"
            "2\ufe0f\u20e3 THE UFO is REAL \u2014 there\u2019s a crashed alien ship near Mount Shann with actual skeletons.\n\n"
            "3\ufe0f\u20e3 ARTHUR\u2019s JOURNAL is fully WRITTEN by hand \u2014 the devs wrote every page manually over 2 years.\n\n"
            "4\ufe0f\u20e3 NPCs have FULL DAILY ROUTINES \u2014 they wake, eat, work, sleep, and remember you if you rob them.\n\n"
            "5\ufe0f\u20e3 THE VAMPIER in Saint Denis \u2014 a serial killer you can only catch by reading hidden messages at night.\n\n"
            "High honor or low honor playthrough? \U0001f447\n\n"
            "#rdr2 #reddeadredemption #arthurmorgan #rockstar #gaming"
        ),
        "category": "GAMING",
        "image_slug": "rdr2_ss1",
        "stock_query": "red dead redemption 2 arthur morgan wild west cowboy landscape",
    },
    "spider_man_2_facts": {
        "title": "SPIDER-MAN 2 \u2014 5 Amazing Facts",
        "summary": "Insomniac\u2019s web-swinging masterpiece is packed with Marvel easter eggs and dev secrets.",
        "caption": (
            "5 Spider-Man 2 Facts That Will Amaze You \U0001f577\ufe0f\n\n"
            "1\ufe0f\u20e3 VENOM\u2019s DESIGN was inspired by the \u2018Ultimate Spider-Man\u2019 comic \u2014 all teeth, no suit.\n\n"
            "2\ufe0f\u20e3 THE WEB WINGS let you traverse the ENTIRE map \u2014 from the Financial District to Harlem without touching ground.\n\n"
            "3\ufe0f\u20e3 KRAVEN\u2019s VOICE actor is a MARVEL LEGEND \u2014 Jim Pirri voiced Wolverine in multiple animated series.\n\n"
            "4\ufe0f\u20e3 THE SUIT ABILITIES are NERFED from the first game \u2014 Insomniac wanted combat to feel more grounded.\n\n"
            "5\ufe0f\u20e3 THERE\u2019s a HIDDEN Spider-Verse reference \u2014 a specific graffiti wall in Harlem matches ITSV\u2019s art style.\n\n"
            "Miles or Peter \u2014 who\u2019s your main? \U0001f447\n\n"
            "#spiderman2 #spiderman #insomniac #marvel #gaming"
        ),
        "category": "GAMING",
        "image_slug": "spiderman_ss1",
        "stock_query": "spider man miles morales peter parker new york city skyline",
    },
    "starfield_facts": {
        "title": "STARFIELD \u2014 5 Mind-Blowing Facts",
        "summary": "Bethesda\u2019s space epic \u2014 1,000 planets, NASA-punk design, and a ship builder that eats hours.",
        "caption": (
            "5 Starfield Facts That Will Blow Your Mind \U0001f680\n\n"
            "1\ufe0f\u20e3 1,000 PLANETS to explore \u2014 each with unique flora, fauna, and POIs. You will never see them all.\n\n"
            "2\ufe0f\u20e3 NASA-PUNK aesthetic \u2014 Bethesda consulted real NASA engineers to design the ships and gear.\n\n"
            "3\ufe0f\u20e3 THE SHIP BUILDER is a game in itself \u2014 players have built Star Destroyers, the Enterprise, and a flying hot dog.\n\n"
            "4\ufe0f\u20e3 NEW GAME PLUS has a DARK SECRET \u2014 the Unity resets everything, but certain choices carry over in unexpected ways.\n\n"
            "5\ufe0f\u20e3 CONSTELLATION\u2019s real goal \u2014 the main quest takes you to the center of the universe. The ending is... philosophical.\n\n"
            "Which faction did you join? \U0001f447\n\n"
            "#starfield #bethesda #space #rpg #gaming"
        ),
        "category": "GAMING",
        "image_slug": "starfield_ss1",
        "stock_query": "starfield space nasa punk ship planet exploration bethesda",
    },
    "god_of_war_ragnarok_facts": {
        "title": "GOD OF WAR RAGNAROK \u2014 5 Epic Facts",
        "summary": "Santa Monica Studio\u2019s Norse epic \u2014 Kratos and Atreus face the end of the world in the greatest action game of 2022.",
        "caption": (
            "5 God of War Ragnarok Facts That Hit Different \U0001f5e1\ufe0f\n\n"
            "1\ufe0f\u20e3 THE ENTIRE GAME is ONE SHOT \u2014 no cuts, no loading screens. The camera never stops rolling.\n\n"
            "2\ufe0f\u20e3 KRAVOS originally had a DIFFERENT weapon \u2014 the Draupnir Spear was added late in development.\n\n"
            "3\ufe0f\u20e3 ATREUS was almost PLAYABLE in the 2018 game \u2014 cut for narrative reasons, expanded massively in Ragnarok.\n\n"
            "4\ufe0f\u20e3 THE IRONWOOD section was 2x LONGER \u2014 Santa Monica cut half of Atreus\u2019s Angrboda segment for pacing.\n\n"
            "5\ufe0f\u20e3 BROK\u2019s fate was a LATE REWRITE \u2014 a different major character was originally meant to die.\n\n"
            "Who was your favorite new character? \U0001f447\n\n"
            "#godofwar #ragnarok #kratos #atreus #santamonicastudio #gaming"
        ),
        "category": "GAMING",
        "image_slug": "gow_ragnarok_ss1",
        "stock_query": "god of war ragnarok kratos leviathan axe norse mythology",
    },
    "lies_of_p_facts": {
        "title": "LIES OF P \u2014 5 Soul-Crushing Facts",
        "summary": "Neowiz\u2019s Pinocchio soulslike \u2014 the best non-FromSoft Souls game ever made. And it is BRUTAL.",
        "caption": (
            "5 Lies of P Facts That Prove Geppetto Was the Villain \U0001f9fa\n\n"
            "1\ufe0f\u20e3 PINOCCHIO\u2019s LEGEND ARMS \u2014 each arm gives unique abilities. The Falcon Eyes arm changes your entire playstyle.\n\n"
            "2\ufe0f\u20e3 THE PUPPET KING\u2019s SECOND PHASE \u2014 one of the most heartbreaking boss reveals in gaming. Romeo deserved better.\n\n"
            "3\ufe0f\u20e3 EVERY BOSS has a WEAKNESS \u2014 certain weapons deal bonus damage. The Specter summon changes everything.\n\n"
            "4\ufe0f\u20e3 LIAR\u2019s QUEST \u2014 the more you lie, the more human you become. The game tracks every single lie you tell.\n\n"
            "5\ufe0f\u20e3 NG+ adds NEW QUARTZ upgrades \u2014 you can max multiple stats on repeat playthroughs.\n\n"
            "Did you get the Rise of P ending? \U0001f447\n\n"
            "#liesofp #neowiz #soulslike #pinocchio #gaming"
        ),
        "category": "GAMING",
        "image_slug": "lies_of_p_ss1",
        "stock_query": "lies of p pinocchio puppet soulslikes dark gothic steampunk",
    },
    "armored_core_6_facts": {
        "title": "ARMORED CORE 6 \u2014 5 Mecha Facts",
        "summary": "FromSoftware\u2019s mecha comeback \u2014 brutal customization, wall-jumping ACs, and a story that connects to the Soulsborne universe.",
        "caption": (
            "5 Armored Core 6 Facts That Mech-a Your Brain \U0001f916\n\n"
            "1\ufe0f\u20e3 AC6 is a PREQUEL \u2014 set before the original Armored Core. The Fires of Ibis are canon.\n\n"
            "2\ufe0f\u20e3 THE ASSAULT BOOST \u2014 wall-jumping, melee canceling, and infinite flight with proper energy management.\n\n"
            "3\ufe0f\u20e3 BALTEUS is the SKILL CHECK \u2014 the tutorial boss filters more players than Malenia. Git gud or get cooked.\n\n"
            "4\ufe0f\u20e3 HIDDEN PARTS \u2014 the best weapons are locked behind combat logs and arena ranks. Time to farm.\n\n"
            "5\ufe0f\u20e3 VOICE ACTOR CONNECTION \u2014 Ayre is voiced by the same actress as the Fire Keeper (Dark Souls 3).\n\n"
            "What\u2019s your AC build? \U0001f447\n\n"
            "#armoredcore6 #fromsoftware #mecha #ac6 #gaming"
        ),
        "category": "GAMING",
        "image_slug": "ac6_ss1",
        "stock_query": "armored core 6 mecha robot battle action fromsoftware",
    },
    "helldivers_2_facts": {
        "title": "HELLDIVERS 2 \u2014 5 Wild Facts",
        "summary": "Arrowhead\u2019s co-op shooter took over 2024 \u2014 managed democracy, friendly fire, and the most intense PvE in gaming.",
        "caption": (
            "5 Helldivers 2 Facts That Spread Managed Democracy \U0001f4a5\n\n"
            "1\ufe0f\u20e3 FRIENDLY FIRE is ALWAYS ON \u2014 your orbital strike can kill your whole squad. Team-killing is a feature, not a bug.\n\n"
            "2\ufe0f\u20e3 THE WAR is GAME MASTER-DRIVEN \u2014 Arrowhead has a Game Master who controls enemy spawns and major orders in real time.\n\n"
            "3\ufe0f\u20e3 EACH PLANET has UNIQUE CONDITIONS \u2014 fire tornadoes, blizzards, acid rain. The environment changes everything.\n\n"
            "4\ufe0f\u20e3 MECHS were CUT CONTENT \u2014 the EXO-45 Patriot Exosuit was planned for launch but delayed due to balancing.\n\n"
            "5\ufe0f\u20e3 THE COMMUNITY WON THE FIRST WAR \u2014 players collectively liberated 30+ planets in the first galactic war.\n\n"
            "For Super Earth! \U0001f447\n\n"
            "#helldivers2 #arrowhead #coop #shooter #gaming"
        ),
        "category": "GAMING",
        "image_slug": "helldivers2_ss1",
        "stock_query": "helldivers 2 sci fi soldier alien battle managed democracy",
    },
    "dragons_dogma_2_facts": {
        "title": "DRAGON\u2019S DOGMA 2 \u2014 5 Crazy Facts",
        "summary": "Capcom\u2019s open-world RPG is pure chaos \u2014 spontaneous possession, oxcart murder, and pawns that roast you constantly.",
        "caption": (
            "5 Dragon\u2019s Dogma 2 Facts That Are Peak Fantasy \U0001f409\n\n"
            "1\ufe0f\u20e3 THE SEEKER\u2019S TOKEN quest is IMPOSSIBLE \u2014 there are only 99 tokens for infinite players. Community trading is the only way.\n\n"
            "2\ufe0f\u20e3 PAWNS remember EVERYTHING \u2014 your pawn learns from your playstyle and gives advice. They also roast your choices.\n\n"
            "3\ufe0f\u20e3 THE OX CART is NOT fast travel \u2014 it\u2019s a guided tour through monster spawns. Harpies will yeet you off a cliff.\n\n"
            "4\ufe0f\u20e3 DYSPHORIA is REAL \u2014 the endgame city of Unmoored World changes completely based on your choices.\n\n"
            "5\ufe0f\u20e3 THE FINAL BOSS is THE SAME from Dragon\u2019s Dogma 1 \u2014 but the lead-up and lore context make it hit completely differently.\n\n"
            "The pawn system alone is GOTY material. \U0001f447\n\n"
            "#dragonsdogma2 #capcom #rpg #openworld #gaming"
        ),
        "category": "GAMING",
        "image_slug": "dragons_dogma2_ss1",
        "stock_query": "dragons dogma 2 arisen pawn fantasy medieval dragon rpg",
    },
    "final_fantasy_16_facts": {
        "title": "FINAL FANTASY XVI \u2014 5 Dominant Facts",
        "summary": "Square Enix\u2019s darkest FF yet \u2014 Eikon battles, Clive\u2019s revenge, and an M-Rated story that hits like a truck.",
        "caption": (
            "5 Final Fantasy XVI Facts That Are Absolute CINEMA \U0001f525\n\n"
            "1\ufe0f\u20e3 EIKON BATTLES cost as much as the ENTIRE GAME \u2014 the Titan Lost fight alone was as expensive as a full AAA indie game.\n\n"
            "2\ufe0f\u20e3 CLIVE was ORIGINALLY a SILENT protagonist \u2014 they added voice acting late and Ben Starr\u2019s performance became legendary.\n\n"
            "3\ufe0f\u20e3 THE HIDEOUT evolves over TIME \u2014 NPCs change dialogue every major story beat. Revisit the Hideaway often.\n\n"
            "4\ufe0f\u20e3 NO PARTY SYSTEM \u2014 you only control Clive. The companions fight on AI. It was controversial but the combat is peak.\n\n"
            "5\ufe0f\u20e3 THE DLC adds LEVIATHAN \u2014 the Rising Tide finally gives us the water Eikon fight everyone wanted.\n\n"
            "Best Eikon battle? \U0001f447\n\n"
            "#finalfantasy16 #ff16 #clive #squareenix #gaming"
        ),
        "category": "GAMING",
        "image_slug": "ff16_ss1",
        "stock_query": "final fantasy 16 clive eikon phoenix dark fantasy medieval",
    },
    "hogwarts_legacy_facts": {
        "title": "HOGWARTS LEGACY \u2014 5 Magical Facts",
        "summary": "Avalanche\u2019s open-world Harry Potter RPG \u2014 the most detailed Hogwarts ever built, with secrets in every corner.",
        "caption": (
            "5 Hogwarts Legacy Facts That Are Pure Magic \U0001f9d9\n\n"
            "1\ufe0f\u20e3 HOGWARTS took 5 YEARS to build \u2014 every moving stair, talking portrait, and hidden room was hand-crafted.\n\n"
            "2\ufe0f\u20e3 THE MAP ROOM is the CENTER of the castle \u2014 the entire Hogwarts layout was designed around this central hub.\n\n"
            "3\ufe0f\u20e3 YOUR WAND CHOICE MATTERS \u2014 different wand cores affect spell casting speed, not just aesthetics.\n\n"
            "4\ufe0f\u20e3 THE KELPIE in the BLACK LAKE \u2014 a completely optional creature with its own side quest. Most players missed it.\n\n"
            "5\ufe0f\u20e3 SEBASTIAN\u2019s STORY was SUPPOSED to be longer \u2014 his companion quest was cut by 40% but is still the best in the game.\n\n"
            "Hufflepuff has the best common room, change my mind. \U0001f447\n\n"
            "#hogwartslegacy #harrypotter #wizardingworld #rpg #gaming"
        ),
        "category": "GAMING",
        "image_slug": "hogwarts_legacy_ss1",
        "stock_query": "hogwarts castle magic harry potter wizarding world fantasy",
    },
    "palworld_facts": {
        "title": "PALWORLD \u2014 5 Insane Facts",
        "summary": "Pokemon with guns. But also a survival game, a factory simulator, and the most controversial hit of 2024.",
        "caption": (
            "5 Palworld Facts That Are Absurdly True \U0001f43d\n\n"
            "1\ufe0f\u20e3 25 MILLION players in ONE MONTH \u2014 fastest-selling game of 2024. Pocketpair was a 10-person studio.\n\n"
            "2\ufe0f\u20e3 PALS can be USED as GUNS \u2014 some Pals literally transform into weapons. The creativity is insane.\n\n"
            "3\ufe0f\u20e3 THE LEGAL DRAMA \u2014 Nintendo investigated. Palworld survived. The patent lawsuit is still ongoing in 2026.\n\n"
            "4\ufe0f\u20e3 THE BASE BUILDING is DEEP \u2014 fully automated production lines, breeding farms, and defense turrets.\n\n"
            "5\ufe0f\u20e3 THE FIRST RAID BOSS \u2014 Bellanoir was added post-launch. Multiplayer raids need a coordinated 4-player squad.\n\n"
            "Pocketpair or Nintendo \u2014 who was right? \U0001f447\n\n"
            "#palworld #pocketpair #survival #openworld #gaming"
        ),
        "category": "GAMING",
        "image_slug": "palworld_ss1",
        "stock_query": "palworld cute creatures open world survival crafting",
    },
    "uncharted_4_facts_v1": {
        "title": "UNCHARTED 4 \u2014 5 Thrilling Facts",
        "summary": "Naughty Dog\u2019s treasure-hunting masterpiece \u2014 Nate\u2019s final adventure, set-piece perfection, and the best ending in gaming.",
        "caption": (
            "5 Uncharted 4 Facts That Are Pure Adventure \U0001f3f4\n\n"
            "1\ufe0f\u20e3 THE ENTIRE GAME has NO LOADING SCREENS \u2014 the camera never cuts. From the first frame to the epilogue, it is one continuous shot.\n\n"
            "2\ufe0f\u20e3 NATHAN DRAKE was ALMOST KILLED OFF \u2014 Naughty Dog debated killing Nate at the end. The happy ending we got was a late rewrite.\n\n"
            "3\ufe0f\u20e3 THE JEEP CHASE was MOTION-CAPTURED \u2014 the entire Madagascar chase sequence was performed by real stunt drivers.\n\n"
            "4\ufe0f\u20e3 ELENA was ORIGINALLY NOT in the game \u2014 early drafts had Nate and Sam as the only duo. Fan feedback brought Elena back.\n\n"
            "5\ufe0f\u20e3 THE EPILOGUE time jump \u2014 15 years into the future, with Cassie as the next generation. Pure emotional devastation.\n\n"
            "Which Uncharted is your favorite? \U0001f447\n\n"
            "#uncharted4 #naughtydog #nathandrake #adventure #gaming"
        ),
        "category": "GAMING",
        "image_slug": "uncharted4_ss1",
        "stock_query": "uncharted 4 nathan drake treasure hunter jungle adventure",
    },
    "zelda_totk_facts_v1": {
        "title": "ZELDA: TEARS OF THE KINGDOM \u2014 5 Wild Facts",
        "summary": "Nintendo\u2019s magnum opus \u2014 Ultrahand chaos, the Depths, and the most creative game ever made. GOTY 2023.",
        "caption": (
            "5 Tears of the Kingdom Facts That Are Absolute Genius \U0001f9f0\n\n"
            "1\ufe0f\u20e3 ULTRABAND was A GLITCH \u2014 the physics engine naturally allowed object fusion. Nintendo turned a bug into a feature.\n\n"
            "2\ufe0f\u20e3 THE DEPTHS is as BIG as HYRULE\u2019s SURFACE \u2014 an entire mirror world underground with unique bosses and lore.\n\n"
            "3\ufe0f\u20e3 EVERY ROCK CAN BE ASCENDED THROUGH \u2014 the Ascend ability works on ANY ceiling. Yes, even inside dungeons.\n\n"
            "4\ufe0f\u20e3 THE DRAGONS are ZONAI \u2014 the three dragons (Naydra, Farosh, Dinraal) were ancient Zonai who ate Secret Stones.\n\n"
            "5\ufe0f\u20e3 THE MASTER SWORD is in the LIGHT DRAGON \u2014 it flies around Hyrule for the whole game. You can reach it early with enough stamina.\n\n"
            "What\u2019s the craziest thing you built? \U0001f447\n\n"
            "#tearsofthekingdom #zelda #nintendo #botw #gaming"
        ),
        "category": "GAMING",
        "image_slug": "totk_ss1",
        "stock_query": "zelda tears of the kingdom link hyrule fantasy nintendo",
    },
}

CAROUSELS = {
    "clair_obscur_crew": {
        "title": "Clair Obscur \u2014 Expedition 33 Crew",
        "brand": "CLAIR OBSCUR",
        "slides": [
            {
                "character": "GUSTAVE",
                "title": "Gustave \u2014 The Leader",
                "summary": "The stoic commander of Expedition 33. A warrior carrying the weight of every previous failed expedition. His resolve is unmatched.",
                "footer": "THE COMMANDER  \u2022  GUSTAVE",
                "image_slug": "clair_gustave",
            },
            {
                "character": "MA\u00cbL",
                "title": "Ma\u00ebl \u2014 The Mysterious",
                "summary": "Shrouded in secrets, Ma\u00ebl\u2019s past is as dark as the Paintress\u2019s magic. Is she ally, or something more?",
                "footer": "THE ENIGMA  \u2022  MA\u00cbL",
                "image_slug": "clair_maelle",
            },
            {
                "character": "SCIEL",
                "title": "Sciel \u2014 The Heart",
                "summary": "The youngest of the expedition, but the biggest heart. Sciel\u2019s hope keeps the crew going through the apocalypse.",
                "footer": "THE HOPE  \u2022  SCIEL",
                "image_slug": "clair_sciel",
            },
            {
                "character": "ESQUIE",
                "title": "Esquie \u2014 The Fierce",
                "summary": "A warrior forged in the Paintress\u2019s apocalypse. Esquie fights with unrestrained fury \u2014 every battle a masterpiece of desperation.",
                "footer": "THE FIERCE  \u2022  ESQUIE",
                "image_slug": "clair_esquie",
            },
            {
                "character": "THE PAINTRESS",
                "title": "The Paintress \u2014 The Villain",
                "summary": "She erases humanity one year at a time with her cursed paintbrush. Every stroke brings the end closer. The most unique villain design of 2026.",
                "footer": "THE ANTAGONIST  \u2022  PAINTRESS",
                "image_slug": "clair_paintress",
            },
        ],
        "caption": (
            "\U0001f3a8 CLAIR OBSCUR: EXPEDITION 33 \u2014 Meet the Crew\n\n"
            "Sandfall Interactive\u2019s most beautiful RPG \u2014 a world painted into apocalypse.\n\n"
            "1\ufe0f\u20e3 Gustave \u2014 The Commander\n"
            "2\ufe0f\u20e3 Ma\u00ebl \u2014 The Enigma\n"
            "3\ufe0f\u20e3 Sciel \u2014 The Heart\n"
            "4\ufe0f\u20e3 Esquie \u2014 The Fierce\n"
            "5\ufe0f\u20e3 The Paintress \u2014 The End\n\n"
            "Who\u2019s YOUR favorite? Drop your vote \U0001f447\n\n"
            "#clairobscur #expedition33 #sandfallinteractive #rpg #gaming #turnbasedrpg #gamingindia"
        ),
    },
    "alan_wake_showcase": {
        "title": "Alan Wake 2 \u2014 A Visual Journey",
        "brand": "ALAN WAKE 2",
        "slides": [
            {
                "character": "ALAN",
                "title": "Alan \u2014 The Writer",
                "summary": "Trapped in the Dark Place for 13 years. Alan writes his own reality to escape \u2014 but every word has a cost.",
                "footer": "THE WRITER  \u2022  ALAN",
                "image_slug": "alan_wake2_ss2",
            },
            {
                "character": "SAGA",
                "title": "Saga \u2014 The Agent",
                "summary": "An FBI agent with a gift. Saga\u2019s Mind Place is the most innovative game mechanic of the decade.",
                "footer": "THE AGENT  \u2022  SAGA",
                "image_slug": "alan_wake2_ss3",
            },
            {
                "character": "HERALD",
                "title": "Herald of Darkness",
                "summary": "The musical episode that broke gaming. A rock opera about Alan\u2019s struggle \u2014 and one of the best game moments ever.",
                "footer": "THE MUSICAL  \u2022  HERALD",
                "image_slug": "alan_wake2_ss1",
            },
            {
                "character": "DARK PLACE",
                "title": "The Dark Place",
                "summary": "Reality bends. Words become weapons. The Dark Place is the most visually stunning horror world since Silent Hill 2.",
                "footer": "THE NIGHTMARE  \u2022  DARK PLACE",
                "image_slug": "alan_wake2_ss4",
            },
        ],
        "caption": (
            "\U0001f4e1 ALAN WAKE 2 \u2014 A Masterclass in Atmosphere\n\n"
            "Remedy\u2019s survival horror masterpiece. Here are 4 slides:\n\n"
            "1\ufe0f\u20e3 Alan \u2014 The Writer\n"
            "2\ufe0f\u20e3 Saga \u2014 The Agent\n"
            "3\ufe0f\u20e3 Herald of Darkness\n"
            "4\ufe0f\u20e3 The Dark Place\n\n"
            "Which slide is your favorite? \U0001f447\n\n"
            "#alanwake2 #remedy #survivalhorror #alanwake #gaming"
        ),
    },
}

REELS = {
    "elden_ring_gameplay": {
        "title": "Elden Ring \u2014 Epic Boss Fight",
        "caption": (
            "Every boss in Elden Ring is a masterpiece of game design. Which one took YOU the most tries? \U0001f9f8\n\n"
            "#eldenring #fromsoftware #bossfight #gaming #rpg #soulslike"
        ),
        "url_override": "https://www.youtube.com/watch?v=E3Huy2cdih0",
        "trim_start_s": 30,
        "duration_s": 35,
    },
    "gta_v_gameplay": {
        "title": "GTA V \u2014 Police Chase Chaos",
        "caption": (
            "Los Santos never sleeps. Dodge, weave, and outrun the law in the most chaotic open world ever made. \U0001f698\u200d\u2728\n\n"
            "#gta5 #gtav #rockstar #policechase #opencity #gaming #sandbox"
        ),
        "url_override": "https://www.youtube.com/watch?v=YxDELyKkQA4",
        "trim_start_s": 10,
        "duration_s": 35,
    },
    "wukong_gameplay": {
        "title": "Black Myth Wukong \u2014 Official Trailer",
        "caption": (
            "Black Myth: Wukong is a visual masterpiece. Game Science delivered China\u2019s first AAA title and it is STUNNING. \U0001f98a\n\n"
            "#blackmythwukong #wukong #gamescience #ue5 #gaming #actionrpg"
        ),
        "url_override": "https://www.youtube.com/watch?v=uT6RZBz9ueM",
        "trim_start_s": 30,
        "duration_s": 35,
    },
    "ds2_reveal": {
        "title": "Death Stranding 2 \u2014 On the Beach",
        "caption": (
            "Kojima is back with Death Stranding 2: On the Beach. The guitar-wielding robot. The new Fragile. We are NOT ready. \U0001f30a\n\n"
            "#deathstranding2 #kojima #hideo #ds2 #gaming #ps5"
        ),
        "url_override": "https://www.youtube.com/watch?v=eT_A2gPhTIw",
        "trim_start_s": 30,
        "duration_s": 40,
    },
    "cyberpunk_2077_trailer": {
        "title": "Cyberpunk 2077 \u2014 Official Trailer",
        "caption": (
            "Night City is calling. From V to legend \u2014 the most immersive open world since GTA. Have you played Phantom Liberty? \U0001f4a1\n\n"
            "#cyberpunk2077 #nightcity #phantomliberty #cdpr #gaming #rpg"
        ),
        "url_override": "https://www.youtube.com/watch?v=8X2kIfS6c5s",
        "trim_start_s": 25,
        "duration_s": 35,
    },
    "baldurs_gate_3_trailer": {
        "title": "Baldur\u2019s Gate 3 \u2014 Epic Adventure",
        "caption": (
            "The most ambitious RPG of the decade. 17,000 ending variations. Larian Studios changed gaming forever. \U0001f3b2\n\n"
            "#baldursgate3 #bg3 #larianstudios #rpg #dnd #gaming"
        ),
        "url_override": "https://www.youtube.com/watch?v=1T22wNwAmTw",
        "trim_start_s": 30,
        "duration_s": 35,
    },
    "rdr2_trailer": {
        "title": "Red Dead Redemption 2 \u2014 The Wild West",
        "caption": (
            "Arthur Morgan\u2019s story is the greatest in gaming. The detail, the world, the ending \u2014 unmatched. \U0001f434\n\n"
            "#rdr2 #reddeadredemption #arthurmorgan #rockstar #gaming #western"
        ),
        "url_override": "https://www.youtube.com/watch?v=gmA6MrX81z4",
        "trim_start_s": 30,
        "duration_s": 35,
    },
    "sekiro_trailer": {
        "title": "Sekiro \u2014 Shadows Die Twice",
        "caption": (
            "Hesitation is defeat. FromSoftware\u2019s parry-based masterpiece is the toughest game they ever made. Prove me wrong. \U0001f5e1\ufe0f\n\n"
            "#sekiro #shadowsdietwice #fromsoftware #wolf #gaming #soulslike"
        ),
        "url_override": "https://www.youtube.com/watch?v=rXMX4YJ7Lks",
        "trim_start_s": 30,
        "duration_s": 35,
    },
    "ghost_tsushima_trailer": {
        "title": "Ghost of Tsushima \u2014 Samurai Epic",
        "caption": (
            "Jin Sakai\u2019s journey from samurai to ghost. Sucker Punch delivered the best open-world game on PS4. \U0001f3ad\n\n"
            "#ghostoftsushima #jinsakai #suckerpunch #samurai #gaming"
        ),
        "url_override": "https://www.youtube.com/watch?v=iqysmS4lxwQ",
        "trim_start_s": 25,
        "duration_s": 35,
    },
    "spiderman_2_trailer": {
        "title": "Spider-Man 2 \u2014 Web-Swinging Action",
        "caption": (
            "Miles and Peter. Kraven\u2019s hunt. Venom\u2019s rage. Insomniac delivered the best superhero game ever. \U0001f577\ufe0f\n\n"
            "#spiderman2 #spiderman #insomniac #marvel #gaming"
        ),
        "url_override": "https://www.youtube.com/watch?v=qIQ3xNqkVC4",
        "trim_start_s": 25,
        "duration_s": 35,
    },
    "witcher_3_trailer": {
        "title": "The Witcher 3 \u2014 Wild Hunt",
        "caption": (
            "Geralt\u2019s hunt for Ciri. The Bloody Baron. Skellige\u2019s music. Still the king of RPGs after all these years. \U0001f43a\n\n"
            "#thewitcher3 #geralt #cdpr #rpg #gaming"
        ),
        "url_override": "https://www.youtube.com/watch?v=ehjJ614QfeM",
        "trim_start_s": 25,
        "duration_s": 35,
    },
    "stellar_blade_trailer": {
        "title": "Stellar Blade \u2014 Stylish Action",
        "caption": (
            "Eve\u2019s fight against the Naytiba. The parry timing. The soundtrack. Shift Up\u2019s debut is a must-play. \u26a1\n\n"
            "#stellarblade #eve #shiftup #actionrpg #gaming"
        ),
        "url_override": "https://www.youtube.com/watch?v=h2hHzdc9F6E",
        "trim_start_s": 20,
        "duration_s": 35,
    },
    "god_of_war_ragnarok_trailer": {
        "title": "God of War Ragnarok \u2014 Epic Saga",
        "caption": (
            "Kratos and Atreus face the end of the world. The one-shot camera, the Leviathan Axe, the rage of a god. \U0001f5e1\ufe0f\n\n"
            "#godofwar #ragnarok #kratos #santamonicastudio #gaming"
        ),
        "url_override": "https://www.youtube.com/watch?v=2xTkH3O0M6k",
        "trim_start_s": 25,
        "duration_s": 35,
    },
    "starfield_trailer": {
        "title": "Starfield \u2014 NASA-Punk Space Epic",
        "caption": (
            "Bethesda\u2019s biggest game ever. 1,000 planets, infinite possibilities. What\u2019s your ship name? \U0001f680\n\n"
            "#starfield #bethesda #space #rpg #gaming"
        ),
        "url_override": "https://www.youtube.com/watch?v=pYqy2DSHI5Y",
        "trim_start_s": 25,
        "duration_s": 35,
    },
    "helldivers_2_trailer": {
        "title": "Helldivers 2 \u2014 Managed Democracy",
        "caption": (
            "The best co-op shooter of 2024. Friendly fire, orbital strikes, and the fight for Super Earth. \U0001f4a5\n\n"
            "#helldivers2 #arrowhead #coop #shooter #gaming"
        ),
        "url_override": "https://www.youtube.com/watch?v=iD2ssodrGxA",
        "trim_start_s": 20,
        "duration_s": 35,
    },
    "dragons_dogma_2_trailer": {
        "title": "Dragon\u2019s Dogma 2 \u2014 Arisen Awakens",
        "caption": (
            "Capcom\u2019s fantasy RPG is pure chaos. Spontaneous possession, pawn banter, and a dragon that steals your heart. \U0001f409\n\n"
            "#dragonsdogma2 #capcom #rpg #fantasy #gaming"
        ),
        "url_override": "https://www.youtube.com/watch?v=u3X3bBs0jiY",
        "trim_start_s": 25,
        "duration_s": 35,
    },
    "hogwarts_legacy_trailer": {
        "title": "Hogwarts Legacy \u2014 The Magic Begins",
        "caption": (
            "The Hogwarts we always dreamed of. Open-world, broom flight, and spells that feel incredible. \U0001f9d9\n\n"
            "#hogwartslegacy #harrypotter #wizardingworld #rpg #gaming"
        ),
        "url_override": "https://www.youtube.com/watch?v=BtyBjFhAuew",
        "trim_start_s": 25,
        "duration_s": 35,
    },
    "uncharted_4_trailer": {
        "title": "Uncharted 4 \u2014 A Thief\u2019s End",
        "caption": (
            "Nathan Drake\u2019s final adventure. Set-pieces, story, and character work that set the bar for action games. \U0001f3f4\n\n"
            "#uncharted4 #naughtydog #nathandrake #gaming"
        ),
        "url_override": "https://www.youtube.com/watch?v=hh5HV4iic1Y",
        "trim_start_s": 20,
        "duration_s": 35,
    },
    "zelda_totk_trailer": {
        "title": "Zelda: Tears of the Kingdom \u2014 Hyrule Awaits",
        "caption": (
            "The most creative game ever made. Ultrahand, Ascend, the Depths \u2014 Nintendo redefined open-world gaming. \U0001f9f0\n\n"
            "#tearsofthekingdom #zelda #nintendo #gaming"
        ),
        "url_override": "https://www.youtube.com/watch?v=u0AtMihCUP4",
        "trim_start_s": 25,
        "duration_s": 35,
    },
}

# ── Source detection (unchanged) ─────────────────────────────────────────

ACCEPTABLE_SOURCES = frozenset({
    "steam_screenshot", "steam_header", "ign_portrait",
    "game_art_local", "wikipedia_cover",
})

SOURCE_PATTERNS: dict[str, str] = {
    "elden_ring_ss": "steam_screenshot",
    "ac_shadows_ss": "steam_screenshot",
    "clair_obscur_ss": "steam_screenshot",
    "clair_gustave": "ign_portrait",
    "clair_maelle": "ign_portrait",
    "clair_sciel": "ign_portrait",
    "clair_esquie": "ign_portrait",
    "clair_paintress": "game_art_local",
    "ac_shadows_header": "steam_header",
    "clair_obscur_header": "steam_header",
    "elden_ring_header": "steam_header",
    "wukong": "steam_screenshot",
    "gta": "steam_screenshot",
    "ds_": "steam_screenshot",
    "mgsv": "steam_screenshot",
    "gta_screenshot": "steam_screenshot",
    "ds_screenshot": "steam_screenshot",
    "mgsv_screenshot": "steam_screenshot",
    "alan_wake": "wikipedia_cover",
    "cyberpunk": "steam_screenshot",
    "bg3": "steam_screenshot",
    "ghost_ss": "steam_screenshot",
    "sekiro_ss": "steam_screenshot",
    "rdr2_ss": "steam_screenshot",
    "spiderman": "steam_screenshot",
    "witcher_": "steam_screenshot",
    "stellar_blade": "steam_screenshot",
    "re4_": "steam_screenshot",
    "ff7_": "steam_screenshot",
    "starfield": "steam_screenshot",
    "gow_": "steam_screenshot",
    "lies_of_p": "steam_screenshot",
    "ac6_": "steam_screenshot",
    "helldivers": "steam_screenshot",
    "dragons_dogma": "steam_screenshot",
    "ff16_": "steam_screenshot",
    "hogwarts": "steam_screenshot",
    "palworld": "steam_screenshot",
    "uncharted": "steam_screenshot",
    "totk": "steam_screenshot",
}

PORTRAIT_SLUGS = frozenset({
    "clair_gustave", "clair_maelle", "clair_sciel",
    "clair_esquie", "clair_paintress",
})


def _detect_source(slug: str) -> str:
    for prefix, source in SOURCE_PATTERNS.items():
        if slug.startswith(prefix):
            return source
    return "unknown"


# ── Strict image reviewer (unchanged) ───────────────────────────────────

def strict_review_image(
    path: Path,
    slug: str | None = None,
    title: str = "",
    caption: str = "",
    is_carousel: bool = False,
) -> dict:
    source = _detect_source(slug or path.stem)
    img = Image.open(path)
    w, h = img.size
    size_kb = path.stat().st_size // 1024
    issues = []
    warnings = []

    if source == "unknown":
        issues.append(f"UNKNOWN SOURCE \u2014 slug \u2018{slug or path.stem}\u2019 not in SOURCE_PATTERNS")
    elif source not in ACCEPTABLE_SOURCES:
        issues.append(f"REJECTED SOURCE \u2018{source}\u2019 \u2014 not in whitelist")

    if w < 1080 and h < 1080:
        issues.append(f"Low resolution ({w}x{h}) \u2014 both dimensions below 1080")
    elif w < 600 or h < 600:
        issues.append(f"Low resolution ({w}x{h}) \u2014 one dimension below 600")

    if size_kb < 30:
        issues.append(f"Very small file ({size_kb} KB) \u2014 likely too low quality")
    if img.mode not in ("RGB", "RGBA"):
        issues.append(f"Unexpected mode: {img.mode}")

    slug_key = (slug or path.stem).replace(".jpg", "").replace(".png", "")
    if slug_key in PORTRAIT_SLUGS or source == "ign_portrait":
        ratio = w / h
        if ratio > 1.5:
            warnings.append(
                f"FACE CHECK: portrait is wide ({w}x{h}, ratio {ratio:.1f}:1) \u2014 "
                "center crop may cut off face. Use top-biased centering (0.5, 0.15)."
            )

    count_match = re.search(r'(\d+)\s*(Facts|Things|Reasons|Tips|Tricks|Secrets)', title, re.IGNORECASE)
    if count_match:
        expected = int(count_match.group(1))
        numbered = len(re.findall(r'\d+[\u20e3\ufe0f]', caption))
        if numbered > 0 and numbered < expected:
            warnings.append(
                f"CONTENT CHECK: title promises {expected} items but caption "
                f"has only {numbered} numbered items"
            )
        elif numbered == 0:
            warnings.append(f"CONTENT CHECK: title says \u2018{expected} items\u2019 but caption has no numbered list")

    if w < 1080 or h < 1080:
        warnings.append(f"Sub-1080p resolution ({w}x{h}) \u2014 may look pixelated on Instagram")
    if source == "steam_header":
        warnings.append("Steam header image (small) \u2014 consider using a screenshot instead")
    if size_kb > 600:
        warnings.append(f"Large file ({size_kb} KB) \u2014 may slow upload, consider compressing")
    if is_carousel and size_kb < 100:
        warnings.append(f"Carousel slide very small ({size_kb} KB) \u2014 may look low quality")

    return {
        "file": path.name,
        "slug": slug_key,
        "source": source,
        "size_kb": size_kb,
        "resolution": f"{w}x{h}",
        "mode": img.mode,
        "issues": issues,
        "warnings": warnings,
        "pass": len(issues) == 0,
    }


def print_review(results: list[dict]) -> None:
    print(f"\n{'='*60}")
    print("  STRICT IMAGE REVIEW")
    print(f"{'='*60}")
    all_pass = True
    for r in results:
        status = "PASS" if r["pass"] else "FAIL"
        if not r["pass"]:
            all_pass = False
        print(f"  [{status}] {r['file']}")
        print(f"         Source: {r['source']}  |  {r['size_kb']} KB  |  {r['resolution']}  |  {r['mode']}")
        for issue in r["issues"]:
            print(f"         FAIL: {issue}")
        for warn in r["warnings"]:
            print(f"         WARN: {warn}")
    verdict = "ALL PASS" if all_pass else "SOME FAILURES"
    print(f"\n  Overall: {verdict}")
    print(f"{'='*60}")


# ── Helpers ──────────────────────────────────────────────────────────────

def _font_path(bold: bool = False) -> str:
    return "C:/Windows/Fonts/arialbd.ttf" if bold else "C:/Windows/Fonts/arial.ttf"


def _load_font(size: int, bold: bool = False) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    try:
        return ImageFont.truetype(_font_path(bold), size)
    except OSError:
        return ImageFont.load_default()


def _load_game_art(slug: str) -> bytes | None:
    for ext in (".png", ".jpg", ".webp"):
        p = GAME_ART / f"{slug}{ext}"
        if p.exists():
            return p.read_bytes()
    logger.error("Game art not found: %s (%s.*)", slug, GAME_ART / slug)
    return None


def _today_stamp() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d")


def _date_batch_key(base: str) -> str:
    return f"{base}:{_today_stamp()}"


def _date_title(base: str) -> str:
    return f"{base} ({_today_stamp()})"


# ── Used-content tracker ─────────────────────────────────────────────────

def _load_gaming_log() -> list[dict]:
    if not GAMING_LOG.exists():
        return []
    return json.loads(GAMING_LOG.read_text(encoding="utf-8"))


def _save_gaming_log(log: list[dict]) -> None:
    GAMING_LOG.parent.mkdir(parents=True, exist_ok=True)
    GAMING_LOG.write_text(json.dumps(log, indent=2), encoding="utf-8")


def _content_hash(title: str, summary: str) -> str:
    """SHA-256 of title + summary for dedup."""
    return hashlib.sha256(f"{title}||{summary}".encode()).hexdigest()[:16]


def _used_recently(since_days: int = 28) -> tuple[set[str], set[str]]:
    """Return (used_content_keys, used_content_hashes) from the last N days.
    
    Checks both gaming_batch_log.json and post_history.jsonl so content
    published via publish_gaming_spotlight.py is also blocked.
    """
    cutoff = datetime.now(timezone.utc).timestamp() - (since_days * 86400)
    used_keys: set[str] = set()
    used_hashes: set[str] = set()
    for entry in _load_gaming_log():
        if entry.get("ran_at", 0) > cutoff:
            used_keys.update(entry.get("content_keys", []))
            used_hashes.update(entry.get("content_hashes", []))

    # Cross-reference post_history.jsonl for any gaming content
    history_path = ROOT / "data" / "post_history.jsonl"
    if history_path.exists():
        for line in history_path.read_text(encoding="utf-8").splitlines():
            try:
                post = json.loads(line)
            except json.JSONDecodeError:
                continue
            bk = post.get("extra", {}).get("batch_key", "")
            if "gaming" not in bk:
                continue
            # Strip date suffix (e.g. gaming:rdr2_facts:2026-06-28 -> rdr2_facts)
            parts = bk.split(":")
            if len(parts) >= 3:
                slug = parts[1]
            elif len(parts) == 2:
                slug = parts[1]
            else:
                continue
            published = post.get("published_at", "")
            try:
                pub_ts = datetime.fromisoformat(published).timestamp()
            except (ValueError, TypeError):
                continue
            if pub_ts > cutoff:
                used_keys.add(slug)

    return used_keys, used_hashes


def _log_batch(content_keys: list[str], content_hashes: list[str], summaries: list[str]) -> None:
    log = _load_gaming_log()
    log.append({
        "ran_at": datetime.now(timezone.utc).timestamp(),
        "content_keys": content_keys,
        "content_hashes": content_hashes,
        "summaries": summaries,
    })
    _save_gaming_log(log)


# ── Generators ───────────────────────────────────────────────────────────

def generate_post(slug: str, entry: dict) -> Path | None:
    hero_bytes = _load_game_art(entry["image_slug"])
    hero_source = entry["image_slug"]
    if hero_bytes is None and "stock_query" in entry:
        logger.info("Game art not found, trying stock query: %s", entry["stock_query"])
        try:
            stock, _ = fetch_fresh_stock_image(
                entry["stock_query"],
                pexels_api_key=os.getenv("PEXELS_API_KEY", ""),
                pixabay_api_key=os.getenv("PIXABAY_API_KEY", ""),
                unsplash_access_key=os.getenv("UNSPLASH_ACCESS_KEY", ""),
            )
            hero_bytes = stock.image_bytes
            hero_source = f"stock:{stock.source}:{stock.query}"
            # Cache locally for next time
            for ext in (".jpg", ".png"):
                p = GAME_ART / f"{entry['image_slug']}{ext}"
                if not p.exists():
                    p.parent.mkdir(parents=True, exist_ok=True)
                    p.write_bytes(hero_bytes)
                    logger.info("Cached stock image: %s", p.name)
                    break
        except Exception as exc:
            logger.warning("Stock fallback failed: %s", exc)
    if hero_bytes is None:
        logger.error("No image for %s (needed: %s)", slug, entry.get("image_slug", "?"))
        return None
    logger.info("Hero: %s (%d KB)", hero_source, len(hero_bytes) // 1024)
    item = NewsItem(title=entry["title"], summary=entry["summary"], link="", published="")
    image_bytes = anime_news_card_pro(
        item,
        brand="Anime News Daily",
        category=entry["category"],
        featured_image_bytes=hero_bytes,
    )
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = ROOT / "output" / f"gaming_{slug}_{stamp}.jpg"
    out_path.write_bytes(image_bytes)
    logger.info("Saved: %s (%d KB)", out_path.name, len(image_bytes) // 1024)
    return out_path


def clair_obscur_slide(
    character: str, title: str, summary: str, footer: str,
    background_bytes: bytes | None,
    slide_number: int, total_slides: int,
    is_character_portrait: bool = False,
    brand: str = "CLAIR OBSCUR",
) -> bytes:
    w, h = CARD_SIZE
    base = Image.new("RGBA", CARD_SIZE, (8, 8, 14))
    accent_colors = ["#FF4400", "#00AAFF", "#44FF88", "#FFAA00", "#FF00AA"]
    color = accent_colors[(slide_number - 1) % len(accent_colors)]

    if background_bytes:
        try:
            bg = Image.open(BytesIO(background_bytes))
            bg_rgb = bg.convert("RGB")
            if is_character_portrait:
                scale = w / bg_rgb.width
                new_w = int(bg_rgb.width * scale)
                new_h = int(bg_rgb.height * scale)
                bg_sized = bg_rgb.resize((new_w, new_h), Image.Resampling.LANCZOS)
                base.paste(bg_sized, (0, 0))
                img_bottom = min(new_h, h)
            else:
                bg_sized = ImageOps.fit(bg_rgb, CARD_SIZE, Image.Resampling.LANCZOS)
                base.paste(bg_sized, (0, 0))
                img_bottom = h
        except Exception as exc:
            logger.warning("  Background paste failed: %s", exc)
            img_bottom = h
    else:
        img_bottom = h

    draw = ImageDraw.Draw(base)
    for y in range(100):
        alpha = int(200 * (1 - y / 100))
        draw.line([(0, y), (w, y)], fill=(0, 0, 0, alpha))
    panel_top = img_bottom
    draw.rectangle([(0, panel_top), (w, h)], fill=(8, 8, 14))
    for x in range(w):
        draw.line([(x, 0), (x, 6)], fill=color)
    badge_text = character.upper()
    badge_fill = (255, 68, 0)
    badge_y = 100
    bw = max(140, len(badge_text) * 14 + 40)
    draw.rounded_rectangle([(56, badge_y), (56 + bw, badge_y + 50)], radius=8, fill=badge_fill)
    draw.text((56 + bw // 2, badge_y + 25), badge_text, font=_load_font(22, bold=True), fill=(255, 255, 255), anchor="mm")
    draw.text((w - 56, badge_y + 25), f"{slide_number}/{total_slides}", font=_load_font(20), fill=(200, 200, 220), anchor="rm")
    panel_center_y = panel_top + (h - panel_top) // 2
    title_font = _load_font(38, bold=True)
    draw.text((540, panel_center_y - 50), title.upper(), font=title_font, fill=(255, 255, 255), anchor="mm")
    remaining = summary
    lines = []
    font_small = _load_font(22)
    while remaining:
        for break_at in range(len(remaining), 0, -1):
            test_line = remaining[:break_at]
            bb = draw.textbbox((0, 0), test_line, font=font_small)
            if bb[2] - bb[0] <= w - 160:
                lines.append(test_line)
                remaining = remaining[break_at:].strip()
                break
        else:
            lines.append(remaining)
            break
    y_text = panel_center_y + 10
    for line in lines[:3]:
        draw.text((540, y_text), line, font=font_small, fill=(200, 200, 220), anchor="mm")
        y_text += 30
    draw.rectangle([(0, h - 60), (w, h)], fill=(0, 0, 0))
    draw.text((48, h - 30), footer, font=_load_font(20, bold=True), fill=(255, 255, 255), anchor="lm")
    draw.text((w - 48, h - 30), brand, font=_load_font(16), fill=color, anchor="rm")
    rgb = Image.new("RGB", CARD_SIZE, (8, 8, 14))
    rgb.paste(base, mask=base.split()[3])
    buf = BytesIO()
    rgb.save(buf, format="JPEG", quality=95)
    return buf.getvalue()


def generate_carousel(key: str, entry: dict) -> list[Path]:
    paths = []
    slides = entry["slides"]
    for i, slide in enumerate(slides):
        num = i + 1
        logger.info("Slide %d/%d: %s", num, len(slides), slide["title"])
        bg = _load_game_art(slide["image_slug"])
        if bg:
            logger.info("  Background: %s (%d KB)", slide["image_slug"], len(bg) // 1024)
        is_portrait = slide["image_slug"] in PORTRAIT_SLUGS
        card = clair_obscur_slide(
            character=slide["character"],
            title=slide["title"],
            summary=slide["summary"],
            footer=slide["footer"],
            background_bytes=bg,
            slide_number=num,
            total_slides=len(slides),
            is_character_portrait=is_portrait,
            brand=entry.get("brand", "ANIME NEWS"),
        )
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        out_path = ROOT / "output" / f"{key}_{num}_{stamp}.jpg"
        out_path.write_bytes(card)
        logger.info("  Saved: %s (%d KB)", out_path.name, len(card) // 1024)
        paths.append(out_path)
    return paths


def generate_reel(key: str, entry: dict) -> Path | None:
    """Download a game trailer clip, trim, apply blur stack."""
    url = entry["url_override"]
    raw_dir = ROOT / "output"
    raw_path = raw_dir / f"gaming_{key}_raw.mp4"
    reel_path = raw_dir / f"gaming_{key}_reel.mp4"

    # Download if not already cached
    if not raw_path.exists():
        logger.info("Downloading reel: %s", url)
        result = subprocess.run(
            [str(ROOT / ".venv" / "Scripts" / "yt-dlp.exe"),
             "--extractor-args", "youtube:player_client=android",
             "-f", "best[height<=480]",
             "-o", str(raw_path), url],
            capture_output=True, timeout=300,
        )
        if result.returncode != 0:
            logger.error("yt-dlp failed: %s", result.stderr.decode()[-500:])
            return None
        logger.info("Downloaded: %s (%d KB)", raw_path.name, raw_path.stat().st_size // 1024)

    # Trim and apply blur stack
    import imageio_ffmpeg
    ffmpeg = imageio_ffmpeg.get_ffmpeg_exe()
    trim_start = entry["trim_start_s"]
    duration = entry["duration_s"]
    out_w, out_h = 1080, 1920  # 9:16 portrait

    # Simple scale + pad to 9:16 (no blur stack for game reels)
    cmd = [
        ffmpeg, "-y",
        "-ss", str(trim_start), "-t", str(duration),
        "-i", str(raw_path),
        "-vf",
        f"scale={out_w}:{out_h}:force_original_aspect_ratio=1,"
        f"pad={out_w}:{out_h}:(ow-iw)/2:(oh-ih)/2:color=black,setsar=1",
        "-c:v", "libx264", "-preset", "fast", "-crf", "23",
        "-c:a", "aac", "-b:a", "128k",
        str(reel_path),
    ]
    result = subprocess.run(cmd, capture_output=True, timeout=300)
    if result.returncode != 0:
        logger.error("FFmpeg trim failed: %s", result.stderr.decode()[-500:])
        return None

    logger.info("Reel rendered: %s (%d KB)", reel_path.name, reel_path.stat().st_size // 1024)
    return reel_path


# ── Content selection ────────────────────────────────────────────────────

def _build_pool() -> list[dict]:
    """Build a list of content items with their type and handlers."""
    pool: list[dict] = []
    for slug, entry in POSTS.items():
        pool.append({"key": slug, "type": "post", "slug": slug, "entry": entry})
    for slug, entry in CAROUSELS.items():
        pool.append({"key": slug, "type": "carousel", "slug": slug, "entry": entry})
    for slug, entry in REELS.items():
        pool.append({"key": slug, "type": "reel", "slug": slug, "entry": entry})
    return pool


def _select_content(pool: list[dict], count: int = 3) -> list[dict]:
    """Select N items ensuring variety (max 1 reel, not all same type)."""
    used_keys, used_hashes = _used_recently(since_days=28)
    available = [
        c for c in pool if c["key"] not in used_keys
        and c["key"] not in PREVIOUSLY_POSTED
        and _content_hash(
            c["entry"].get("title", ""),
            c["entry"].get("summary", ""),
        ) not in used_hashes
    ]
    if len(available) < count:
        logger.warning("Only %d fresh items available (need %d); publishing fewer to avoid repeats", len(available), count)
    reels = [c for c in available if c["type"] == "reel"]
    others = [c for c in available if c["type"] != "reel"]
    random.shuffle(reels)
    random.shuffle(others)

    chosen: list[dict] = []
    # Pick 1 reel max
    if reels and random.random() < 0.5:
        chosen.append(reels[0])
    # Fill rest from other types
    for item in others:
        if len(chosen) >= count:
            break
        chosen.append(item)
    # If still empty, add a reel
    if not chosen and reels:
        chosen.append(reels[0])
    # If all same type (shouldn't happen with reel guard), shuffle
    types = {c["type"] for c in chosen}
    if len(types) == 1 and len(chosen) > 1:
        for item in others:
            if item not in chosen:
                chosen[-1] = item
                break
    return chosen


# ── Publishing ───────────────────────────────────────────────────────────

def publish_post(slug: str, entry: dict, publisher: InstagramPublisher, settings: Settings) -> bool:
    path = ROOT / "output" / f"gaming_{slug}_{_today_stamp()}.jpg"
    # Find the actual generated file
    candidates = list(ROOT.glob(f"output/gaming_{slug}_*.jpg"))
    if not candidates:
        path = generate_post(slug, entry)
        if path is None:
            return False
    else:
        path = sorted(candidates)[-1]

    img_bytes = path.read_bytes()
    image_url = upload_to_imgbb(img_bytes, api_key=settings.imgbb_api_key, name=path.stem)
    publish_with_guards(
        publisher,
        caption=f"{entry['caption']}\n\n\u2014 {_today_stamp()}",
        image_url=image_url,
        meta=PublishMeta(
            post_type="gaming",
            title=_date_title(entry["title"]),
            batch_key=_date_batch_key(f"gaming:{slug}"),
        ),
    )
    print(f"  Published! media_id={publisher.last_publish_result.media_id if hasattr(publisher, 'last_publish_result') else '?'}")
    return True


def publish_carousel(key: str, entry: dict, paths: list[Path], publisher: InstagramPublisher, settings: Settings) -> bool:
    image_urls = []
    for p in paths:
        img_bytes = p.read_bytes()
        url = upload_to_imgbb(img_bytes, api_key=settings.imgbb_api_key, name=p.stem)
        image_urls.append(url)
        logger.info("  Uploaded: %s", url)

    child_ids = []
    for i, url in enumerate(image_urls):
        cid = publisher.create_media_container(caption="", image_url=url, is_carousel_item=True)
        child_ids.append(cid)
        logger.info("  Child %d/%d: %s", i + 1, len(image_urls), cid)

    carousel_id = publisher.create_carousel_container(caption=entry["caption"], children_ids=child_ids)
    logger.info("Carousel: %s", carousel_id)
    publisher.wait_for_container(carousel_id, timeout_seconds=300, poll_interval_seconds=8)
    media_id = publisher.publish_container(carousel_id)
    print(f"  Published! media_id={media_id}")
    return True


def publish_reel(slug: str, entry: dict, publisher: InstagramPublisher) -> bool:
    reel_path = ROOT / "output" / ("gaming_%s_reel.mp4" % slug)
    if not reel_path.exists():
        reel_path = generate_reel(slug, entry)
        if reel_path is None:
            return False

    with host_video_public(reel_path) as video_url:
        print("  Video URL: %s" % video_url)
        container_id = publisher.create_media_container(
            caption=entry["caption"],
            video_url=video_url,
            media_type="REELS",
        )
        publisher.wait_for_container(container_id, timeout_seconds=300, poll_interval_seconds=8)
        media_id = publisher.publish_container(container_id)
    print("  Published! media_id=%s" % media_id)
    return True


# ── Main ─────────────────────────────────────────────────────────────────

def main() -> int:
    import argparse
    parser = argparse.ArgumentParser(description="Gaming batch with randomized content")
    parser.add_argument("--publish", action="store_true", help="Actually publish (default: dry-run)")
    args = parser.parse_args()

    settings = Settings.from_env(require_meta=args.publish)

    print(f"\n{'='*60}")
    print("  GAMING BATCH \u2014 Randomized Night Slot")
    print("  Strict mode: NO gradient cards, NO stock photo fallbacks")
    print(f"{'='*60}\n")

    if not GAME_ART.exists():
        logger.error("game_art directory not found: %s", GAME_ART)
        return 1

    pool = _build_pool()
    chosen = _select_content(pool, count=3)

    print(f"  Selected {len(chosen)} items:")
    for c in chosen:
        print(f"    [{c['type']}] {c['slug']}")
    print()

    generated: list[dict] = []

    for item in chosen:
        key = item["key"]
        t = item["type"]
        entry = item["entry"]
        print(f"\n--- [{t.upper()}] {key} ---")

        result: dict = {"type": t, "slug": key, "success": False}

        if t == "post":
            path = generate_post(key, entry)
            if path:
                result["path"] = str(path)
                result["success"] = True
        elif t == "carousel":
            paths = generate_carousel(key, entry)
            if paths:
                result["paths"] = [str(p) for p in paths]
                result["success"] = True
        elif t == "reel":
            reel_path = generate_reel(key, entry)
            if reel_path:
                result["path"] = str(reel_path)
                result["success"] = True

        generated.append(result)

    # ── Strict Review (images only) ──
    review_items: list[tuple[Path, str, str, str, bool]] = []
    for gen in generated:
        if gen["type"] == "post" and gen["success"]:
            p = Path(gen["path"])
            slug = POSTS[gen["slug"]]["image_slug"]
            review_items.append((p, slug, POSTS[gen["slug"]]["title"], POSTS[gen["slug"]]["caption"], False))
        elif gen["type"] == "carousel" and gen["success"]:
            carousel_key = gen["slug"]
            for p, slide in zip(gen["paths"], CAROUSELS[carousel_key]["slides"]):
                review_items.append((Path(p), slide["image_slug"], slide["title"], CAROUSELS[carousel_key]["caption"], True))

    if review_items:
        review_results = [
            strict_review_image(p, slug=slug, title=title, caption=caption, is_carousel=is_carousel)
            for p, slug, title, caption, is_carousel in review_items
        ]
        print_review(review_results)

    # ── Results ──
    print(f"\n{'='*60}")
    print("  GENERATED FILES")
    print(f"{'='*60}")
    for gen in generated:
        if gen["type"] == "post" and gen["success"]:
            p = Path(gen["path"])
            src = _detect_source(POSTS[gen["slug"]]["image_slug"])
            print(f"  {p.name}")
            print(f"         Source: {src}  |  {p.stat().st_size // 1024} KB")
        elif gen["type"] == "carousel" and gen["success"]:
            for p_str in gen["paths"]:
                p = Path(p_str)
                print(f"  {p.name}")
        elif gen["type"] == "reel" and gen["success"]:
            p = Path(gen["path"])
            print(f"  {p.name}  ({p.stat().st_size // 1024} KB)")

    if not args.publish:
        print(f"\n{'='*60}")
        print("  DRY RUN \u2014 Review above, then run with --publish")
        print(f"{'='*60}")
        return 0

    # ── Publish ──
    print(f"\n{'='*60}")
    print("  PUBLISHING...")
    print(f"{'='*60}")

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    for gen in generated:
        if not gen["success"]:
            print(f"\n  Skipping failed item: {gen['slug']}")
            continue
        slug = gen["slug"]
        print(f"\n--- Publishing {slug} ---")

        ok = False
        if gen["type"] == "post":
            ok = publish_post(slug, POSTS[slug], publisher, settings)
        elif gen["type"] == "carousel":
            paths = [Path(p) for p in gen["paths"]]
            ok = publish_carousel(slug, CAROUSELS[slug], paths, publisher, settings)
        elif gen["type"] == "reel":
            ok = publish_reel(slug, REELS[slug], publisher)

        if ok:
            print(f"  {slug} published!")
        else:
            print(f"  {slug} FAILED")

    # Log used content (only successfully generated items)
    content_keys = []
    content_hashes = []
    summaries = []
    for gen in generated:
        if not gen["success"]:
            continue
        content_keys.append(gen["slug"])
        # Find the original entry for hash/summary
        slug = gen["slug"]
        if gen["type"] == "post" and slug in POSTS:
            entry = POSTS[slug]
        elif gen["type"] == "carousel" and slug in CAROUSELS:
            entry = CAROUSELS[slug]
        elif gen["type"] == "reel" and slug in REELS:
            entry = REELS[slug]
        else:
            continue
        content_hashes.append(_content_hash(entry.get("title", ""), entry.get("summary", "")))
        summaries.append(entry.get("summary", "")[:120])
    if content_keys:
        _log_batch(content_keys, content_hashes, summaries)

    print(f"\n{'='*60}")
    print("  GAMING BATCH COMPLETE")
    print(f"{'='*60}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
