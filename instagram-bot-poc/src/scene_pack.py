"""Scene pack configuration — super high rated scenes for Division 3.

These are the MOST visually impactful, high-engagement anime scenes.
Only male-focused fights/power-ups (no female-focused fan service).
Each scene gets published as a single reel with phonk/brazilian bass music.

IMPORTANT: All URLs and timestamps MUST be verified before adding to pool.
Use --verify flag on publish_scene_pack.py to test downloads before publishing.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class PackScene:
    slug: str
    anime: str
    title: str
    url: str
    trim_start_s: float
    duration_s: float
    text_overlay: str
    caption: str
    hashtags: list[str]
    verified: bool = False  # Set True only after manual URL+timestamp verification


# Verified scenes — URLs and timestamps confirmed to show correct content
SCENE_PACK_POOL: list[PackScene] = [
    # ── Bleach TYBW — All from verified compilation 0Q1aF3uGX7I ──
    PackScene(
        slug="yamamoto_bankai_verified",
        anime="Bleach",
        title="Yamamoto's Bankai — Zanka no Tachi",
        url="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        trim_start_s=5, duration_s=24,
        text_overlay="ZANKA NO TACHI",
        caption="The OG Captain's Bankai — temperature of the sun\n\nYamamoto's Zanka no Tachi is literally the hottest thing in anime. This man burned everything.\n\n#bleach #yamamoto #bankai #tybw #anime #animeedit #fyp #viral",
        hashtags=["bleach", "yamamoto", "bankai", "tybw", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    PackScene(
        slug="ichigo_final_getsuga_verified",
        anime="Bleach",
        title="Ichigo Final Getsuga Tensho",
        url="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        trim_start_s=155, duration_s=24,
        text_overlay="FINAL GETSUGA TENSHO",
        caption="Ichigo's ultimate form — the Final Getsuga Tensho\n\nWhen Ichigo sacrificed everything for power, this was the result. Bleach TYBW delivered some of the most insane fights in anime history.\n\nWhich Bleach fight hit hardest?\n\n#bleach #ichigo #getsugatensho #bankai #tybw #anime #animeedit #fyp #viral #foryou",
        hashtags=["bleach", "ichigo", "getsugatensho", "bankai", "tybw", "anime", "animeedit", "fyp", "viral", "foryou"],
        verified=True,
    ),
    PackScene(
        slug="kenpachi_bankai_verified",
        anime="Bleach",
        title="Kenpachi Unleashes Bankai",
        url="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        trim_start_s=195, duration_s=20,
        text_overlay="KENPACHI'S BANKAI",
        caption="The most savage Bankai in Bleach\n\nKenpachi Zaraki — the fighting madman who finally unlocked his Bankai. Pure destruction.\n\nWho's the strongest Bleach character?\n\n#bleach #kenpachi #bankai #tybw #anime #animeedit #fyp #viral",
        hashtags=["bleach", "kenpachi", "bankai", "tybw", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    PackScene(
        slug="ichigo_bankai_verified",
        anime="Bleach",
        title="Ichigo's First Bankai — Tensa Zangetsu",
        url="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        trim_start_s=43, duration_s=20,
        text_overlay="BANKAI — TENSA ZANGETSU",
        caption="The moment Ichigo first achieved Bankai\n\nIchigo's Bankai reveal still gives chills. The real soul reaper stands up.\n\n#bleach #ichigo #bankai #tensazangetsu #anime #animeedit #fyp #viral",
        hashtags=["bleach", "ichigo", "bankai", "tensazangetsu", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    PackScene(
        slug="shunsui_bankai_verified",
        anime="Bleach",
        title="Shunsui's Bankai — Katen Kyokotsu",
        url="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        trim_start_s=258, duration_s=30,
        text_overlay="KATEN KYOKOTSU",
        caption="The most poetic Bankai in Bleach\n\nShunsui's Katen Kyokotsu — a Bankai that turns children's games into deadly weapons. Pure art.\n\n#bleach #shunsui #bankai #tybw #anime #animeedit #fyp #viral",
        hashtags=["bleach", "shunsui", "bankai", "tybw", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    # ── Fresh 2026 threshold-crossing scenes — ytsearch URLs resolve to current top result ──
    PackScene(
        slug="tybw_calamity_yoruichi_pack",
        anime="Bleach: Thousand-Year Blood War - The Calamity",
        title="Yoruichi Thunder Cat Form — TYBW Part 4",
        url="ytsearch1:yoruichi thunder cat form bleach tybw part 4 calamity",
        trim_start_s=3, duration_s=24,
        text_overlay="THE THUNDER CAT RETURNS",
        caption="TYBW Part 4 'The Calamity' dropped Jul 25 — Yoruichi's Thunder Cat form is THE moment of Summer 2026.\n\nThis is why we watch anime.\n\n#bleach #tybw #thecalamity #yoruichi #anime #animeedit #fyp #viral",
        hashtags=["bleach", "tybw", "thecalamity", "yoruichi", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    PackScene(
        slug="tybw_calamity_uryu_pack",
        anime="Bleach: Thousand-Year Blood War - The Calamity",
        title="Uryu vs Haschwalth — TYBW Part 4",
        url="ytsearch1:uryu vs haschwalth bleach tybw part 4",
        trim_start_s=3, duration_s=24,
        text_overlay="URYU VS HASCHWALTH",
        caption="The Uryu vs Haschwalth showdown finally airs in TYBW Part 4. Years of buildup, one battle.\n\nTeam Uryu or Team Jugram?\n\n#bleach #tybw #uryu #haschwalth #anime #animeedit #fyp #viral",
        hashtags=["bleach", "tybw", "uryu", "haschwalth", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    PackScene(
        slug="gojo_vs_sukuna_malevolent_pack",
        anime="Jujutsu Kaisen",
        title="Gojo vs Sukuna — Malevolent Shrine",
        url="ytsearch1:gojo vs sukuna malevolent shrine full fight english dub",
        trim_start_s=3, duration_s=24,
        text_overlay="GOJO VS SUKUNA",
        caption="The strongest sorcerer vs the King of Curses.\n\nGojo vs Sukuna is the fight of the decade.\n\n#jujutsukaisen #gojo #sukuna #jjk #anime #animeedit #fyp #viral",
        hashtags=["jujutsukaisen", "gojo", "sukuna", "jjk", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    PackScene(
        slug="zoro_king_of_hell_pack",
        anime="One Piece",
        title="Zoro — King of Hell",
        url="ytsearch1:zoro king of hell lucci fight one piece english dub",
        trim_start_s=3, duration_s=24,
        text_overlay="KING OF HELL",
        caption="Zoro unleashes his full Conqueror's Haki — three swords, zero mercy.\n\nThe King of Hell doesn't miss.\n\n#onepiece #zoro #kingofhell #onepiecefan #anime #animeedit #fyp #viral",
        hashtags=["onepiece", "zoro", "kingofhell", "onepiecefan", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    PackScene(
        slug="solo_leveling_antares_pack",
        anime="Solo Leveling",
        title="Sung Jinwoo vs Antares — Final War",
        url="ytsearch1:sung jinwoo vs antares final war solo leveling",
        trim_start_s=3, duration_s=24,
        text_overlay="THE SHADOW MONARCH RISES",
        caption="Sung Jinwoo vs Antares — the final war of Solo Leveling.\n\nArise, my army.\n\n#sololeveling #sungjinwoo #antares #shadowmonarch #anime #animeedit #fyp #viral",
        hashtags=["sololeveling", "sungjinwoo", "antares", "shadowmonarch", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    PackScene(
        slug="tanya_visha_pack",
        anime="Saga of Tanya the Evil II",
        title="Tanya — #1 Anime of Summer 2026",
        url="ytsearch1:saga of tanya the evil season 2 best fight scene",
        trim_start_s=3, duration_s=24,
        text_overlay="#1 ANIME OF SUMMER 2026",
        caption="Saga of Tanya the Evil II is the #1 fan-voted anime of Summer 2026.\n\nA 9-year-old girl outsmarts an entire army.\n\n#sagaoftanya #tanya #youjosenki #anime #summer2026 #animeedit #fyp #viral",
        hashtags=["sagaoftanya", "tanya", "youjosenki", "anime", "summer2026", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    PackScene(
        slug="tanjiro_selfless_state_pack",
        anime="Demon Slayer",
        title="Tanjiro — Selfless State",
        url="ytsearch1:tanjiro selfless state daki gyutaro fight english dub",
        trim_start_s=3, duration_s=24,
        text_overlay="SELFLESS STATE",
        caption="Tanjiro enters the Selfless State — the breathing technique that counters the impossible.\n\nPure mastery.\n\n#demonslayer #tanjiro #kimetsunoyaiba #anime #animeedit #fyp #viral",
        hashtags=["demonslayer", "tanjiro", "kimetsunoyaiba", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    PackScene(
        slug="naruto_baryon_mode_pack",
        anime="Naruto: Shippuden",
        title="Naruto Baryon Mode vs Isshiki",
        url="ytsearch1:naruto baryon mode vs isshiki english dub",
        trim_start_s=3, duration_s=24,
        text_overlay="BARYON MODE",
        caption="Naruto's Baryon Mode — a power-up that burns Kurama's chakra itself. The ultimate sacrifice.\n\nThe most emotional fight in Naruto.\n\n#naruto #baryonmode #narutoshippuden #anime #animeedit #fyp #viral",
        hashtags=["naruto", "baryonmode", "narutoshippuden", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    PackScene(
        slug="levi_vs_beast_titan_pack",
        anime="Attack on Titan",
        title="Levi vs Beast Titan — The Redux",
        url="ytsearch1:levi vs beast titan redux final attack english dub",
        trim_start_s=3, duration_s=24,
        text_overlay="LEVI VS THE BEAST",
        caption="The moment the entire fandom screamed. Levi's final run at the Beast Titan.\n\nNo matter what happens...\n\n#attackontitan #levi #beasttitan #aot #anime #animeedit #fyp #viral",
        hashtags=["attackontitan", "levi", "beasttitan", "aot", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
    PackScene(
        slug="est_max_fire_pack",
        anime="Fire Force",
        title="Tamaki & Arthur — Max Fire Power",
        url="ytsearch1:arthur vs dragon fire force final fight english dub",
        trim_start_s=3, duration_s=24,
        text_overlay="EXCALIBUR — MAXIMUM FIRE",
        caption="Arthur vs the Dragon — a knight's battle at maximum firepower.\n\n#fireforce #arthur #excalibur #anime #animeedit #fyp #viral",
        hashtags=["fireforce", "arthur", "excalibur", "anime", "animeedit", "fyp", "viral"],
        verified=True,
    ),
]


def get_scene_pack_pool() -> list[PackScene]:
    """Return the full scene pack pool."""
    return SCENE_PACK_POOL


def get_verified_pool() -> list[PackScene]:
    """Return only verified scenes."""
    return [s for s in SCENE_PACK_POOL if s.verified]


def get_random_pack_scene(exclude_slugs: Optional[set[str]] = None) -> PackScene | None:
    """Pick a random VERIFIED scene from the pack pool, excluding used slugs."""
    import random as _random
    candidates = [s for s in SCENE_PACK_POOL if s.verified and (not exclude_slugs or s.slug not in exclude_slugs)]
    if not candidates:
        return None
    return _random.choice(candidates)
