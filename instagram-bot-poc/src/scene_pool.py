"""Registry of awesome anime scenes for scene reels.

Each entry has YouTube search query, trim timestamps, text overlay,
caption, and hashtags. All scenes target English-dubbed compilations.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class ClipSegment:
    """A single clip segment from a video source."""
    source: str          # YouTube URL or "search:query"
    trim_start_s: float  # start time in seconds
    trim_end_s: float    # end time in seconds


@dataclass
class Scene:
    """A single anime scene entry for reel generation."""

    slug: str
    anime: str
    search_query: str
    trim_start_s: float
    duration_s: float
    text_overlay: str
    caption: str
    hashtags: str = ""
    notes: str = ""
    url_override: str | None = None  # Direct YouTube URL (bypasses search + match_title filter)
    clip_segments: list[ClipSegment] | None = None  # Multi-clip support: merge segments from diff videos
    fallback_queries: list[str] | None = None  # Fallback search queries tried in order if primary fails
    match_require: str | None = None  # Regex the video title MUST match (case-insensitive)
    channel_handle: str | None = None  # YouTube channel handle (e.g. "VIZMedia") for channel-scoped search
    asr_keywords: list[str] | None = None  # Keywords to detect via ASR (Whisper) in the trimmed audio; rejects if none spoken
    category: str = "misc"  # Scene type: fight | power_up | reveal | sad | comedy | thriller | meta | misc
    division: int = 1  # 1=raw clips, 2=cards, 3=scene packs, 4=gaming, 5=bankai/TTS (ad-hoc only)
    local_file: str | None = None  # Direct local file in output/ (bypasses download)


SCENES: dict[str, Scene] = {
    "ichigo_bankai": Scene(
        slug="ichigo_bankai",
        anime="Bleach",
        search_query="ichigo bankai english dub bleach tybw",
        trim_start_s=30,
        duration_s=40,
        text_overlay="BANKAI — Tensa Zangetsu",
        caption="""Ichigo's first Bankai reveal still gives chills. The real soul reaper stands up.

#bleach #ichigo #bankai #tensazangetsu #byakuya #anime #reels #bleachedit #soulsociety #animeindia

— Anime News Daily""",
        hashtags="#bleach #ichigo #bankai #tensazangetsu",
        notes="Tensa Zangetsu debut vs Byakuya Kuchiki",
    ),
    "luffy_gear5": Scene(
        slug="luffy_gear5",
        anime="One Piece",
        search_query="luffy gear 5 english dub one piece",
        trim_start_s=60,
        duration_s=40,
        text_overlay="GEAR 5 — JOY BOY AWAKENS",
        caption="""The drums of liberation. Luffy's Gear 5 transformation is the most hype moment in anime history.

#onepiece #luffy #gear5 #joyboy #onepiecefan #anime #reels #luffygear5 #animeindia

— Anime News Daily""",
    ),
    "gojo_unlimited_void": Scene(
        slug="gojo_unlimited_void",
        anime="Jujutsu Kaisen",
        search_query="gojo domain expansion unlimited void english dub jujutsu kaisen",
        trim_start_s=45,
        duration_s=35,
        text_overlay="DOMAIN EXPANSION — Unlimited Void",
        caption="""Gojo Satoru's Domain Expansion against Jogo. The strongest sorcerer alive proves why he's untouchable.

#jujutsukaisen #gojo #satorugojo #domainexpansion #unlimitedvoid #jjk #anime #reels #animeindia

— Anime News Daily""",
    ),
    "naruto_sage_six_tails": Scene(
        slug="naruto_sage_six_tails",
        anime="Naruto Shippuden",
        search_query="naruto vs pain six tails full fight english dub shippuden",
        trim_start_s=20,
        duration_s=40,
        text_overlay="SIX TAILS — NARUTO VS PAIN",
        caption="""Naruto loses control against Pain and unlocks six tails of raw Nine-Tails power. Minato's seal barely held.

#naruto #narutoshippuden #pain #ninetails #sagemode #anime #reels #narutoedit #animeindia

— Anime News Daily""",
    ),
    "goku_ssj3": Scene(
        slug="goku_ssj3",
        anime="Dragon Ball Z",
        search_query="goku super saiyan 3 first transformation english dub dbz",
        trim_start_s=30,
        duration_s=40,
        text_overlay="SUPER SAIYAN 3 — GOKU'S ASCENSION",
        caption="""Goku's Super Saiyan 3 transformation shook the Dragon Ball world. The golden warrior beyond all limits.

#dragonball #dbz #goku #supersaiyan3 #dragonballz #anime #reels #gokuedit #animeindia

— Anime News Daily""",
    ),
    "levi_beast_titan": Scene(
        slug="levi_beast_titan",
        anime="Attack on Titan",
        search_query="levi vs beast titan english dub attack on titan season 2",
        trim_start_s=60,
        duration_s=35,
        text_overlay="LEVI VS BEAST TITAN",
        caption="""Humanity's strongest soldier shows the Beast Titan why you don't mess with the Survey Corps.

#attackontitan #levi #beasttitan #aot #shingekinokyojin #anime #reels #leviackerman #animeindia

— Anime News Daily""",
    ),
    "deku_overhaul": Scene(
        slug="deku_overhaul",
        anime="My Hero Academia",
        search_query="deku 100 percent full cowl vs overhaul english dub",
        trim_start_s=30,
        duration_s=40,
        text_overlay="DEKU — 1,000,000% DETROIT SMASH",
        caption="""Deku pushes past every limit to save Eri. 1,000,000% Delaware Detroit Smash — the moment he became a true hero.

#myheroacademia #mha #deku #overhaul #plusultra #anime #reels #bokunoheroacademia #animeindia

— Anime News Daily""",
    ),
    "deku_vs_todoroki": Scene(
        slug="deku_vs_todoroki",
        anime="My Hero Academia",
        search_query="deku vs todoroki sports festival english dub mha",
        trim_start_s=20,
        duration_s=40,
        text_overlay="DEKU VS TODOROKI — SPORTS FESTIVAL",
        caption="""Deku vs Todoroki in the U.A. Sports Festival finals. Shoto's ice vs Deku's full cowl. The moment Todoroki finally embraces his fire side — thanks to Deku's relentless determination. 🔥❄️
        
#myheroacademia #mha #deku #todoroki #shoto #sportsfestival #plusultra #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#myheroacademia #deku #todoroki #mha",
        notes="MHA Season 2 — Deku vs Todoroki Sports Festival finals, English Dub",
    ),
    "all_might_vs_nomu": Scene(
        slug="all_might_vs_nomu",
        anime="My Hero Academia",
        search_query="all might vs nomu USJ english dub my hero academia",
        trim_start_s=30,
        duration_s=40,
        text_overlay="ALL MIGHT VS NOMU — UNITED STATES OF SMASH",
        caption="""All Might vs the Nomu at USJ. The Symbol of Peace unleashes over 300 consecutive smashes to protect the students. Plus Ultra at its finest. 💪🔥
        
#myheroacademia #mha #allmight #nomu #usj #symbolofpeace #plusultra #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#myheroacademia #allmight #nomu #mha",
        notes="MHA Season 1 — All Might vs Nomu at USJ, English Dub",
    ),
    "endeavor_vs_high_end": Scene(
        slug="endeavor_vs_high_end",
        anime="My Hero Academia",
        search_query="endeavor vs high end nomu english dub my hero academia season 4",
        trim_start_s=30,
        duration_s=40,
        text_overlay="ENDEAVOR VS HIGH-END — FLAME HASHTAG",
        caption="""Endeavor's first solo fight as the #1 Hero against the High-End Nomu. The new Symbol of Peace proves his worth with Prominence Burn. The hottest fight in MHA history. 🔥👑
        
#myheroacademia #mha #endeavor #highend #nomu #prominenceburn #plusultra #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#myheroacademia #endeavor #anime",
        notes="MHA Season 4 — Endeavor vs High-End Nomu, Endeavor's #1 debut, English Dub",
    ),
    "bakugo_vs_deku_2": Scene(
        slug="bakugo_vs_deku_2",
        anime="My Hero Academia",
        search_query="bakugo vs deku final war english dub my hero academia season 7",
        trim_start_s=20,
        duration_s=40,
        text_overlay="BAKUGO VS DEKU — FINAL WAR CLASH",
        caption="""Bakugo vs Deku in the Final War arc. Katsuki Bakugo finally catches up to his rival — and surpasses every limit. The explosive showdown years in the making. 💥⚡
        
#myheroacademia #mha #bakugo #deku #finalwar #plusultra #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#myheroacademia #bakugo #deku #mha",
        notes="MHA Season 7 — Bakugo vs Deku, Final War arc, English Dub",
    ),
    "tanjiro_hinokami": Scene(
        slug="tanjiro_hinokami",
        anime="Demon Slayer",
        search_query="tanjiro hinokami kagura dance english dub demon slayer",
        trim_start_s=30,
        duration_s=40,
        text_overlay="HINOKAMI KAGURA — Dance of the Fire God",
        caption="""Tanjiro awakens his father's breathing style against Rui. The Hinokami Kagura burns through spider webs and destiny.

#demonslayer #tanjiro #hinokamikagura #kimetsunoyaiba #anime #reels #tanjiroedit #animeindia

— Anime News Daily""",
    ),
    "zoro_ashura": Scene(
        slug="zoro_ashura",
        anime="One Piece",
        search_query="zoro ashura enies lobby english dub one piece",
        trim_start_s=30,
        duration_s=35,
        text_overlay="ASHURA — Zoro's Demon Awakening",
        caption="""Zoro unleashes Ashura against Kaku at Enies Lobby. Nine swords. One demon. Absolute domination.

#onepiece #zoro #roronoazoro #ashura #enieslobby #anime #reels #zoroedit #animeindia

— Anime News Daily""",
    ),
    "kisuke_bankai": Scene(
        slug="kisuke_bankai",
        anime="Bleach",
        search_query="kisuke urahara bankai anime english dub",
        trim_start_s=5,
        duration_s=40,
        text_overlay="BANKAI — Kannonbiraki Benihime Aratame",
        caption="""Kisuke Urahara's Bankai reveal — Kannonbiraki Benihime Aratame. The former captain commander's true power restructures reality itself. Worth the 100+ year wait.

#bleach #urahara #kisuke #bankai #tybw #bleachedit #anime #reels #soulsociety #animeindia

— Anime News Daily""",
        notes="NOTE: Actual anime Bankai not yet fully animated in English dub. Use manga-animation clips as fallback.",
    ),
    "shunsui_bankai": Scene(
        slug="shunsui_bankai",
        anime="Bleach TYBW",
        search_query="shunsui bankai dub bleach tybw katen kyokotsu karamatsu shinju",
        trim_start_s=5,
        duration_s=40,
        text_overlay="BANKAI — Katen Kyokotsu Karamatsu Shinju",
        caption="""Shunsui Kyoraku's Bankai turns the battlefield into a tragic stage. Act 1: The Suicidal. Act 2: The Stagnate. Act 3: The Abyss. Act 4: The Beheading.

The Captain Commander's full power against Lille Barro. 🎭⚔️

#bleach #shunsui #kyoraku #bankai #katenkyokotsu #tybw #anime #reels #bleachedit #captaincommander #animeindia

— Anime News Daily""",
    ),
    "zenitsu_thunder": Scene(
        slug="zenitsu_thunder",
        anime="Demon Slayer",
        search_query="zenitsu thunder breathing first form english dub demon slayer",
        trim_start_s=2,
        duration_s=30,
        text_overlay="KAMINARI NO KOKYU — Thunderclap and Flash",
        caption="""⚡ KAMINARI NO KOKYU — First Form: Thunderclap and Flash

Zenitsu Agatsuma proves why he's the next Thunder Hashira. When he sleeps, he's unstoppable. 🌩️🔥

#demonslayer #zenitsu #kaminari #thunderbreathing #kimetsunoyaiba #anime #reels #zenitsuagatsuma #thunderclapandflash #animeindia

— Anime News Daily""",
    ),
    "senku_stone_wars": Scene(
        slug="senku_stone_wars",
        anime="Dr. STONE",
        search_query="senku stone wars english dub dr stone",
        trim_start_s=20,
        duration_s=40,
        text_overlay="SENKU — THIS IS A SCIENTIFIC VICTORY",
        caption="""Senku Ishigami vs the world. 10 billion percent science wins again. Dr. STONE proves brains beat brawn. 🔬⚡

#drstone #senku #sciencewins #stonewars #anime #reels #drstoneedit #animeindia

— Anime News Daily""",
    ),
    "rimuru_evolution": Scene(
        slug="rimuru_evolution",
        anime="That Time I Got Reincarnated as a Slime",
        search_query="rimuru demon lord evolution english dub tensei slime",
        trim_start_s=30,
        duration_s=40,
        text_overlay="RIMURU — DEMON LORD AWAKENING",
        caption="""Rimuru's evolution into a Demon Lord changed everything. From slime to ruler — the ultimate isekai glow-up. 💜⚔️

#tensura #rimuru #thatimeigotreincarnatedasaslime #demoniclord #anime #reels #rimuruedit #animeindia

— Anime News Daily""",
    ),
    "subaru_return_by_death": Scene(
        slug="subaru_return_by_death",
        anime="Re:ZERO",
        search_query="subaru return by death reveal english dub rezero season 2",
        trim_start_s=20,
        duration_s=40,
        text_overlay="RETURN BY DEATH — Subaru's Curse",
        caption="""Subaru's darkest secret laid bare. Return by Death is both a blessing and an eternal curse. Re:ZERO's emotional peak. 💔🔄

#rezero #subaru #rem #returnbydeath #anime #reels #rezeroedit #animeindia

— Anime News Daily""",
    ),
    "ayanokoji_cold": Scene(
        slug="ayanokoji_cold",
        anime="Classroom of the Elite",
        search_query="ayanokoji cold moments english dub classroom of the elite",
        trim_start_s=10,
        duration_s=35,
        text_overlay="AYANOKOJI — The Master Manipulator",
        caption="""Ayanokoji Kiyotaka — the silent mastermind of Class D. His cold gaze says more than words ever could. 🥶👁️

#classroomoftheelite #ayanokoji #kiyotaka #anime #reels #cotedit #animeindia

— Anime News Daily""",
    ),
    "thorfinn_thorkell": Scene(
        slug="thorfinn_thorkell",
        anime="Vinland Saga",
        search_query="thorfinn vs thorkell english dub vinland saga",
        trim_start_s=20,
        duration_s=40,
        text_overlay="THORFINN VS THORKELL — VIKING FURY",
        caption="""Thorfinn faces the legendary Thorkell the Tall in a battle that defines Vinland Saga's brutal viking world. Pure adrenaline. ⚔️🔥

#vinlandsaga #thorfinn #thorkell #vikings #anime #reels #vinlandsagaedit #seinen #animeindia

— Anime News Daily""",
    ),
    "saitama_serious_punch": Scene(
        slug="saitama_serious_punch",
        anime="One Punch Man",
        search_query="saitama serious punch boros english dub one punch man",
        trim_start_s=60,
        duration_s=35,
        text_overlay="SERIOUS PUNCH — ONE PUUUUUUNCH",
        caption="""Saitama finally meets his match? Lord Boros pushes the bald cape to use a SERIOUS PUNCH. Game over.

#onepunchman #saitama #boros #onepunch #anime #reels #saitamaedit #animeindia

— Anime News Daily""",
    ),
    "solo_leveling_jinwoo": Scene(
        slug="solo_leveling_jinwoo",
        anime="Solo Leveling",
        search_query="jinwoo doesn't blink solo leveling season 2 english dub clip",
        trim_start_s=5,
        duration_s=35,
        text_overlay="SOLO LEVELING — JINWOO DOESN'T BLINK",
        caption="""Sung Jinwoo returns in Season 2 and he's colder than ever. The Shadow Monarch doesn't need to blink. 🗡️👑

#sololeveling #jinwoo #sunggjinwoo #shadowmonarch #anime #reels #trending #animeindia

— Anime News Daily""",
        notes="Solo Leveling S2 — Arise from the Shadow, trending anime",
    ),
    "rezero_subaru_stairs": Scene(
        slug="rezero_subaru_stairs",
        anime="Re:ZERO -Starting Life in Another World-",
        search_query="subaru stairs scene english dub rezero season 4 episode 9",
        trim_start_s=5,
        duration_s=35,
        text_overlay="RE:ZERO S4 — SUBARU CLIMBS",
        caption="""Subaru's stair climb in Season 4 is pure emotional damage. This scene broke the internet. 💔🔥

#rezero #subaru #rezeros4 #anime #reels #isekai #trending #animeindia

— Anime News Daily""",
        notes="Re:ZERO S4 Ep 9 — trending #5 on AniList",
    ),
    "food_wars_bear_meat": Scene(
        slug="food_wars_bear_meat",
        anime="Food Wars! Shokugeki no Soma",
        search_query="bear meat food wars third plate english dub",
        trim_start_s=5,
        duration_s=35,
        text_overlay="FOOD WARS — BEAR MEAT BATTLE",
        caption="""Soma vs the bear meat challenge — Food Wars Season 3. The ultimate foodgasm anime is back. 🔥🍖

#foodwars #shokugekinosoma #soma #anime #reels #foodie #animeindia

— Anime News Daily""",
        notes="Food Wars S3 — English dub, trending cooking anime",
    ),
    "dandadan_evil_eye": Scene(
        slug="dandadan_evil_eye",
        anime="Dandadan",
        search_query="dandadan evil eye english dub clip",
        trim_start_s=5,
        duration_s=35,
        text_overlay="DANDADAN — EVIL EYE AWAKENS",
        caption="""Dandadan is the breakout anime of 2026! Evil Eye, turbo granny, aliens — pure chaos. 👽👻🔥

#dandadan #anime #reels #trending #aliens #ghosts #animeindia

— Anime News Daily""",
        notes="Dandadan — trending anime, English dub clip",
    ),
    "mashle_vs_maze": Scene(
        slug="mashle_vs_maze",
        anime="Mashle: Magic and Muscles",
        search_query="mash vs maze dub mashle magic and muscles",
        trim_start_s=10,
        duration_s=35,
        text_overlay="MASHLE VS MAZE — MUSCLE POWER",
        caption="""Mash Burnedead vs Maze — when muscles beat magic again. The Divine Visionary Candidate Exam gets real. 💪⚡

#mashle #mashburnedead #mashlevsmaze #anime #reels #magicandmuscles #animeindia

— Anime News Daily""",
        notes="Mashle S2 — Mash vs Maze fight, English dub",
    ),
    "witch_hat_dragon": Scene(
        slug="witch_hat_dragon",
        anime="Witch Hat Atelier",
        search_query="witch hat atelier dragon labyrinth english dub clip",
        trim_start_s=5,
        duration_s=35,
        text_overlay="WITCH HAT ATELIER — DRAGON'S LABYRINTH",
        caption="""Witch Hat Atelier is taking 2026 by storm! Coco's magical journey through the Dragon's Labyrinth in this brand new hit. 🔮🐉

#witchhatatelier #anime #reels #trendinganime #fantasy #magic #animeindia

— Anime News Daily""",
        notes="Trending #3 on AniList — English dub clip from Episode 5",
    ),
    "mahito_self_embodiment": Scene(
        slug="mahito_self_embodiment",
        anime="Jujutsu Kaisen",
        search_query="mahito self embodiment of perfection domain expansion english dub jujutsu kaisen shibuya",
        trim_start_s=15,
        duration_s=35,
        text_overlay="SELF-EMBODIMENT OF PERFECTION — MAHITO'S DOMAIN",
        caption="""Mahito's Domain Expansion — Self-Embodiment of Perfection. A world where he can reshape souls at will. Pure nightmare fuel.

#jjk #mahito #domainexpansion #selfembodimentofperfection #jujutsukaisen #anime #reels #shibuya #animeindia

— Anime News Daily""",
        notes="Shibuya arc — Mahito vs Yuji and Nanami, soul-manipulation domain",
    ),
    "frieren_fern_clone": Scene(
        slug="frieren_fern_clone",
        anime="Frieren: Beyond Journey's End",
        search_query="frieren and fern vs clone english dub first class mage exam",
        trim_start_s=30,
        duration_s=40,
        text_overlay="FRIEREN & FERN VS THE CLONE",
        caption="""Frieren and Fern fight side by side against the Spiegel clone in the First-Class Mage Exam. The master-apprentice duo proves unstoppable. 🧙‍♀️⚔️

#frieren #sousounofrieren #frierenandfern #anime #reels #fantasy #mageexam #animeindia

— Anime News Daily""",
        notes="First-Class Mage Exam arc — Frieren + Fern together vs the Spiegel clone",
    ),
    "mashle_cream_puff": Scene(
        slug="mashle_cream_puff",
        anime="Mashle: Magic and Muscles",
        search_query="mashle cream puff english dub crunchyroll clip",
        trim_start_s=20,
        duration_s=40,
        text_overlay="MASHLE — CREAM PUFFS & MUSCLES",
        caption="""In a world of magic, Mash Burnedead relies on the only power that matters: MUSCLES. Cream puffs are the real treasure.

#mashle #mashburnedead #creampuff #anime #reels #mashleedit #musclemagic #animeindia

— Anime News Daily""",
        notes="Background music: Bling-Bang-Bang-Born by Creepy Nuts (Mashle OP1)",
    ),
    "eren_first_transformation": Scene(
        slug="eren_first_transformation",
        anime="Attack on Titan",
        search_query="eren first titan transformation attack on titan english dub",
        trim_start_s=30,
        duration_s=40,
        text_overlay="EREN — FIRST TITAN TRANSFORMATION",
        caption="""Eren Yeager's first Titan transformation changed everything. The birth of humanity's rage incarnate.

#attackontitan #eren #aot #titan #shingekinokyojin #anime #reels #erenyeager #animeindia

— Anime News Daily""",
        notes="Eren's first Titan transformation (English Dub) — iconic debut",
    ),
    "jjk_todo_dance": Scene(
        slug="jjk_todo_dance",
        anime="Jujutsu Kaisen",
        search_query="itadori type in women english dub jujutsu kaisen season 2",
        trim_start_s=0,
        duration_s=30,
        text_overlay="TODO & YUJI — THE DUO WE DESERVE",
        caption="""iykyk

#jjk #jujutsukaisen #todo #itadori #anime #reels #jjkseason2 #animeindia

— Anime News Daily""",
        notes="Viral JJK dance scene — Todo's imagination, Yuji's type in women",
    ),
    "higurashi_op": Scene(
        slug="higurashi_op",
        anime="Higurashi no Naku Koro ni",
        search_query="",
        trim_start_s=0,
        duration_s=55,
        text_overlay="WHEN THEY CRY — THE SPOOKY OPENING",
        caption="""The iconic Higurashi no Naku Koro ni opening. This track is pure nostalgia and chills. Who else remembers their first time watching this? 🎵👻

#higurashi #whentheycry #anime #reels #opening #animeop #animeindia

— Anime News Daily""",
        notes="Higurashi OP — direct download (url_override bypasses match_title filter)",
        url_override="https://youtu.be/XgWkIrFQQE0",
    ),
    "hakari_dance": Scene(
        slug="hakari_dance",
        anime="Jujutsu Kaisen",
        search_query="",
        trim_start_s=15,
        duration_s=30,
        text_overlay="HAKARI — JACKPOT 🎰",
        caption="""iykyk

#jjk #hakari #jujutsukaisen #tucadonka #anime #reels #jujutsukaisenedit #animeindia

— Anime News Daily""",
        notes="Viral Hakari dance with Tuca Donka phonk song — Culling Games arc",
        url_override="https://youtu.be/34Pl2DTuwoQ",
    ),
    "kumadori_life_return": Scene(
        slug="kumadori_life_return",
        anime="One Piece",
        search_query="",
        trim_start_s=5,
        duration_s=40,
        text_overlay="KUMADORI — LIFE RETURN",
        caption="""When Kumadori pulls out the Life Return & goes from samurai to skinny ninja 🤣💀 YOYOI~ the CP9 theater kid never misses 😂

#onepiece #kumadori #cp9 #enieslobby #onepieceedit #anime #reels #lifereturn #onepieceenglishdub #animeindia

— Anime News Daily""",
        notes="Kumadori's Life Return (Seimei Kikan) scene from Enies Lobby — Ep 287 English Dub",
        url_override="https://youtu.be/g2-xNwQAttM",
    ),
    "fukuro_owl": Scene(
        slug="fukuro_owl",
        anime="One Piece",
        search_query="",
        trim_start_s=0,
        duration_s=33,
        text_overlay="FUKURO — THE SILENT OWL 🦉",
        caption="""Fukuro trying to be a 'silent secret agent' but ends up singing Chapapa instead 😭🤣 bro really said 'I should be quiet' and chose violence 💀🦉

#onepiece #fukuro #cp9 #enieslobby #onepieceedit #anime #reels #chapapa #onepieceenglishdub #animeindia

— Anime News Daily""",
        notes="Fukuro's awkward singing scene — CP9 secret agent who can't keep quiet",
        url_override="https://youtu.be/yMGqMXuoF-g",
    ),
    "doraemon_anywhere_door": Scene(
        slug="doraemon_anywhere_door",
        anime="Doraemon",
        search_query="",
        url_override="https://www.youtube.com/watch?v=2BVP82RsTSw",
        trim_start_s=120,
        duration_s=35,
        text_overlay="DORAEMON — ANYWHERE DOOR 🚪",
        caption="""The most iconic gadget in anime history — Doraemon's Anywhere Door! Where would YOU go first? 🌍✨

#doraemon #anywheredoor #doraemongadgets #anime #reels #nostalgia #90skids #animeindia

— Anime News Daily""",
        hashtags="#doraemon #anywheredoor #anime",
        notes="Doraemon's Anywhere Door (Dokodemo Door) — full English-dubbed episode",
    ),
    "anya_funny_moments": Scene(
        slug="anya_funny_moments",
        anime="Spy x Family",
        search_query="",
        url_override="https://www.youtube.com/watch?v=-QOPZSAUn7s",
        trim_start_s=30,
        duration_s=35,
        text_overlay="ANYA — WAKU WAKU MOMENTS",
        caption="""Anya Forger's finest faces. Waku Waku! 🫒🥜

Which Anya moment is your favorite? Drop it below! 👇

#spyfamily #anya #anyforger #wakuwaku #anime #reels #spyxfamilyedit #animeindia

— Anime News Daily""",
        hashtags="#spyfamily #anya #anime",
        notes="Spy x Family — Anya Forger funny moments compilation (English dub)",
    ),
    "gorosei_saturn": Scene(
        slug="gorosei_saturn",
        anime="One Piece",
        search_query="one piece gorosei saturn gyuki english dub egghead",
        trim_start_s=5,
        duration_s=40,
        text_overlay="GOROSEI — Saint Saturn Descends",
        caption="""The Five Elders are real. Saint Jay Garcia Saturn — the Warrior God of Science & Defense — arrives at Egghead in his true Gyuki form. A mythical Zoan that turns him into a spider-bull demon with poison, flight, and telekinesis.

🕷️ GYUKI FORM — 8 legs, corrosive poison, flying helicopter spin
🔮 STARING FORCE — knocks out enemies with a single glare
💀 REGENERATION — impossible to kill

The other 4 Elders (Warcury, Mars, Ju Peter, Nusjuro) have their own Yokai forms too — all of them are walking apocalypses.

Who's your favorite Gorosei? 👇

#onepiece #gorosei #saturn #egghead #gyuki #onepieceedit #anime #reels #onepieceenglishdub #animeindia #luffy #gear5

— Anime News Daily""",
        notes="Saint Saturn arrival at Egghead — One Piece Episode 1128 English Dub",
    ),
    "boruto_baryon_mode": Scene(
        slug="boruto_baryon_mode",
        anime="Boruto",
        search_query="boruto baryon mode naruto vs isshiki english dub",
        trim_start_s=45,
        duration_s=40,
        text_overlay="BARYON MODE — NARUTO VS ISSHIKI",
        caption="""Naruto unlocks Baryon Mode against Isshiki Otsutsuki — the ultimate sacrifice to protect the village. This is the most epic moment in Boruto history 🔥

#boruto #naruto #baryonmode #isshiki #borutoedit #anime #reels #narutoedit #animeindia

— Anime News Daily""",
        hashtags="#boruto #naruto #baryonmode",
        notes="Baryon Mode Naruto vs Isshiki Otsutsuki — Boruto: Naruto Next Generations English Dub",
    ),
    "sukuna_mahoraga": Scene(
        slug="sukuna_mahoraga",
        anime="Jujutsu Kaisen",
        search_query="sukuna vs mahoraga english dub jujutsu kaisen season 2 shibuya",
        trim_start_s=30,
        duration_s=40,
        text_overlay="SUKUNA VS MAHORAGA — FEM",
        caption="""Sukuna unleashes his Full Output Flame — 'Furnace' — against Mahoraga in the most destructive domain battle in JJK history. The King of Curses doesn't hold back.

Who wins in a fight — Sukuna or Gojo? Drop your take below 👇

#jjk #sukuna #mahoraga #jujutsukaisen #domainexpansion #shibuya #anime #reels #animeindia

— Anime News Daily""",
        notes="Sukuna vs Mahoraga — Shibuya arc, Furnace attack, English Dub",
    ),
    "aot_rumbling": Scene(
        slug="aot_rumbling",
        anime="Attack on Titan",
        search_query="the rumbling attack on titan english dub final season",
        trim_start_s=20,
        duration_s=40,
        text_overlay="THE RUMBLING — WORLD'S END",
        caption="""Eren activates the Rumbling — millions of Colossal Titans march across the ocean to destroy the world. The Final Season's most terrifying moment.

No one is safe. 🌍💀

#attackontitan #eren #rumbling #aot #colossaltitan #shingekinokyojin #anime #reels #aotfinalseason #animeindia

— Anime News Daily""",
        notes="The Rumbling — Attack on Titan Final Season, Eren's Founding Titan",
    ),
    "eren_founding": Scene(
        slug="eren_founding",
        anime="Attack on Titan",
        search_query="eren founding titan attack on titan final season english dub",
        trim_start_s=30,
        duration_s=40,
        text_overlay="EREN — THE FOUNDING TITAN",
        caption="""Eren Yeager transforms into the Founding Titan — his skeletal form rising from the earth itself. The ultimate power to reshape reality.

The path to freedom is paved in blood. 🩸

#attackontitan #eren #foundingtitan #aot #shingekinokyojin #anime #reels #erenyeager #animeindia

— Anime News Daily""",
        notes="Eren's Founding Titan form — Attack on Titan Final Season, Paths",
    ),
    "gojo_purple": Scene(
        slug="gojo_purple",
        anime="Jujutsu Kaisen",
        search_query="gojo hollow purple jujutsu kaisen english dub",
        trim_start_s=15,
        duration_s=35,
        text_overlay="GOJO — HOLLOW PURPLE",
        caption="""Gojo Satoru's ultimate technique — Hollow Purple. The convergence of Red and Blue creates pure annihilation.

The strongest sorcerer alive. Period. 👁️

#jjk #gojo #hollowpurple #satorugojo #jujutsukaisen #anime #reels #jujutsu #animeindia

— Anime News Daily""",
        notes="Gojo's Hollow Purple — Jujutsu Kaisen, The strongest sorcerer",
    ),
    "tanjiro_yoriichi": Scene(
        slug="tanjiro_yoriichi",
        anime="Demon Slayer",
        search_query="yoriichi vs muzan english dub demon slayer",
        trim_start_s=20,
        duration_s=40,
        text_overlay="YORIICHI — THE SUN BREATHING LEGEND",
        caption="""Yoriichi Tsugikuni — the original Sun Breathing user. The strongest Demon Slayer in history pushed Muzan to the brink of death 400 years ago.

This single panel explains why Muzan is still terrified. 🔥

#demonslayer #yoriichi #muzan #sunbreathing #kimetsunoyaiba #anime #reels #demonslayeredit #animeindia

— Anime News Daily""",
        notes="Yoriichi vs Muzan — Demon Slayer, Sun Breathing legend (manga panels / anime adaptation)",
    ),
    "solo_leveling_baran": Scene(
        slug="solo_leveling_baran",
        anime="Solo Leveling",
        search_query="jinwoo vs baran demon king english dub solo leveling season 2",
        trim_start_s=20,
        duration_s=40,
        text_overlay="JINWOO VS BARAN — DEMON KING BATTLE",
        caption="""Sung Jinwoo faces the Demon King Baran in the Tower's 100th floor boss fight. Shadow Monarch vs Demon King — the most epic fight in Solo Leveling.

Arise. 🗡️👑

#sololeveling #jinwoo #baran #demonking #arise #shadowmonarch #anime #reels #sololevelingedit #animeindia

— Anime News Daily""",
        notes="Jinwoo vs Baran — Solo Leveling S2, Demon Castle arc, English Dub",
    ),
    "kaiju_kafka_transformation": Scene(
        slug="kaiju_kafka_transformation",
        anime="Kaiju No. 8",
        search_query="kafka hibino first transformation kaiju no 8 english dub",
        trim_start_s=10,
        duration_s=40,
        text_overlay="KAFKA — KAIJU NO. 8 TRANSFORMATION",
        caption="""Kafka Hibino's first transformation into Kaiju No. 8 — the most hype debut of 2024. From janitor to humanity's most powerful weapon.

This is what happens when a man refuses to give up. 🔥💀

#kaijuno8 #kafka #anime #reels #kaiju #animeedit #animeindia

— Anime News Daily""",
        notes="Kafka's first full Kaiju transformation — Kaiju No. 8 Ep 1, English Dub",
    ),
    "denji_katana_man": Scene(
        slug="denji_katana_man",
        anime="Chainsaw Man",
        search_query="denji vs katana man english dub chainsaw man",
        trim_start_s=20,
        duration_s=40,
        text_overlay="DENJI VS KATANA MAN — FULL POWER",
        caption="""Denji vs Katana Man — the Chainsaw Devil vs the Blade Devil in the most brutal fight of Part 1. Power doesn't know how a bat works but she's trying.

RIP Aki's family. 🩸⛓️

#chainsawman #denji #katanaman #power #anime #reels #csmedit #animeindia

— Anime News Daily""",
        notes="Denji vs Katana Man — Chainsaw Man Ep 8+, English Dub",
    ),
    "gyomei_power": Scene(
        slug="gyomei_power",
        anime="Demon Slayer",
        search_query="gyomei himejima fight demon slayer english dub hashira",
        trim_start_s=20,
        duration_s=40,
        text_overlay="GYOMEI — THE STRONGEST HASHIRA",
        caption="""Gyomei Himejima — the Stone Hashira and the strongest Hashira in Demon Slayer. A blind monk who wields a flail and axe like they weigh nothing.

He doesn't just fight demons. He obliterates them. 🙏💪

#demonslayer #gyomei #stonehashira #hashira #kimetsunoyaiba #anime #reels #demon slayer #animeindia

— Anime News Daily""",
        notes="Gyomei Himejima — Stone Hashira, strongest Hashira, English Dub",
    ),
    "zenitsu_vs_kaigaku": Scene(
        slug="zenitsu_vs_kaigaku",
        anime="Demon Slayer - Infinity Castle",
        search_query="zenitsu vs kaigaku infinity castle english dub demon slayer",
        trim_start_s=1500,
        duration_s=40,
        text_overlay="ZENITSU VS KAIGAKU — THUNDER CLASH",
        caption="""Zenitsu faces his former senior Kaigaku — now Upper Moon 6. The Seventh Form: Flaming Thunder God is unleashed. The coward proves he's a true Hashira-level slayer. ⚡🔥
        
#demonslayer #infinitycastle #zenitsu #kaigaku #uppermoon6 #thunderbreathing #kimetsunoyaiba #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#demonslayer #zenitsu #infinitycastle #kaigaku",
        notes="Infinity Castle movie — Zenitsu vs Kaigaku, Seventh Form debut. Estimated timestamp ~25min — refine after full scene detection.",
    ),
    "shinobu_vs_doma": Scene(
        slug="shinobu_vs_doma",
        anime="Demon Slayer - Infinity Castle",
        search_query="shinobu vs doma infinity castle english dub demon slayer",
        trim_start_s=3000,
        duration_s=40,
        text_overlay="SHINOBU VS DOMA — POISON BUTTERFLY",
        caption="""Shinobu Kocho — the Insect Hashira — faces Upper Moon 2, Doma. A battle driven by vengeance for her sister Kanae. The deadliest poison meets the most sadistic demon. 🦋💀
        
#demonslayer #infinitycastle #shinobu #doma #insecthashira #uppermoon2 #kimetsunoyaiba #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#demonslayer #shinobu #doma #infinitycastle",
        notes="Infinity Castle movie — Shinobu vs Doma, Insect Hashira's vengeance. Estimated timestamp ~50min — refine after full scene detection.",
    ),
    "tanjiro_giyu_vs_akaza": Scene(
        slug="tanjiro_giyu_vs_akaza",
        anime="Demon Slayer - Infinity Castle",
        search_query="tanjiro giyu vs akaza infinity castle english dub demon slayer",
        trim_start_s=5100,
        duration_s=45,
        text_overlay="TANJIRO & GIYU VS AKAZA — FINAL BATTLE",
        caption="""Tanjiro and Giyu corner Akaza in the Infinity Castle. The Water Hashira and the determined slayer vs Upper Moon 3. This is the rematch Tanjiro has been waiting for — and this time, he's ready. 🌊🔥
        
#demonslayer #infinitycastle #tanjiro #giyu #akaza #uppermoon3 #waterhashira #kimetsunoyaiba #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#demonslayer #tanjiro #giyu #akaza #infinitycastle",
        notes="Infinity Castle movie — Tanjiro & Giyu vs Akaza rematch. Estimated timestamp ~85min — refine after full scene detection.",
    ),
    "ichibe_shirafude": Scene(
        slug="ichibe_shirafude",
        anime="Bleach TYBW",
        search_query="ichibe bankai shirafude ichimonji bleach tybw english dub",
        trim_start_s=5,
        duration_s=40,
        text_overlay="BANKAI — Shirafude Ichimonji",
        url_override="https://youtu.be/e-Ou4eLxHmk",
        caption="""Ichibē Hyōsube — the Monk Who Calls the Real Name. Leader of the Zero Division. His Bankai, Shirafude Ichimonji, paints the future in black ink and renames anything to nothing.

Against Yhwach, he proves why the Zero Division exists. 🖌️☯️

#bleach #ichibe #shirafudeichimonji #zerodivision #tybw #bankai #anime #reels #bleachedit #animeindia

— Anime News Daily""",
        notes="Ichibē Hyōsube's Bankai — Shirafude Ichimonji, Bleach TYBW Part 2, English Dub",
    ),
    "nanao_shinken_hakkyoken": Scene(
        slug="nanao_shinken_hakkyoken",
        anime="Bleach TYBW",
        search_query="nanao shinken hakkyoken reveal bleach tybw",
        trim_start_s=0,
        duration_s=0,
        text_overlay="Shinken Hakkyōken — The God-Killing Blade",
        caption="""She was never just his lieutenant. Nanao's blade was the Ise clan's darkest secret — and Shunsui carried that burden for her.

When the bird-eyed Quincy pushed him to the edge, the unexpected reveal came: Shinken Hakkyōken, the divine blade that reflects a god's power back at them. ✨🗡️

She didn't just fight for him. She fought WITH him.

#bleach #nanao #shunsui #shinken #hakkyoken #tybw #bleachedit #anime #reels

— Anime News Daily""",
        notes="Nanao Ise's Shinken Hakkyōken reveal vs Lille Barro, Bleach TYBW — connection + reveal + fight, English Dub",
        clip_segments=[
            ClipSegment(
                source="https://www.youtube.com/watch?v=wgG9rlrugCg",
                trim_start_s=131.7,
                trim_end_s=152.7,
            ),
            ClipSegment(
                source="https://www.youtube.com/watch?v=wgG9rlrugCg",
                trim_start_s=165.2,
                trim_end_s=184.7,
            ),
            ClipSegment(
                source="https://www.youtube.com/watch?v=wgG9rlrugCg",
                trim_start_s=187.7,
                trim_end_s=214.7,
            ),
        ],
        category="reveal",
    ),
    "urahara_askin_bankai": Scene(
        slug="urahara_askin_bankai",
        anime="Bleach TYBW",
        search_query="urahara bankai vs askin kannonbiraki benihime aratame",
        trim_start_s=0,
        duration_s=0,
        text_overlay="URAHARA'S BANKAI REVEAL",
        caption="""After 20 years, Urahara finally showed it. Kannonbiraki Benihime Aratame — the Bankai that can restructure anything it touches, even his own destroyed eyes.

He explained his power calmly, outplayed the Deathdealing's immunity, and set a trap so deep Askin never saw it coming... until Grimmjow ripped his heart out of his chest. 💀🖤

Urahara with prep time is terrifying.

#bleach #urahara #bankai #askin #tybw #bleachedit #anime #reels

— Anime News Daily""",
        notes="Kisuke Urahara's Bankai Kannonbiraki Benihime Aratame reveal + explanation vs Askin Nakk Le Vaar, Bleach TYBW The Calamity — reveal + explain + fight + Grimmjow heart-rip, Japanese audio",
        clip_segments=[
            ClipSegment(
                source="https://www.youtube.com/watch?v=hnyM-o6BKYY",
                trim_start_s=116.8,
                trim_end_s=128.2,
            ),
            ClipSegment(
                source="https://www.youtube.com/watch?v=hnyM-o6BKYY",
                trim_start_s=140.7,
                trim_end_s=181.2,
            ),
            ClipSegment(
                source="https://www.youtube.com/watch?v=hnyM-o6BKYY",
                trim_start_s=192.7,
                trim_end_s=205.7,
            ),
            ClipSegment(
                source="https://www.youtube.com/watch?v=hnyM-o6BKYY",
                trim_start_s=299.2,
                trim_end_s=321.6,
            ),
        ],
        category="reveal",
    ),
    "sbr_stand_reveal": Scene(
        slug="sbr_stand_reveal",
        anime="Steel Ball Run",
        search_query="steel ball run anime clips english dub jojo part 7",
        trim_start_s=0,
        duration_s=0,
        text_overlay="STEEL BALL RUN — JOJO PART 7",
        caption="""The secret to victory is the spin. 🌀

Stage 2 of the Steel Ball Run covers 750 miles across a cursed stretch of land the natives call the Devil's Palm — a place that wakes whatever power lies dormant inside you. Johnny Joestar swore he'd win the race no matter the cost... he never expected THIS.

My stand. ⚡

#jojo #steelballrun #johnnyjoestar #anime #animereels

— Anime News Daily""",
        notes="Steel Ball Run Netflix 2nd STAGE official trailer (English dub) — spin secret + Johnny intro / stage-2 stakes + Mountain Tim / Devil's Palm lore + loyalty + Stand awakening; segments 1.8-21.4, 22.3-52.4, 52.5-90.6",
        clip_segments=[
            ClipSegment(
                source="https://www.youtube.com/watch?v=43qoWFJbWF0",
                trim_start_s=1.8,
                trim_end_s=21.4,
            ),
            ClipSegment(
                source="https://www.youtube.com/watch?v=43qoWFJbWF0",
                trim_start_s=22.3,
                trim_end_s=52.4,
            ),
            ClipSegment(
                source="https://www.youtube.com/watch?v=43qoWFJbWF0",
                trim_start_s=52.5,
                trim_end_s=90.6,
            ),
        ],
        category="reveal",
    ),
    "mereoleona_princia_hype": Scene(
        slug="mereoleona_princia_hype",
        anime="Black Clover",
        search_query="black clover mereoleona princia fight english dub",
        trim_start_s=8.0,
        duration_s=24.0,
        text_overlay="MEREOLEONA UNLEASHED",
        caption="THE BEAST UNLEASHED.\n\nMereoleona Vermillion doesn\'t fight to win. She fights to CRUSH.\n\nRaw power. Unrelenting fury. Pure carnage.\n\n#blackclover #asta #yuno #blackbulls #anime #animereels\n\n--- Anime News Daily",
        notes="Mereoleona vs Princia from Black Clover: Sword of the Wizard King",
        local_file="bc_mereoleona_princia_raw.mp4",
        category="fight",
    ),
    "boruto_isshiki_team": Scene(
        slug="boruto_isshiki_team",
        anime="Boruto",
        search_query="naruto sasuke boruto vs isshiki full fight english dub boruto",
        trim_start_s=20,
        duration_s=40,
        text_overlay="NARUTO+SASUKE+BORUTO VS ISSHIKI",
        caption="""Naruto's Baryon Mode. Sasuke's Perfect Susano'o. Boruto's Karma-infused Rasengan. The entire 7th Hokage's team vs Isshiki Otsutsuki in the most brutal fight in Boruto history. 🔥

#boruto #naruto #sasuke #isshiki #baryonmode #borutonarutonextgenerations #anime #reels #borutoedit #animeindia

— Anime News Daily""",
        notes="Naruto Baryon Mode + Sasuke Susano'o + Boruto Karma vs Isshiki — Boruto English Dub",
    ),
    "blackbeard_vs_law": Scene(
        slug="blackbeard_vs_law",
        anime="One Piece",
        search_query="blackbeard vs law fight english dub one piece egghead",
        trim_start_s=20,
        duration_s=40,
        text_overlay="BLACKBEARD VS LAW — PIRATE KING BATTLE",
        caption="""Marshall D. Teach vs Trafalgar Law. The Yami Yami no Mi and Gura Gura no Mi face off against the Ope Ope no Mi in a post-Wano clash that changes everything. Blackbeard makes his move for the One Piece. 🏴‍☠️⚔️

#onepiece #blackbeard #law #trafalgarlaw #yamayami #opeopenomi #onepieceedit #anime #reels #animeindia

— Anime News Daily""",
        notes="Blackbeard vs Trafalgar Law — One Piece Post-Wano / Egghead, English Dub",
    ),
    "yuta_triple_domain": Scene(
        slug="yuta_triple_domain",
        anime="Jujutsu Kaisen",
        search_query="yuta rika vs uro vs ryu triple domain expansion jujutsu kaisen english dub",
        trim_start_s=30,
        duration_s=40,
        text_overlay="TRIPLE DOMAIN EXPANSION — SENDAI COLONY",
        url_override="https://youtu.be/Zk9QRm6q5ew",
        caption="""Yuta Okkotsu vs Uro vs Ryu — three domains collide in the Sendai Colony. The Culling Games' most insane moment. Three sorcerers, three domains, one victor. 🗡️🔮

#jjk #yuta #okkotsu #cullinggames #sendai #domainexpansion #jujutsukaisen #anime #reels #animeindia

— Anime News Daily""",
        notes="Yuta Okkotsu vs Uro vs Ryu Ishigori — Triple Domain Expansion, Jujutsu Kaisen Culling Games arc, English Dub",
    ),
    "hashira_vs_muzan": Scene(
        slug="hashira_vs_muzan",
        anime="Demon Slayer",
        search_query="hashira vs muzan infinity castle english dub demon slayer",
        trim_start_s=10,
        duration_s=40,
        text_overlay="ALL HASHIRA VS MUZAN — INFINITY CASTLE",
        url_override="https://youtu.be/OWTzp2DVvPo",
        caption="""The Hashira finally ambush Muzan Kibutsuji as the Infinity Castle opens beneath them. All nine Hashira vs the Demon King — the final battle begins. ⚔️🔥

#demonslayer #muzan #hashira #infinitycastle #kimetsunoyaiba #tanjiro #anime #reels #animeindia

— Anime News Daily""",
        notes="All Hashira vs Muzan Kibutsuji — Demon Slayer Infinity Castle / Hashira Training finale, English Dub",
    ),
    "madara_rinnegan": Scene(
        slug="madara_rinnegan",
        anime="Naruto Shippuden",
        search_query="madara rinnegan awakening english dub naruto shippuden",
        trim_start_s=10,
        duration_s=35,
        text_overlay="MADARA — RINNEGAN AWAKENING",
        caption="""[PART 2/2] Eternal Rivals — Madara & Hashirama

Madara Uchiha awakens the Rinnegan — the most feared dojutsu in shinobi history. The 3rd Great Ninja War ended the day he unlocked this power.

Wood Style. Perfect Susano'o. Rinnegan. Hashirama cells. Madara became a god among shinobi.

Which form of Madara is your favorite?

Watch Part 1: Madara vs Hashirama at the Valley of the End

#naruto #madara #rinnegan #uchiha #narutoshippuden #anime #reels #narutoedit #animeindia

— Anime News Daily""",
        hashtags="#naruto #madara #rinnegan",
        notes="Madara Uchiha — Rinnegan awakening, 3rd Great Ninja War era, English Dub",
    ),
    "madara_vs_hashirama": Scene(
        slug="madara_vs_hashirama",
        anime="Naruto Shippuden",
        search_query="madara vs hashirama valley of the end full fight english dub clip naruto shippuden",
        trim_start_s=502,
        duration_s=21,
        text_overlay="MADARA VS HASHIRAMA — ETERNAL RIVALS",
        caption="""[PART 1/3] Eternal Rivals — Madara & Hashirama

The Valley of the End. Two demigods reshaping the world with every strike.

Part 2: Susano'o vs Wood Buddha 🔥
Part 3: Reanimated — 4th Great Ninja War

Which era was peak Madara? 👇

#naruto #madara #hashirama #narutoshippuden #valleyoftheend #uchiha #senju #anime #animeedit #anime_reels #reels #fyp #viral

— Anime News Daily""",
        hashtags="#naruto #madara #hashirama #narutoshippuden #anime #reels #fyp",
    ),
    "madara_susanoo_vs_wood_buddha": Scene(
        slug="madara_susanoo_vs_wood_buddha",
        anime="Naruto Shippuden",
        search_query="madara susanoo vs hashirama golem english dub full fight",
        trim_start_s=956,
        duration_s=34,
        text_overlay="SUSANO'O VS SHINSUSENJU",
        url_override="https://www.youtube.com/watch?v=QCswn2kclU8",
        caption="""[PART 2/3] Eternal Rivals — Susano'o vs Wood Buddha

Madara's Perfect Susano'o vs Hashirama's Thousand-Armed Kannon. The clash that split the sky.

Wood Style vs Uchiha's ultimate. Peak Naruto.

Catch Part 1 for the build-up, Part 3 for the Reanimated rematch 👆

#naruto #madara #hashirama #susanoo #narutoshippuden #shinsuusenju #valleyoftheend #uchiha #senju #anime #animeedit #anime_reels #reels #fyp #viral

— Anime News Daily""",
        hashtags="#naruto #madara #hashirama #susanoo #narutoshippuden #anime #reels #fyp",
        notes="Madara Uchiha vs Hashirama Senju — Valley of the End flashback, English Dub",
    ),
    "haikyuu_hinata_quick": Scene(
        slug="haikyuu_hinata_quick",
        anime="Haikyuu!!",
        search_query="haikyuu hinata quick attack freak quick english dub season 1",
        trim_start_s=20,
        duration_s=35,
        text_overlay="HAIKYUU!! — THE FREAK QUICK",
        caption="""Kageyama sets. Hinata SLAMS. The Freak Quick that shocked the Miyagi Prefecture qualifiers. Karasuno's duo is UNSTOPPABLE. 🏐⚡

#haikyuu #hinata #kageyama #karasuno #volleyball #anime #reels #haikyuuedit #animeindia

— Anime News Daily""",
        hashtags="#haikyuu #hinata #kageyama #anime",
        notes="Haikyuu!! Season 1 — Hinata & Kageyama's freak quick debut vs Seijoh, English Dub",
    ),
    "haikyuu_nekoma": Scene(
        slug="haikyuu_nekoma",
        anime="Haikyuu!!",
        search_query="haikyuu nekoma vs karasuno dumpster battle english dub clip",
        trim_start_s=10,
        duration_s=40,
        text_overlay="HAIKYUU!! — THE DUMPSTER BATTLE",
        caption="""Karasuno vs Nekoma — the long-awaited Dumpster Battle! Kenma vs Hinata in the most tactical volleyball match in anime history. Who's your pick? 🏐🔥

#haikyuu #nekoma #karasuno #kenma #dumpsterbattle #anime #reels #haikyuuedit #animeindia

— Anime News Daily""",
        hashtags="#haikyuu #nekoma #karasuno #anime",
        notes="Haikyuu!! — Karasuno vs Nekoma Dumpster Battle movie, English Dub clips",
    ),
    "windbreaker_sakura": Scene(
        slug="windbreaker_sakura",
        anime="Wind Breaker",
        search_query="wind breaker sakura haruka fight english dub clip",
        trim_start_s=15,
        duration_s=35,
        text_overlay="WIND BREAKER — SAKURA RISES",
        caption="""Haruka Sakura — the strongest delinquent of Furin High School. Wind Breaker is the fight anime of 2026! Pure adrenaline from start to finish. 💥👊

#windbreaker #sakura #furin #anime #reels #windbreakeredit #animindia

— Anime News Daily""",
        hashtags="#windbreaker #sakura #anime",
        notes="Wind Breaker — Haruka Sakura's first fight, English Dub, trending Spring 2026",
    ),
    "windbreaker_umemiya": Scene(
        slug="windbreaker_umemiya",
        anime="Wind Breaker",
        search_query="wind breaker umemiya fight english dub scene",
        trim_start_s=10,
        duration_s=35,
        text_overlay="WIND BREAKER — BOFURIN'S KING",
        caption="""Umemiya — the legendary King of Bofurin. When the strongest leader steps in, even the toughest delinquents back down. Wind Breaker is PEAK. 👑💥

#windbreaker #umemiya #bofurin #anime #reels #windbreakeredit #animeindia

— Anime News Daily""",
        hashtags="#windbreaker #umemiya #anime",
        notes="Wind Breaker — Umemiya Hajime, Bofurin's leader, English Dub, Spring 2026",
    ),
    "blue_lock_ryuenji": Scene(
        slug="blue_lock_ryuenji",
        anime="Blue Lock",
        search_query="blue lock isagi ryuenji goal english dub clip",
        trim_start_s=20,
        duration_s=35,
        text_overlay="BLUE LOCK — DESTROY AND DEVOUR",
        caption="""Isagi's direct shot against Ryuenji — the moment Blue Lock proved ego is everything. Survival of the fittest on the pitch. ⚽🔥

#bluelock #isagi #ryuenji #anime #reels #bluelockedit #animeindia

— Anime News Daily""",
        hashtags="#bluelock #isagi #anime",
        notes="Blue Lock — Isagi Yoichi's direct shot vs Ryuenji, English Dub, Egoist mindset",
    ),
    "blue_lock_nagi_barou": Scene(
        slug="blue_lock_nagi_barou",
        anime="Blue Lock",
        search_query="blue lock nagi barou goal english dub season 2 clip",
        trim_start_s=20,
        duration_s=35,
        text_overlay="BLUE LOCK — NAGI'S GENIUS MOMENT",
        caption="""Nagi Seishiro traps the impossible and scores. Barou's rage. Isagi's awakening. Blue Lock Season 2 is UNREAL. ⚽💀

#bluelock #nagi #barou #isagi #bluelocks2 #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#bluelock #nagi #barou #anime",
        notes="Blue Lock Season 2 — Nagi Seishiro's trapping genius, English Dub",
    ),
    "tokyo_revengers_mikey": Scene(
        slug="tokyo_revengers_mikey",
        anime="Tokyo Revengers",
        search_query="tokyo revengers mikey dark impulse english dub clip",
        trim_start_s=15,
        duration_s=40,
        text_overlay="TOKYO REVENGERS — MIKEY'S DARK IMPULSE",
        caption="""Manjiro Sano — Mikey. The strongest delinquent in Tokyo Revengers. When his dark impulse takes over, even his friends aren't safe. 💀🔥

#tokyorevengers #mikey #manjirosano #toman #anime #reels #tokyorevengersedit #animeindia

— Anime News Daily""",
        hashtags="#tokyorevengers #mikey #anime",
        notes="Tokyo Revengers — Mikey's dark impulse / 'Toman' leader, English Dub",
    ),
    "code_geass_zero": Scene(
        slug="code_geass_zero",
        anime="Code Geass",
        search_query="code geass lelouch zero reveal english dub clip",
        trim_start_s=30,
        duration_s=35,
        text_overlay="CODE GEASS — ZERO'S REBELLION",
        caption="""Lelouch vi Britannia becomes Zero — the masked revolutionary who will tear down Britannia. All hail Lelouch! The most genius strategic mind in anime. ♟️👑

#codegeass #lelouch #zero #anime #reels #codegeassedits #animeindia

— Anime News Daily""",
        hashtags="#codegeass #lelouch #anime",
        notes="Code Geass — Lelouch's Zero persona reveal, English Dub, strategic genius",
    ),
    "death_note_lights_power": Scene(
        slug="death_note_lights_power",
        anime="Death Note",
        search_query="death note light yagami kills english dub scene",
        trim_start_s=20,
        duration_s=35,
        text_overlay="DEATH NOTE — THE GOD OF A NEW WORLD",
        caption="""Light Yagami finds the Death Note and declares himself the God of a new world. The ultimate cat-and-mouse game with L begins. Who's side are you on? 📓✍️

#deathnote #lightyagami #l #anime #reels #deathnoteedit #animeindia

— Anime News Daily""",
        hashtags="#deathnote #light #l #anime",
        notes="Death Note — Light Yagami's first kills with the Death Note, English Dub",
    ),
    "jinwoo_throne_room": Scene(
        slug="jinwoo_throne_room",
        anime="Solo Leveling",
        search_query="jinwoo vs kargalgan tusk throne room english dub solo leveling",
        trim_start_s=20,
        duration_s=40,
        text_overlay="JINWOO — ARISE! SHADOW ARMY",
        url_override="https://youtu.be/8bqEI9eG2JM",
        caption="""Sung Jinwoo in the Demon King's throne room. Kargalgan the Ice Elf learns what happens when you underestimate the Shadow Monarch. The first Arise of his true army. 🗡️👑

#sololeveling #jinwoo #arise #shadowmonarch #kargalgan #sololevelingedit #anime #reels #animeindia

— Anime News Daily""",
        notes="Jinwoo vs Kargalgan (Tusk) — Demon Castle throne room battle, Solo Leveling S2, English Dub",
    ),
    "madara_reanimated": Scene(
        slug="madara_reanimated",
        anime="Naruto Shippuden",
        search_query="edo madara vs edo hashirama full fight english dub 4th ninja war",
        trim_start_s=615,
        duration_s=40,
        text_overlay="REANIMATED RIVALS — MADARA VS HASHIRAMA",
        caption="""[PART 3/3] Eternal Rivals — Reanimated Showdown

Edo Tensei brings the founders back for the 4th Great Ninja War rematch. Reanimated Madara vs Reanimated Hashirama — exactly as history intended.

Which Eternal Rivals part was your favorite? 1️⃣ Valley of the End  2️⃣ Susano'o vs Wood Buddha  3️⃣ Reanimated rematch

👇

#naruto #madara #hashirama #edotensei #narutoshippuden #4thgreatninjawar #uchiha #senju #anime #animeedit #anime_reels #reels #fyp #viral

— Anime News Daily""",
        hashtags="#naruto #madara #hashirama #edotensei #narutoshippuden #anime #reels #fyp",        notes="Edo Tensei Madara Uchiha vs Edo Tensei Hashirama Senju — 4th Great Ninja War, English Dub",
    ),
    # ── Elden Ring Boss Fights (Gaming Reels) ──────────────────────────────────
    "mohg_lord_of_blood": Scene(
        slug="mohg_lord_of_blood",
        anime="Elden Ring",
        search_query="mohg lord of blood boss fight elden ring no commentary 4k",
        trim_start_s=20,
        duration_s=80,
        text_overlay="MOHG, LORD OF BLOOD — THE DYNASTY AWAITS",
        url_override="https://www.youtube.com/watch?v=hwIlTyTVBP0",
        caption="""The Lord of Blood rising from his accursed pool — one of Elden Ring's most cinematic boss entrances. The Dynasty Mausoleum awaits, Tarnished. Have you faced Mohg yet?

#eldenring #mohg #lordofblood #soulsborne #fromsoftware #eldenringboss #gaming #reels #gamereels #eldenringedit

— Gaming News Daily""",
        hashtags="#eldenring #mohg #gaming #reels",
        notes="Elden Ring — Mohg, Lord of Blood boss fight entrance cutscene, 4K 60FPS",
    ),
    "malenia_blade_of_miquella": Scene(
        slug="malenia_blade_of_miquella",
        anime="Elden Ring",
        search_query="malenia blade of miquella boss fight elden ring no commentary 4k",
        trim_start_s=120,
        duration_s=45,
        text_overlay="MALENIA — BLADE OF MIQUELLA",
        url_override="https://www.youtube.com/watch?v=D_iqjI2p7F4",
        caption="""Malenia, Blade of Miquella — the hardest boss FromSoftware ever created. 💀
\\\"I am Malenia. Blade of Miquella. And I have never known defeat.\\\"

Her Waterfowl Dance has ended countless Tarnished runs. Did you beat her solo?

#eldenring #malenia #bladeofmiquella #waterfowldance #soulsborne #fromsoftware #eldenringboss #gaming #reels #gamereels #eldenringedit

— Gaming News Daily""",
        hashtags="#eldenring #malenia #gaming #reels",
        notes="Elden Ring — Malenia, Blade of Miquella boss fight, 4K 60FPS",
    ),
    "starscourge_radahn": Scene(
        slug="starscourge_radahn",
        anime="Elden Ring",
        search_query="starscourge radahn boss fight elden ring no commentary 4k",
        trim_start_s=100,
        duration_s=40,
        text_overlay="STARSCOURGE RADAHN — THE FESTIVAL BEGINS",
        url_override="https://www.youtube.com/watch?v=bxlmP2biXqk",
        caption="""Starscourge Radahn — the mightiest demigod, holding back the stars themselves. 🌠
The Radahn Festival summons every warrior in the Lands Between for the ultimate spectacle. Phase 2 meteor attack is one of the sickest boss entrances in gaming history.

#eldenring #radahn #starscourge #eldenringboss #fromsoftware #soulsborne #gaming #reels #gamereels #eldenringedit #radahnfestival

— Gaming News Daily""",
        hashtags="#eldenring #radahn #gaming #reels",
        notes="Elden Ring — Starscourge Radahn boss fight, 4K 60FPS",
    ),
    "godfrey_first_elden_lord": Scene(
        slug="godfrey_first_elden_lord",
        anime="Elden Ring",
        search_query="godfrey hoarah loux boss fight elden ring no commentary 4k",
        trim_start_s=200,
        duration_s=45,
        text_overlay="GODFREY — FIRST ELDEN LORD",
        url_override="https://www.youtube.com/watch?v=GRc2rqDDBGk",
        caption="""Godfrey, the First Elden Lord — and Hoarah Loux, Warrior. 💪
When the golden lion is cast aside and he comes at you barehanded... that's when you realize this man was a WARRIOR before he was a lord. The phase 2 transition cutscene is cinema.

#eldenring #godfrey #hoarahoux #firsteldenlord #eldenringboss #fromsoftware #soulsborne #gaming #reels #gamereels #eldenringedit

— Gaming News Daily""",
        hashtags="#eldenring #godfrey #gaming #reels",
        notes="Elden Ring — Godfrey, First Elden Lord / Hoarah Loux boss fight, 4K 60FPS",
    ),
    "kakashi_vs_kakuzu": Scene(
        slug="kakashi_vs_kakuzu",
        anime="Naruto Shippuden",
        search_query="kakashi raikiri kakuzu english dub naruto shippuden",
        url_override="https://www.youtube.com/watch?v=D0_Oy3CzeWU",
        trim_start_s=350,
        duration_s=60,
        text_overlay="KAKASHI VS KAKUZU — THE COPY NINJA",
        caption="""Kakashi Hatake faces Kakuzu of the Akatsuki — and shows why he's known as the Copy Ninja! Sharingan analysis, Raikiri precision, and pure tactical genius.

This fight is a masterclass in strategy. Kakashi doesn't just overpower his enemies — he out-thinks them. Every jutsu has a purpose.

#naruto #narutoshippuden #kakashi #kakuzu #kakashivskakuzu #copycatninja #sharingan #raikiri #akatsuki #anime #reels #animeedit #animeindia

— Anime News Daily""",
        hashtags="#naruto #kakashi #kakuzu #anime #reels",
        notes="Kakashi Hatake vs Kakuzu — Kakashi using Raikiri and Sharingan analysis in Naruto Shippuden English Dub",
    ),
    "roy_mustang_flame": Scene(
        slug="roy_mustang_flame",
        anime="Fullmetal Alchemist: Brotherhood",
        search_query="roy mustang flame alchemy english dub fullmetal alchemist brotherhood",
        trim_start_s=20,
        duration_s=40,
        text_overlay="ROY MUSTANG — THE FLAME ALCHEMIST",
        caption="""Roy Mustang's flame alchemy hits different. The way he snaps his fingers and entire battlefields ignite — absolute cinema. 🔥

This is why Mustang is one of the most dangerous characters in FMA. Not because of his power, but because he's patient enough to wait for the perfect moment.

#fullmetalalchemist #fmab #roymustang #flamealchemist #anime #animeedit #animeindia #mustang #animeedits

— Anime News Daily""",
        hashtags="#fullmetalalchemist #fmab #roymustang #anime",
        notes="Roy Mustang using flame alchemy against Lust in FMA Brotherhood",
    ),
    "death_note_delete": Scene(
        slug="death_note_delete",
        anime="Death Note",
        search_query="light yagami writing names delete delete death note english dub",
        trim_start_s=5,
        duration_s=35,
        text_overlay="LIGHT YAGAMI — DELETE DELETE DELETE",
        caption="""Light Yagami's first test of the Death Note is one of the most iconic moments in anime history. The way he frantically writes names to test the rules — pure chaos. 😈

This scene single-handedly established Death Note as a masterpiece of tension and psychological thriller.

#deathnote #lightyagami #deathnoteedit #anime #animeedit #kira #ryuk #animeindia #deathnotefan

— Anime News Daily""",
        hashtags="#deathnote #lightyagami #anime",
        notes="Light Yagami writing names in the Death Note — delete delete delete montage",
    ),
    "gojo_explains_nanami": Scene(
        slug="gojo_explains_nanami",
        anime="Jujutsu Kaisen",
        search_query="nanami vs mahito full fight english dub",
        url_override="https://www.youtube.com/watch?v=oR7EH-8GKAM",
        trim_start_s=20,
        duration_s=30,
        text_overlay="GOJO BREAKS DOWN — NANAMI'S POWER",
        caption="""GOJO BREAKS DOWN — NANAMI'S POWER
        """,
        hashtags="#jjk #nanami #gojo #jujutsukaisen",
        notes="Gojo breaks down Nanami's 3 techniques — Ratio, Overtime, Collapse",
    ),
    # ── FRESH SCENES — Trending Anime Clips ───────────────────────────────────
    "bleach_yoruichi_shunko": Scene(
        slug="bleach_yoruichi_shunko",
        anime="Bleach TYBW",
        search_query="yoruichi shunko raijin senkei bleach tybw english dub",
        url_override="https://youtu.be/3ksvYwXP9Hw",
        trim_start_s=5,
        duration_s=30,
        text_overlay="YORUICHI — SHUNKO: RAIJIN SENKEI",
        caption="""Yoruichi unleashes her ultimate technique against Askin. The God of Thunder in cat form. This is why she's a legend.

Who's stronger — Yoruichi or Kisuke? Drop your take below. 👇

#bleach #yoruichi #shunko #raijinsenkei #tybw #thousandyearbloodwar #anime #reels #bleachedit #animeindia

— Anime News Daily""",
        hashtags="#bleach #yoruichi #tybw #anime #reels",
        notes="Yoruichi's Shunko: Raijin Senkei vs Askin Nakk Le Vaar — Bleach TYBW Part 3, English Dub",
    ),
    "bleach_renji_vs_uryu": Scene(
        slug="bleach_renji_vs_uryu",
        anime="Bleach TYBW",
        search_query="renji vs uryu fight bleach tybw english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="RENJI VS URYU — FRIEND OR FOE",
        caption="""Renji vs Uryu in TYBW — two former allies clash. The stakes have never been higher.

Who's winning this fight? 👇

#bleach #renji #uryu #tybw #thousandyearbloodwar #anime #reels #bleachedit #animeindia

— Anime News Daily""",
        hashtags="#bleach #renji #uryu #tybw #anime #reels",
        notes="Renji Abarai vs Uryu Ishida — Bleach TYBW, frenemies clash",
    ),
    "bleach_toshiro_adult": Scene(
        slug="bleach_toshiro_adult",
        anime="Bleach TYBW",
        search_query="toshiro adult bankai hyorinmaru bleach tybw english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="TOSHIRO — ADULT BANKAI FORM",
        caption="""Toshiro Hitsugaya achieves his adult Bankai form against Mayuri's Nemu. The youngest captain finally lives up to his potential.

Is adult Toshiro top 5 captains now? 🔥

#bleach #toshiro #hitsugaya #hyorinmaru #tybw #bankai #anime #reels #bleachedit #animeindia

— Anime News Daily""",
        hashtags="#bleach #toshiro #tybw #bankai #anime #reels",
        notes="Toshiro Hitsugaya's adult Bankai form — Bleach TYBW, matured Hyorinmaru",
    ),
    "bleach_kenpachi_bankai": Scene(
        slug="bleach_kenpachi_bankai",
        anime="Bleach TYBW",
        search_query="kenpachi bankai bleach tybw english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="KENPACHI — BANKAI REVEAL",
        caption="""Kenpachi Zaraki finally unlocks his Bankai against Gerard Valkyrie. The strongest captain's true power unleashed.

This was worth the 20-year wait. Worth it? 👇

#bleach #kenpachi #zaraki #bankai #tybw #thousandyearbloodwar #anime #reels #bleachedit #animeindia

— Anime News Daily""",
        hashtags="#bleach #kenpachi #tybw #bankai #anime #reels",
        notes="Kenpachi Zaraki's Bankai reveal vs Gerard Valkyrie — Bleach TYBW",
    ),
    "onepiece_luffy_vs_kizaru": Scene(
        slug="onepiece_luffy_vs_kizaru",
        anime="One Piece",
        search_query="luffy vs kizaru gear 5 egghead english dub one piece",
        trim_start_s=5,
        duration_s=30,
        text_overlay="LUFFY VS KIZARU — GEAR 5 CLASH",
        caption="""Luffy in Gear 5 vs Admiral Kizaru on Egghead Island. The Sun God vs the Light Man.

Fastest man in One Piece vs the most ridiculous. Who takes it? 🏴‍☠️

#onepiece #luffy #kizaru #gear5 #egghead #onepieceedit #anime #reels #joyboy #animeindia

— Anime News Daily""",
        hashtags="#onepiece #luffy #kizaru #gear5 #anime #reels",
        notes="Luffy Gear 5 vs Kizaru — Egghead Island arc, English Dub",
    ),
    "onepiece_zoro_vs_lucci": Scene(
        slug="onepiece_zoro_vs_lucci",
        anime="One Piece",
        search_query="zoro vs lucci egghead english dub one piece",
        trim_start_s=5,
        duration_s=30,
        text_overlay="ZORO VS LUCCI — REMATCH",
        caption="""Zoro vs Lucci on Egghead — the rematch two decades in the making. The future Pirate King's right hand vs the strongest CP0 agent.

Who wins in their prime? 🗡️

#onepiece #zoro #lucci #egghead #cp0 #onepieceedit #anime #reels #roronoazoro #animeindia

— Anime News Daily""",
        hashtags="#onepiece #zoro #lucci #anime #reels",
        notes="Zoro vs Rob Lucci rematch — Egghead Island arc, English Dub",
    ),
    "onepiece_saturn_arrival": Scene(
        slug="onepiece_saturn_arrival",
        anime="One Piece",
        search_query="saturn gyuki form egghead english dub one piece",
        trim_start_s=5,
        duration_s=30,
        text_overlay="SAINT SATURN — GYUKI DESCENDS",
        caption="""Saint Jay Garcia Saturn transforms into his Gyuki form on Egghead. A mythical Zoan spider-bull with poison, flight, and telekinesis.

The Gorosei are not human. 🕷️

#onepiece #saturn #gorosei #gyuki #egghead #onepieceedit #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#onepiece #saturn #gorosei #egghead #anime #reels",
        notes="Saint Saturn's Gyuki form — Egghead Island, One Piece English Dub",
    ),
    "dandadan_okarun_first": Scene(
        slug="dandadan_okarun_first",
        anime="Dandadan",
        search_query="okarun first fight turbo granny english dub dandadan",
        trim_start_s=5,
        duration_s=30,
        text_overlay="OKARUN VS TURBO GRANNY",
        caption="""Ken Takakura's first fight as Okarun against Turbo Granny. Dandadan is the most chaotic anime of 2026.

Aliens, ghosts, and high school romance — peak fiction. 👽👻

#dandadan #okarun #turbogranny #anime #reels #dandadanedit #trending #animeindia

— Anime News Daily""",
        hashtags="#dandadan #okarun #anime #reels #trending",
        notes="Okarun's first fight with Turbo Granny's powers — Dandadan Episode 1, English Dub",
    ),
    "dandadan_momo_awakening": Scene(
        slug="dandadan_momo_awakening",
        anime="Dandadan",
        search_query="momo ayase powers awakening english dub dandadan",
        trim_start_s=5,
        duration_s=30,
        text_overlay="MOMO — PSYCHIC AWAKENING",
        caption="""Momo Ayase discovers her psychic powers against Serpo aliens. She's the brains AND the brawn of this duo.

Best female lead of 2026? Drop your take. 👇

#dandadan #momo #ayase #psychic #anime #reels #dandadanedit #trending #animeindia

— Anime News Daily""",
        hashtags="#dandadan #momo #anime #reels #trending",
        notes="Momo Ayase's psychic powers debut — Dandadan, English Dub",
    ),
    "dandadan_acrobatic_silly": Scene(
        slug="dandadan_acrobatic_silly",
        anime="Dandadan",
        search_query="acrobatic silly fight dandadan english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="DANDADAN — ACROBATIC SILLY",
        caption="""Acrobatic Silly — the creepiest villain in Dandadan. This fight scene is pure nightmare fuel animation.

Dandadan doesn't miss. 🔥

#dandadan #acrobaticsilly #anime #reels #dandadanedit #trending #horroranime #animeindia

— Anime News Daily""",
        hashtags="#dandadan #anime #reels #trending",
        notes="Acrobatic Silly fight — Dandadan, one of the best animated fights",
    ),
    "solo_jinwoo_vs_igris": Scene(
        slug="solo_jinwoo_vs_igris",
        anime="Solo Leveling",
        search_query="jinwoo vs igris english dub solo leveling season 1",
        trim_start_s=5,
        duration_s=30,
        text_overlay="JINWOO VS IGRIS — ARISE",
        caption="""Jinwoo vs Igris — the first knight of the Shadow Army. This fight made everyone fall in love with Solo Leveling.

Igris was the real MVP before Beru. Agree? 🗡️

#sololeveling #jinwoo #igris #arise #shadowarmy #anime #reels #sololevelingedit #animeindia

— Anime News Daily""",
        hashtags="#sololeveling #jinwoo #igris #anime #reels",
        notes="Sung Jinwoo vs Igris — Demon Castle arc, Solo Leveling S1, English Dub",
    ),
    "solo_jinwoo_cerberus": Scene(
        slug="solo_jinwoo_cerberus",
        anime="Solo Leveling",
        search_query="jinwoo vs cerberus demon castle english dub solo leveling",
        trim_start_s=5,
        duration_s=30,
        text_overlay="JINWOO VS CERBERUS — THREE HEADS",
        caption="""Three-headed demon dog guarding the Demon Castle. Jinwoo's first real test in Solo Leveling.

This fight scene had no business being this good. 🔥

#sololeveling #jinwoo #cerberus #demoncastle #anime #reels #sololevelingedit #animeindia

— Anime News Daily""",
        hashtags="#sololeveling #jinwoo #cerberus #anime #reels",
        notes="Sung Jinwoo vs Cerberus — Demon Castle entrance, Solo Leveling S1, English Dub",
    ),
    "solo_jinwoo_reawakening": Scene(
        slug="solo_jinwoo_reawakening",
        anime="Solo Leveling",
        search_query="jinwoo reawakening season 2 first fight english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="JINWOO REAWAKENED — S2 DEBUT",
        caption="""Jinwoo in Season 2 is a different beast. Cold, calculated, and unstoppable. The Shadow Monarch has arrived.

Season 2 Jinwoo > Season 1 Jinwoo? No debate. 👑

#sololeveling #jinwoo #reawakening #season2 #shadowmonarch #anime #reels #sololevelingedit #animeindia

— Anime News Daily""",
        hashtags="#sololeveling #jinwoo #reawakening #anime #reels",
        notes="Sung Jinwoo's Season 2 debut — Arise from the Shadow, English Dub",
    ),
    "frieren_fern_stark": Scene(
        slug="frieren_fern_stark",
        anime="Frieren: Beyond Journey's End",
        search_query="fern and stark fight together english dub frieren",
        trim_start_s=5,
        duration_s=30,
        text_overlay="FERN & STARK — TEAMWORK",
        caption="""Fern and Stark fighting side by side in the First-Class Mage Exam. The next generation surpasses the old.

Best duo in modern anime? 💙

#frieren #fern #stark #sousounofrieren #anime #reels #fantasy #mageexam #animeindia

— Anime News Daily""",
        hashtags="#frieren #fern #stark #anime #reels",
        notes="Fern and Stark fight together — First-Class Mage Exam arc, Frieren English Dub",
    ),
    "frieren_serie_reveal": Scene(
        slug="frieren_serie_reveal",
        anime="Frieren: Beyond Journey's End",
        search_query="serie the sage frieren english dub first class mage",
        trim_start_s=5,
        duration_s=30,
        text_overlay="SERIE — THE SAGE OF DESTRUCTION",
        caption="""Serie — the legendary Sage of Destruction and Frieren's former master. She's been alive for millennia and her power is terrifying.

Is Serie stronger than Frieren? 🤔

#frieren #serie #sageofdestruction #sousounofrieren #anime #reels #fantasy #animeindia

— Anime News Daily""",
        hashtags="#frieren #serie #anime #reels",
        notes="Serie the Sage of Destruction reveal — First-Class Mage Exam, Frieren English Dub",
    ),
    "kaiju_kafka_released": Scene(
        slug="kaiju_kafka_released",
        anime="Kaiju No. 8",
        search_query="kafka released from custody transforms kaiju no 8 english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="KAFKA UNLEASHED — NO. 8 RISES",
        caption="""Kafka Hibino released from JAKDF custody and immediately transforms. The Defense Force's most dangerous weapon is back.

From janitor to humanity's last hope. 🔥

#kaijuno8 #kafka #anime #reels #kaiju #animeedit #animeindia

— Anime News Daily""",
        hashtags="#kaijuno8 #kafka #anime #reels",
        notes="Kafka released from custody transforms — Kaiju No. 8, English Dub",
    ),
    "kaiju_hoshina_sword": Scene(
        slug="kaiju_hoshina_sword",
        anime="Kaiju No. 8",
        search_query="hoshina sword fight kaiju no 8 english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="HOSHINA — SWORD STYLE MASTER",
        caption="""Soshiro Hoshina — the vice-captain who wields dual blades like a demon. His sword style is the most beautiful in modern anime.

Hoshina's fight scenes are cinema. 🗡️

#kaijuno8 #hoshina #soshiro #anime #reels #kaiju #swordfight #animeindia

— Anime News Daily""",
        hashtags="#kaijuno8 #hoshina #anime #reels",
        notes="Soshiro Hoshina's sword style fight — Kaiju No. 8, English Dub",
    ),
    "drstone_senku_robot": Scene(
        slug="drstone_senku_robot",
        anime="Dr. STONE",
        search_query="senku why man robot reveal dr stone english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="SENKU — WHY-MAN'S TRUE FORM",
        caption="""Senku finally reaches the Why-Man — and the truth is beyond anything anyone expected. Dr. STONE's final mystery revealed.

10 billion percent peak fiction. 🔬

#drstone #senku #sciencewins #whyman #anime #reels #drstoneedit #animeindia

— Anime News Daily""",
        hashtags="#drstone #senku #anime #reels",
        notes="Why-Man robot reveal — Dr. STONE Science Future, English Dub",
    ),
    "drstone_rocket_launch": Scene(
        slug="drstone_rocket_launch",
        anime="Dr. STONE",
        search_query="dr stone rocket launch english dub science future",
        trim_start_s=5,
        duration_s=30,
        text_overlay="DR. STONE — ROCKET TO THE MOON",
        caption="""Dr. STONE builds a rocket and launches to the moon. From stone age to space age in one generation.

Only Senku could turn petrification into a space program. 🌙

#drstone #senku #rocket #science #anime #reels #drstoneedit #animeindia

— Anime News Daily""",
        hashtags="#drstone #senku #anime #reels",
        notes="Dr. STONE rocket launch to the moon — Science Future arc, English Dub",
    ),
    "cote_ayanokoji_housen": Scene(
        slug="cote_ayanokoji_housen",
        anime="Classroom of the Elite",
        search_query="ayanokoji vs housen fight english dub classroom of the elite season 4",
        trim_start_s=5,
        duration_s=25,
        text_overlay="AYANOKOJI VS HOUSEN — BEAST MODE",
        caption="""Ayanokoji vs Housen — the White Room's finest product faces the beast of Class C. No manipulation. No strategy. Pure physical dominance.

Ayanokoji in a street fight is terrifying. 🥶

#classroomoftheelite #ayanokoji #housen #cote #anime #reels #cotedit #animeindia

— Anime News Daily""",
        hashtags="#classroomoftheelite #ayanokoji #anime #reels",
        notes="Ayanokoji vs Housen — Season 4, Second Year arc, English Dub",
    ),
    "cote_ayanokoji_y1_final": Scene(
        slug="cote_ayanokoji_y1_final",
        anime="Classroom of the Elite",
        search_query="ayanokoji final exam year 1 classroom of the elite english dub",
        trim_start_s=5,
        duration_s=25,
        text_overlay="AYANOKOJI — THE MASTER PLAN",
        caption="""Ayanokoji executes his most brilliant scheme in the Year 1 Final Exam. Everyone is a pawn in his game.

He's not a villain. He's worse. ♟️

#classroomoftheelite #ayanokoji #mastermind #cote #anime #reels #cotedit #animeindia

— Anime News Daily""",
        hashtags="#classroomoftheelite #ayanokoji #anime #reels",
        notes="Ayanokoji's Year 1 Final Exam master plan — Classroom of the Elite, English Dub",
    ),
    "jjk_yuji_vs_mahito_final": Scene(
        slug="jjk_yuji_vs_mahito_final",
        anime="Jujutsu Kaisen",
        search_query="yuji vs mahito final fight shibuya english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="YUJI VS MAHITO — FINAL FIGHT",
        caption="""Yuji Itadori vs Mahito in Shibuya. The final confrontation that costs Yuji everything.

This fight broke the internet. Did Mahito deserve what he got? 💀

#jjk #yuji #mahito #shibuya #jujutsukaisen #anime #reels #jujutsukaisenedit #animeindia

— Anime News Daily""",
        hashtags="#jjk #yuji #mahito #shibuya #anime #reels",
        notes="Yuji vs Mahito final fight — Shibuya Incident arc, JJK S2, English Dub",
    ),
    "jjk_gojo_vs_toji": Scene(
        slug="jjk_gojo_vs_toji",
        anime="Jujutsu Kaisen",
        search_query="gojo vs toji hidden inventory english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="GOJO VS TOJI — THE AWAKENING",
        caption="""Gojo Satoru's awakening against Toji Fushiguro. The moment the strongest sorcerer was truly born.

Toji pushed Gojo to his limit — and created a monster. 👁️

#jjk #gojo #toji #hiddeninventory #jujutsukaisen #anime #reels #satorugojo #animeindia

— Anime News Daily""",
        hashtags="#jjk #gojo #toji #hiddeninventory #anime #reels",
        notes="Gojo vs Toji — Hidden Inventory arc, Gojo's awakening, JJK S2, English Dub",
    ),
    "jjk_yuta_vs_yuji": Scene(
        slug="jjk_yuta_vs_yuji",
        anime="Jujutsu Kaisen",
        search_query="yuta vs yuji culling games english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="YUTA VS YUJI — FRIEND OR FOE",
        caption="""Yuta Okkotsu vs Yuji Itadori in the Culling Games. The strongest sorcerer of today vs the vessel of Sukuna.

Who would win in a real fight? 🗡️

#jjk #yuta #yuji #cullinggames #jujutsukaisen #anime #reels #okkotsu #animeindia

— Anime News Daily""",
        hashtags="#jjk #yuta #yuji #cullinggames #anime #reels",
        notes="Yuta Okkotsu vs Yuji Itadori — Culling Games arc, JJK, English Dub",
    ),
    "jjk_hakari_vs_kashimo": Scene(
        slug="jjk_hakari_vs_kashimo",
        anime="Jujutsu Kaisen",
        search_query="hakari vs kashimo culling games english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="HAKARI VS KASHIMO — JACKPOT",
        caption="""Hakari's Domain Expansion vs Kashimo — the most underrated fight in JJK. Hakari hits the jackpot and becomes immortal.

Most fun fight in the Culling Games? 🎰

#jjk #hakari #kashimo #cullinggames #jujutsukaisen #anime #reels #domainexpansion #animeindia

— Anime News Daily""",
        hashtags="#jjk #hakari #kashimo #anime #reels",
        notes="Hakari vs Kashimo — Culling Games arc, Hakari's Domain Expansion, JJK English Dub",
    ),
    "tensura_rimuru_harvest": Scene(
        slug="tensura_rimuru_harvest",
        anime="That Time I Got Reincarnated as a Slime",
        search_query="rimuru harvest festival demon lord evolution english dub slime",
        trim_start_s=5,
        duration_s=30,
        text_overlay="RIMURU — HARVEST FESTIVAL",
        caption="""Rimuru's Harvest Festival evolution into a True Demon Lord. From slime to one of the strongest beings in existence.

The glow-up of the century. 💜

#tensura #rimuru #harvestfestival #demonlord #anime #reels #slime #animeindia

— Anime News Daily""",
        hashtags="#tensura #rimuru #anime #reels",
        notes="Rimuru's Harvest Festival evolution — That Time I Got Reincarnated as a Slime S4, English Dub",
    ),
    "witch_hat_coco_magic": Scene(
        slug="witch_hat_coco_magic",
        anime="Witch Hat Atelier",
        search_query="coco first magic witch hat atelier english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="COCO — MAGIC'S FIRST STEP",
        caption="""Coco's first encounter with magic in Witch Hat Atelier. The most beautiful anime of 2026 just got better.

This art style is unmatched. 🔮

#witchhatatelier #coco #magic #anime #reels #wholesome #fantasy #animeindia

— Anime News Daily""",
        hashtags="#witchhatatelier #coco #anime #reels",
        notes="Coco's first magic — Witch Hat Atelier, the breakout anime of 2026, English Dub",
    ),
    "mashle_dot_vs_abyss": Scene(
        slug="mashle_dot_vs_abyss",
        anime="Mashle: Magic and Muscles",
        search_query="dot vs abyss fight mashle divine visionary english dub",
        trim_start_s=5,
        duration_s=30,
        text_overlay="DOT VS ABYSS — FRIENDSHIP",
        caption="""Dot Barrett's fight against Abyss in the Divine Visionary exam. When friendship gives you the power to beat magic with sheer will.

Dot is the most underrated character in Mashle. 💪

#mashle #dotbarrett #magicandmuscles #anime #reels #mashleedit #animeindia

— Anime News Daily""",
        hashtags="#mashle #dot #anime #reels",
        notes="Dot vs Abyss — Divine Visionary Candidate Exam, Mashle S2, English Dub",
    ),
    "aot_armin_colossal": Scene(
        slug="aot_armin_colossal",
        anime="Attack on Titan",
        search_query="armin colossal titan transformation english dub attack on titan",
        trim_start_s=5,
        duration_s=30,
        text_overlay="ARMIN — COLLOSSAL TITAN DEBUT",
        caption="""Armin's first transformation into the Colossal Titan — wiping out the entire Marleyan fleet in one blast.

Eren was proud of him in this moment. 🔥

#attackontitan #armin #colossaltitan #aot #shingekinokyojin #anime #reels #aotfinalseason #animeindia

— Anime News Daily""",
        hashtags="#attackontitan #armin #aot #anime #reels",
        notes="Armin's Colossal Titan debut vs Marleyan fleet — AOT Final Season, English Dub",
    ),
    "aot_levi_zombies": Scene(
        slug="aot_levi_zombies",
        anime="Attack on Titan",
        search_query="levi vs beast titan season 4 english dub attack on titan",
        trim_start_s=5,
        duration_s=30,
        text_overlay="LEVI VS BEAST TITAN — ROUND 2",
        caption="""Levi Ackerman vs the Beast Titan — round 2 in the Final Season. Humanity's strongest gets his revenge.

Give up your dreams and die. 💀

#attackontitan #levi #beasttitan #aot #shingekinokyojin #anime #reels #leviackerman #animeindia

— Anime News Daily""",
        hashtags="#attackontitan #levi #beasttitan #aot #anime #reels",
        notes="Levi vs Beast Titan rematch — AOT Final Season, Episode 76, English Dub",
    ),
    "naruto_minato_vs_obito": Scene(
        slug="naruto_minato_vs_obito",
        anime="Naruto Shippuden",
        search_query="minato vs obito full fight english dub naruto shippuden",
        trim_start_s=5,
        duration_s=30,
        text_overlay="MINATO VS OBITO — FATHER VS STUDENT",
        caption="""Minato Namikaze vs Tobi — the Fourth Hokage faces his former student. The fastest shinobi alive vs the man who started the war.

Minato's speed is still unmatched. ⚡

#naruto #minato #obito #tobi #narutoshippuden #fourthhokage #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#naruto #minato #obito #anime #reels",
        notes="Minato Namikaze vs Obito Uchiha (Tobi) — Naruto Shippuden, 4th Great Ninja War, English Dub",
    ),
    "naruto_sasuke_vs_itachi_final": Scene(
        slug="naruto_sasuke_vs_itachi_final",
        anime="Naruto Shippuden",
        search_query="sasuke vs itachi final fight english dub naruto shippuden",
        trim_start_s=5,
        duration_s=30,
        text_overlay="SASUKE VS ITACHI — FINAL SHOWDOWN",
        caption="""Sasuke vs Itachi — the brother's final confrontation. Years of hatred, lies, and manipulation culminated in this one battle.

Itachi was carrying the heaviest burden in anime. 😭

#naruto #sasuke #itachi #narutoshippuden #uchiha #anime #reels #sasugay #animeindia

— Anime News Daily""",
        hashtags="#naruto #sasuke #itachi #anime #reels",
        notes="Sasuke Uchiha vs Itachi Uchiha — final battle, Naruto Shippuden, English Dub",
    ),
    "haikyuu_karasuno_vs_shiratorizawa": Scene(
        slug="haikyuu_karasuno_vs_shiratorizawa",
        anime="Haikyuu!!",
        search_query="karasuno vs shiratorizawa final set english dub haikyuu",
        trim_start_s=5,
        duration_s=30,
        text_overlay="HAIKYUU — THE FINAL SET",
        caption="""Karasuno vs Shiratorizawa — the final set that decided who goes to Nationals. Ushijima's power vs Karasuno's unity.

Most emotional match in Haikyuu? 🏐

#haikyuu #karasuno #shiratorizawa #ushijima #hinata #anime #reels #haikyuuedit #animeindia

— Anime News Daily""",
        hashtags="#haikyuu #karasuno #shiratorizawa #anime #reels",
        notes="Karasuno vs Shiratorizawa — Spring Tournament qualifiers final, Haikyuu!! S3, English Dub",
    ),
    "onepiece_shamrock_elbaf": Scene(
        slug="onepiece_shamrock_elbaf",
        anime="One Piece",
        search_query="shamrock reveals himself holy knights elbaf one piece english dub",
        url_override="https://www.youtube.com/watch?v=AABdZFBkOdk",
        trim_start_s=2,
        duration_s=28,
        text_overlay="SHAMROCK — THE OTHER SON",
        caption="""Shamrock Figarland — Shanks' twin brother and the leader of the Holy Knights. His arrival in Elbaf changes everything we know about the Figarland bloodline.

The strongest family in One Piece just got bigger. 👑🔥

#onepiece #shamrock #figarland #shanks #holyknights #elbaf #onepieceedit #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#onepiece #shamrock #figarland #holyknights #elbaf #anime #reels",
        notes="Shamrock Figarland reveal — Holy Knights arrive in Elbaf, One Piece manga/anime",
    ),
    "onepiece_loki_elbaf": Scene(
        slug="onepiece_loki_elbaf",
        anime="One Piece",
        search_query="loki elbaf one piece english dub legendary warrior",
        url_override="https://www.youtube.com/watch?v=AABdZFBkOdk",
        trim_start_s=2,
        duration_s=28,
        text_overlay="LOKI — THE SUN GOD OF ELBAF",
        caption="""Loki, the Accursed Prince of Elbaf — feared by his own people, chained for centuries. But the truth behind his legend runs deeper than anyone knows.

The real Sun God might already be in chains. 🔥⛓️

#onepiece #loki #elbaf #sun #god #onepieceedit #anime #reels #loki #animeindia

— Anime News Daily""",
        hashtags="#onepiece #loki #elbaf #anime #reels",
        notes="Loki the Accursed Prince — Elbaf arc, One Piece, English Dub",
    ),

    # ── Bleach TYBW — Premium Bankai Scenes ──
    "kenpachi_bankai": Scene(
        slug="kenpachi_bankai",
        anime="Bleach",
        search_query="kenpachi bankai first time english dub bleach tybw",
        trim_start_s=25,
        duration_s=40,
        text_overlay="BANKAI — Kenpachi Zaraki",
        caption="""Kenpachi Zaraki finally achieves Bankai for the first time against Gremmy Thoumeaux. The strongest Soul Reaper without a Bankai — until now.

#bleach #kenpachi #zaraki #bankai #tybw #bleachedit #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#bleach #kenpachi #bankai #tybw",
        notes="Kenpachi's first Bankai — TYBW arc, Bleach, English Dub",
        category="power_up",
    ),
    "toshiro_bankai": Scene(
        slug="toshiro_bankai",
        anime="Bleach",
        search_query="toshiro adult bankai english dub bleach tybw",
        trim_start_s=20,
        duration_s=40,
        text_overlay="BANKAI — Daiguren Hyōrinmaru",
        caption="""Toshiro Hitsugaya's matured Bankai against Gerard Valkyrie. The prodigy captain finally reaches his full potential.

#bleach #hitsugaya #toshiro #bankai #daigurenhyorinmaru #tybw #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#bleach #hitsugaya #bankai #tybw",
        notes="Toshiro's matured Bankai — TYBW arc, Bleach, English Dub",
        category="power_up",
    ),
    "renji_true_bankai": Scene(
        slug="renji_true_bankai",
        anime="Bleach",
        search_query="renji true bankai soo zabimaru english dub bleach tybw",
        trim_start_s=15,
        duration_s=35,
        text_overlay="BANKAI — Sōō Zabimaru",
        caption="""Renji Abarai reveals his true Bankai against Mask De Masculine. The lieutenent finally stands as a true warrior.

#bleach #renji #abarai #truebankai #soozabimaru #tybw #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#bleach #renji #bankai #tybw",
        notes="Renji's true Bankai reveal — TYBW arc, Bleach, English Dub",
        category="power_up",
    ),
    "rukia_bankai": Scene(
        slug="rukia_bankai",
        anime="Bleach",
        search_query="rukia bankai hakka no togame english dub bleach tybw",
        trim_start_s=30,
        duration_s=40,
        text_overlay="BANKAI — Hakka no Togame",
        caption="""Rukia Kuchiki achieves Bankai against Äs Nödt. The frozen flower blooms — absolute zero in human form.

#bleach #rukia #kuchiki #bankai #hakkanotogame #tybw #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#bleach #rukia #bankai #tybw",
        notes="Rukia's Bankai debut — TYBW arc, Bleach, English Dub",
        category="power_up",
    ),
    "yamamoto_bankai": Scene(
        slug="yamamoto_bankai",
        anime="Bleach",
        search_query="yamamoto bankai zanka no tachi english dub bleach tybw",
        trim_start_s=25,
        duration_s=40,
        text_overlay="BANKAI — Zanka no Tachi",
        caption="""Head Captain Yamamoto's Bankai incinerates reality itself. The strongest Bankai in Soul Society history — north, south, east, west.

#bleach #yamamoto #genryusai #bankai #zankanotachi #tybw #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#bleach #yamamoto #bankai #tybw",
        notes="Yamamoto's Bankai — TYBW arc, Bleach, English Dub",
        category="power_up",
    ),
    "ichibei_vs_yhwach": Scene(
        slug="ichibei_vs_yhwach",
        anime="Bleach",
        search_query="ichibei vs yhwach english dub bleach tybw",
        trim_start_s=20,
        duration_s=35,
        text_overlay="ICHIBEI VS YHWACH — THE MONK",
        caption="""Ichibē Hyōsube, the Monk Who Calls the True Name, takes on Yhwach. The original Soul Reaper shows why he's the gatekeeper of the Soul King.

#bleach #ichibei #yhwach #tybw #soulking #anime #reels #bleachedit #animeindia

— Anime News Daily""",
        hashtags="#bleach #ichibei #yhwach #tybw",
        notes="Ichibei vs Yhwach — TYBW arc, Bleach, English Dub",
        category="fight",
    ),
    "sasakibe_bankai": Scene(
        slug="sasakibe_bankai",
        anime="Bleach",
        search_query="chojiro sasakibe bankai koko gonryo rikyu english dub bleach",
        trim_start_s=0,
        duration_s=16,
        url_override="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        text_overlay="KŌKŌ GONRYŌ RIKYŪ — Chōjirō Sasakibe",
        caption="""Chōjirō Sasakibe — Kōkō Gonryō Rikyū: The Golden-Bright Spirit-Severing Imperial Palace

As Captain Yamamoto's lieutenant for over 2,000 years, Sasakibe developed a Bankai of devastating lightning. He was the first in the Gotei 13 to achieve Bankai, and Yamamoto himself called it \"the finest lightning Bankai ever.\"

When unleashed, it manifests as a golden palace surrounded by raging thunderstorms — capable of summoning colossal lightning pillars from the sky that can vaporize everything in their path. A true testament that even lieutenants wield power to rival captains.

Sasakibe never sought the spotlight, but his Bankai spoke louder than any title.

#Bleach #Bankai #fyp #Anime #TYBW #AnimeEdit #AnimeReels #Reels #foryou #viral""",
        hashtags="#Bleach #Bankai #fyp #Anime #TYBW #AnimeEdit #AnimeReels #Reels #foryou #viral",
        notes="Chojiro Sasakibe Bankai reveal — TYBW arc, Bleach, English Dub",
        category="power_up",
    ),

    # ── Hunter x Hunter ──
    "gon_vs_pitou": Scene(
        slug="gon_vs_pitou",
        anime="Hunter x Hunter",
        search_query="gon vs pitou adult transformation english dub hunter x hunter 2011",
        trim_start_s=45,
        duration_s=40,
        text_overlay="GON VS PITOU — THE SACRIFICE",
        caption="""Gon trades everything for power against Pitou. The moment he becomes an adult — and loses himself in the process.

#hunterxhunter #gon #freecss #pitou #chimeraant #hxh #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#hunterxhunter #gon #pitou #hxh",
        notes="Gon's transformation vs Pitou — Chimera Ant arc, HxH 2011, English Dub",
        category="power_up",
    ),
    "killua_godspeed": Scene(
        slug="killua_godspeed",
        anime="Hunter x Hunter",
        search_query="killua godspeed youpi english dub hunter x hunter 2011",
        trim_start_s=20,
        duration_s=40,
        text_overlay="KILLUA — GODSPEED",
        caption="""Killua activates Godspeed against Youpi. Lightning incarnate — the ultimate assassin technique passed down by the Zoldyck family.

#hunterxhunter #killua #zoldyck #godspeed #youpi #hxh #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#hunterxhunter #killua #godspeed #hxh",
        notes="Killua Godspeed debut — Chimera Ant arc, HxH 2011, English Dub",
        category="power_up",
    ),
    "netero_vs_meruem": Scene(
        slug="netero_vs_meruem",
        anime="Hunter x Hunter",
        search_query="netero vs meruem 100 type guanyin bodhisattva english dub hxh",
        trim_start_s=30,
        duration_s=45,
        text_overlay="NETERO VS MERUEM — ZERO HAND",
        caption="""The Chairman of the Hunter Association goes all out against the Chimera Ant King. 100-Type Guanyin Bodhisattva — the pinnacle of Nen.

#hunterxhunter #netero #meruem #chimeraant #hxh #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#hunterxhunter #netero #meruem #hxh",
        notes="Netero vs Meruem final battle — Chimera Ant arc, HxH 2011, English Dub",
        category="fight",
    ),
    "chrollo_vs_hisoka": Scene(
        slug="chrollo_vs_hisoka",
        anime="Hunter x Hunter",
        search_query="chrollo vs hisoka full fight english dub hunter x hunter 2011",
        trim_start_s=20,
        duration_s=40,
        text_overlay="CHROLLO VS HISOKA — HEAVEN'S ARENA",
        caption="""The Phantom Troupe leader vs the Magician. Chrollo's Book of the Great Spell vs Hisoka's Bungee Gum — a clash of tactical genius.

#hunterxhunter #chrollo #hisoka #phantomtroupe #hxh #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#hunterxhunter #chrollo #hisoka #hxh",
        notes="Chrollo vs Hisoka — Heavens Arena arc, HxH 2011, English Dub",
        category="fight",
    ),
    "kurapika_emperor_time": Scene(
        slug="kurapika_emperor_time",
        anime="Hunter x Hunter",
        search_query="kurapika emperor time uvogin chain jail english dub hunter x hunter",
        trim_start_s=35,
        duration_s=35,
        text_overlay="KURAPIKA — EMPEROR TIME",
        caption="""Kurapika activates Emperor Time and Chain Jail against Uvogin. The last Kurta clan member avenges his people.

#hunterxhunter #kurapika #emperor #time #chainjail #hxh #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#hunterxhunter #kurapika #emperor #time #hxh",
        notes="Kurapika vs Uvogin — Yorknew City arc, HxH 2011, English Dub",
        category="fight",
    ),

    # ── Demon Slayer ──
    "rengoku_vs_akaza": Scene(
        slug="rengoku_vs_akaza",
        anime="Demon Slayer",
        search_query="rengoku vs akaza final fight english dub demon slayer mugen train",
        trim_start_s=30,
        duration_s=45,
        text_overlay="RENGOKU VS AKAZA — FLAME PILLAR",
        caption="""Kyojuro Rengoku gives everything against Akaza on the Mugen Train. The Flame Pillar burns brightest in his final stand.

#demonslayer #rengoku #akaza #mugentrain #flamepillar #kimetsunoyaiba #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#demonslayer #rengoku #akaza #mugentrain",
        notes="Rengoku vs Akaza — Mugen Train arc, Demon Slayer, English Dub",
        category="fight",
    ),
    "tengen_vs_gyutaro": Scene(
        slug="tengen_vs_gyutaro",
        anime="Demon Slayer",
        search_query="tengen vs gyutaro musical score technique english dub demon slayer",
        trim_start_s=25,
        duration_s=45,
        text_overlay="TENGEN VS GYUTARO — SOUND PILLAR",
        caption="""Tengen Uzui unleashes his Musical Score Technique against Gyutaro. The Sound Pillar fights to protect his wives at all costs.

#demonslayer #tengen #uzui #gyutaro #daki #soundpillar #kimetsunoyaiba #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#demonslayer #tengen #gyutaro #entertainmentdistrict",
        notes="Tengen vs Gyutaro — Entertainment District arc, Demon Slayer, English Dub",
        category="fight",
    ),
    "muichiro_marked": Scene(
        slug="muichiro_marked",
        anime="Demon Slayer",
        search_query="muichiro marked form mist pillar vs kokushibo english dub demon slayer",
        trim_start_s=20,
        duration_s=40,
        text_overlay="MUCHIRO — THE MIST PILLAR AWAKENS",
        caption="""Muichiro Tokito awakens his Demon Slayer Mark against Kokushibo. The Mist Pillar's talent blooms in the face of certain death.

#demonslayer #muichiro #tokito #mistpillar #kokushibo #kimetsunoyaiba #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#demonslayer #muichiro #mistpillar #kokushibo",
        notes="Muichiro marks — Swordsmith Village arc, Demon Slayer, English Dub",
        category="power_up",
    ),
    "tanjiro_hinokami_kagura": Scene(
        slug="tanjiro_hinokami_kagura",
        anime="Demon Slayer",
        search_query="tanjiro hinokami kagura dance vs rui english dub demon slayer",
        trim_start_s=30,
        duration_s=35,
        text_overlay="TANJIRO — HINOKAMI KAGURA",
        caption="""Tanjiro awakens the Sun Breathing technique passed down through his family for generations. The Hinokami Kagura burns through Rui's threads.

#demonslayer #tanjiro #hinokamikagura #sunbreathing #rui #kimetsunoyaiba #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#demonslayer #tanjiro #hinokamikagura #sunbreathing",
        notes="Tanjiro Hinokami Kagura debut — Mount Natagumo arc, Demon Slayer, English Dub",
        category="power_up",
    ),
    "zenitsu_thunder_bed": Scene(
        slug="zenitsu_thunder_bed",
        anime="Demon Slayer",
        search_query="zenitsu thunder breathing first form sleeping english dub demon slayer",
        trim_start_s=15,
        duration_s=30,
        text_overlay="ZENITSU — THUNDER BREATHING",
        caption="""Zenitsu Agatsuma unconscious is stronger than most slayers awake. Thunder Breathing First Form — Thunderclap and Flash.

#demonslayer #zenitsu #thunder #breathing #thunderclap #kimetsunoyaiba #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#demonslayer #zenitsu #thunderbreathing #kimetsunoyaiba",
        notes="Zenitsu's first Thunder Breathing — Mount Natagumo arc, Demon Slayer, English Dub",
        category="fight",
    ),

    # ── Code Geass ──
    "zero_requiem": Scene(
        slug="zero_requiem",
        anime="Code Geass",
        search_query="zero requiem lelouch final scene english dub code geass",
        trim_start_s=45,
        duration_s=45,
        text_overlay="ZERO REQUIEM — THE FINAL SCHEME",
        caption="""Lelouch vi Britannia's ultimate plan — Zero Requiem. He becomes the villain the world needs to unite against. The greatest ending in anime history.

#codegeass #lelouch #zerorequiem #zero #anime #reels #codegeassedit #animeindia

— Anime News Daily""",
        hashtags="#codegeass #lelouch #zerorequiem #zero",
        notes="Zero Requiem final scene — Code Geass R2, English Dub",
        category="reveal",
    ),
    "lelouch_final_speech": Scene(
        slug="lelouch_final_speech",
        anime="Code Geass",
        search_query="lelouch final speech zero requiem english dub code geass r2",
        trim_start_s=30,
        duration_s=40,
        text_overlay="ALL HAIL LELOUCH — THE TYRANT",
        caption="""Lelouch's final address as the Demon Emperor. He sacrificed everything — his humanity, his friends, his life — for a world without lies.

#codegeass #lelouch #demonic #emperor #allhaillelouch #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#codegeass #lelouch #allhaillelouch #anime",
        notes="Lelouch's final speech — Code Geass R2, English Dub",
        category="reveal",
    ),
    "lelouch_geass_caught": Scene(
        slug="lelouch_geass_caught",
        anime="Code Geass",
        search_query="lelouch geass revealed euphie english dub code geass",
        trim_start_s=25,
        duration_s=35,
        text_overlay="LELOUCH'S GEASS — THE ACCIDENT",
        caption="""Lelouch's Geass spirals out of control during the SAZ inauguration. One of the most heartbreaking moments in anime — his Geass on Euphemia goes permanent.

#codegeass #lelouch #euphie #geass #euphemia #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#codegeass #lelouch #geass #euphemia",
        notes="Lelouch's Geass accident with Euphemia — Code Geass R1, English Dub",
        category="thriller",
    ),

    # ── Fullmetal Alchemist Brotherhood ──
    "mustang_vs_envy": Scene(
        slug="mustang_vs_envy",
        anime="Fullmetal Alchemist",
        search_query="roy mustang vs envy full fight english dub fmab",
        trim_start_s=20,
        duration_s=45,
        text_overlay="MUSTANG VS ENVY — FLAME VENGEANCE",
        caption="""Roy Mustang unleashes his fury on Envy for Hughes. The Flame Alchemist becomes a living hell — Hughes' killer learns what vengeance means.

#fullmetalalchemist #fmab #mustang #envy #flamealchemist #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#fullmetalalchemist #mustang #envy #fmab",
        notes="Mustang vs Envy — FMAB, English Dub",
        category="fight",
    ),
    "ed_vs_father": Scene(
        slug="ed_vs_father",
        anime="Fullmetal Alchemist",
        search_query="edward elric vs father final battle english dub fmab",
        trim_start_s=30,
        duration_s=45,
        text_overlay="ED VS FATHER — THE FINAL ALCHEMY",
        caption="""Edward Elric vs Father in the final battle. Alchemy's ultimate truth — equivalent exchange against the being who consumed God.

#fullmetalalchemist #fmab #edward #elric #father #anime #reels #animeindia

— Anime News Daily""",
        hashtags="#fullmetalalchemist #edward #father #fmab",
        notes="Ed vs Father final battle — FMAB, English Dub",
        category="fight",
    ),

    # ── Bankai Compilation Clips (Salles TV "All Bankai TYBW" 3.1M views) ──
    # Timestamps from silence detection on compilation (299.8s total)
    # 00_sasakibe_bankai already published via url_override (0-16s)
    "bankai_01": Scene(
        slug="bankai_01",
        anime="Bleach",
        search_query="bleach tybw bankai compilation",
        trim_start_s=18,
        duration_s=24,
        url_override="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        text_overlay="BANKAI — SHATTERING THE SKY",
        caption="""Another devastating Bankai from the Thousand-Year Blood War arc. Bleach TYBW continues to deliver some of the most spectacular Bankai reveals in anime history.

The animation, the music, the buildup — every second is pure hype.

Which Bankai is your favorite? Drop it below 👇

#Bleach #Bankai #TYBW #fyp #Anime #Reels #viral #AnimeEdit #AnimeReels #foryou""",
        hashtags="#Bleach #Bankai #fyp #TYBW #Anime #AnimeEdit #AnimeReels #Reels #viral #foryou",
        notes="Bankai compilation clip 01 (24s) — TYBW arc, Bleach, English Dub",
        category="power_up",
        division=5,
    ),
    "bankai_02a": Scene(
        slug="bankai_02a",
        anime="Bleach",
        search_query="bleach tybw bankai compilation",
        trim_start_s=43,
        duration_s=20,
        url_override="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        text_overlay="BANKAI — FIRST STRIKE",
        caption="""The first of two Bankai reveals in this segment. TYBW delivers one incredible awakening after another with no breaks in between.

This is peak Bleach — every captain bringing their absolute best.

Which Bankai hits harder? Drop your pick below 👇

#Bleach #Bankai #TYBW #fyp #Anime #Reels #viral #AnimeEdit #AnimeReels #foryou""",
        hashtags="#Bleach #Bankai #fyp #TYBW #Anime #AnimeEdit #AnimeReels #Reels #viral #foryou",
        notes="Bankai compilation 02a (20s) — TYBW arc, Bleach, English Dub",
        category="power_up",
        division=5,
    ),
    "bankai_02b": Scene(
        slug="bankai_02b",
        anime="Bleach",
        search_query="bleach tybw bankai compilation",
        trim_start_s=63,
        duration_s=20,
        url_override="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        text_overlay="BANKAI — SECOND WAVE",
        caption="""The second Bankai in this back-to-back sequence. TYBW doesn't give you time to breathe — one epic reveal after another.

The animation quality in this arc is on another level entirely.

#Bleach #Bankai #TYBW #fyp #Anime #Reels #viral #AnimeEdit #AnimeReels #foryou""",
        hashtags="#Bleach #Bankai #fyp #TYBW #Anime #AnimeEdit #AnimeReels #Reels #viral #foryou",
        notes="Bankai compilation 02b (20s) — TYBW arc, Bleach, English Dub",
        category="power_up",
        division=5,
    ),
    "bankai_03": Scene(
        slug="bankai_03",
        anime="Bleach",
        search_query="bleach tybw bankai compilation",
        trim_start_s=88,
        duration_s=20,
        url_override="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        text_overlay="BANKAI — THE AWAKENING",
        caption="""Some Bankai are earned through centuries of training. Others are born from pure instinct. This one changes everything.

Bleach TYBW at its finest.

#Bleach #Bankai #TYBW #fyp #Anime #Reels #viral #AnimeEdit #AnimeReels #foryou""",
        hashtags="#Bleach #Bankai #fyp #TYBW #Anime #AnimeEdit #AnimeReels #Reels #viral #foryou",
        notes="Bankai compilation clip 03 (20s) — TYBW arc, Bleach, English Dub",
        category="power_up",
        division=5,
    ),
    "bankai_04": Scene(
        slug="bankai_04",
        anime="Bleach",
        search_query="bleach tybw bankai compilation",
        trim_start_s=108,
        duration_s=10,
        url_override="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        text_overlay="BANKAI — A MOMENT OF GLORY",
        caption="""Even the briefest Bankai moment can leave the biggest impact. TYBW never wastes a single frame.

Bleach animation at its absolute peak.

#Bleach #Bankai #TYBW #fyp #Anime #Reels #viral #AnimeEdit #AnimeReels #foryou""",
        hashtags="#Bleach #Bankai #fyp #TYBW #Anime #AnimeEdit #AnimeReels #Reels #viral #foryou",
        notes="Bankai compilation clip 04 (10s) — TYBW arc, Bleach, English Dub",
        category="power_up",
        division=5,
    ),
    "bankai_05": Scene(
        slug="bankai_05",
        anime="Bleach",
        search_query="bleach tybw bankai compilation",
        trim_start_s=122,
        duration_s=13,
        url_override="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        text_overlay="BANKAI — RELENTLESS FURY",
        caption="""Pure, unfiltered Bankai power. When a Shinigami's soul is pushed to its absolute limit, this is what emerges.

TYWB continues to raise the bar for anime battles.

#Bleach #Bankai #TYBW #fyp #Anime #Reels #viral #AnimeEdit #AnimeReels #foryou""",
        hashtags="#Bleach #Bankai #fyp #TYBW #Anime #AnimeEdit #AnimeReels #Reels #viral #foryou",
        notes="Bankai compilation clip 05 (13s) — TYBW arc, Bleach, English Dub",
        category="power_up",
        division=5,
    ),
    "bankai_06": Scene(
        slug="bankai_06",
        anime="Bleach",
        search_query="bleach tybw bankai compilation",
        trim_start_s=154,
        duration_s=30,
        url_override="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        text_overlay="BANKAI — GOTEI 13'S FINEST",
        caption="""The full might of the Gotei 13's Bankai arsenal. When the Soul Society fights for survival, average is not an option.

Bleach TYBW — the war arc that changed everything.

#Bleach #Bankai #TYBW #fyp #Anime #Reels #viral #AnimeEdit #AnimeReels #foryou""",
        hashtags="#Bleach #Bankai #fyp #TYBW #Anime #AnimeEdit #AnimeReels #Reels #viral #foryou",
        notes="Bankai compilation clip 06 (30s) — TYBW arc, Bleach, English Dub",
        category="power_up",
        division=5,
    ),
    "bankai_07": Scene(
        slug="bankai_07",
        anime="Bleach",
        search_query="bleach tybw bankai compilation",
        trim_start_s=258,
        duration_s=30,
        url_override="https://www.youtube.com/watch?v=0Q1aF3uGX7I",
        text_overlay="BANKAI — THE FINAL STAND",
        caption="""In the face of impossible odds, the strongest Bankai emerge. The final moments of this compilation showcase Bleach at its most epic.

Save for later 📌 Which character's Bankai hits hardest?

#Bleach #Bankai #TYBW #fyp #Anime #Reels #viral #AnimeEdit #AnimeReels #foryou""",
        hashtags="#Bleach #Bankai #fyp #TYBW #Anime #AnimeEdit #AnimeReels #Reels #viral #foryou",
        notes="Bankai compilation clip 07 (30s) — TYBW arc, Bleach, English Dub",
        category="power_up",
        division=5,
    ),
    "tybw_calamity_yoruichi": Scene(
        slug="tybw_calamity_yoruichi",
        anime="Bleach: Thousand-Year Blood War - The Calamity",
        search_query="yoruichi thunder cat form bleach tybw part 4 calamity english dub",
        trim_start_s=10,
        duration_s=35,
        text_overlay="THE THUNDER CAT RETURNS — TYBW PART 4",
        caption="""TYBW Part 4 'The Calamity' is HERE. Yoruichi's Thunder Cat form is a top-5 anime moment of 2026.

Tell me this isn't the hypest reveal of the summer 👇

#Bleach #TYBW #TheCalamity #Yoruichi #Anime #Reels #viral #AnimeEdit #fyp""",
        hashtags="#Bleach #TYBW #Yoruichi #AnimeEdit #Reels",
        notes="TYBW Part 4 'The Calamity' Ep 1 (Jul 25 2026) — Yoruichi Thunder Cat form. The biggest franchise moment of Summer 2026.",
        category="power_up",
        division=1,
        match_require="yoruichi|thunder cat|cat form",
    ),
    "tybw_calamity_uryu": Scene(
        slug="tybw_calamity_uryu",
        anime="Bleach: Thousand-Year Blood War - The Calamity",
        search_query="uryu vs haschwalth bleach tybw part 4 calamity english dub",
        trim_start_s=5,
        duration_s=35,
        text_overlay="URYU VS HASCHWALTH — THE SCHRIFT SHOWDOWN",
        caption="""The Uryu vs Haschwalth confrontation finally drops in TYBW Part 4. Years of setup, one battle.

Team Uryu or Team Jugram? Pick a side 👇

#Bleach #TYBW #Uryu #Haschwalth #Anime #Reels #AnimeEdit #viral #fyp""",
        hashtags="#Bleach #TYBW #Uryu #AnimeEdit #Reels",
        notes="TYBW Part 4 'The Calamity' — Uryu vs Haschwalth. Threshold-crossing matchup teased in the Jul 2026 trailer.",
        category="fight",
        division=1,
        match_require="uryu|haschwalth",
    ),
    "witch_hat_ep5": Scene(
        slug="witch_hat_ep5",
        anime="Witch Hat Atelier",
        search_query="witch hat atelier episode 5 fight scene 2026",
        trim_start_s=5,
        duration_s=35,
        text_overlay="WITCH HAT EP 5 — MOVIE-LEVEL ANIMATION",
        caption="""Summer 2026's hidden gem. Witch Hat Atelier Ep 5 has a fight scene rivaling movie animation.

Is anyone else watching this masterpiece? 👇

#WitchHatAtelier #Anime #Summer2026 #NewAnime #AnimeEdit #Reels #fyp #viral""",
        hashtags="#WitchHatAtelier #Anime #Summer2026 #AnimeEdit #Reels",
        notes="Summer 2026 seasonal — Ep 5 fight scene rivaling movie animation (anime news). Threshold-crossing hidden gem.",
        category="fight",
        division=1,
        match_require="witch hat",
    ),
    "tanya_s2_poll_king": Scene(
        slug="tanya_s2_poll_king",
        anime="Saga of Tanya the Evil II",
        search_query="saga of tanya the evil season 2 best moments 2026",
        trim_start_s=10,
        duration_s=35,
        text_overlay="#1 IN THE SUMMER 2026 POLL — TANYA II",
        caption="""Saga of Tanya the Evil II is the #1 fan-voted anime of Summer 2026. Outsmarting an entire army was just the warm-up.

Best Tanya moment this season? Drop it 👇

#SagaOfTanya #Tanya #YoujoSenki #Summer2026 #Anime #Reels #AnimeEdit #fyp #viral""",
        hashtags="#SagaOfTanya #Tanya #YoujoSenki #Summer2026 #AnimeEdit",
        notes="Anime Corner Summer 2026 Week 3 poll #1 (5.78%). Threshold-crossing: the season's top fan-voted title.",
        category="fight",
        division=1,
        match_require="tanya",
    ),
    "mushoku_s3_hype": Scene(
        slug="mushoku_s3_hype",
        anime="Mushoku Tensei: Jobless Reincarnation Season 3",
        search_query="mushoku tensei season 3 best moments 2026",
        trim_start_s=10,
        duration_s=35,
        text_overlay="MUSHOKU TENSEI S3 — THE COMEBACK SEASON",
        caption="""Mushoku Tensei Season 3 sits at #4 in the Summer 2026 fan poll. This season is on another level.

What scene broke you this week? 👇

#MushokuTensei #Anime #Summer2026 #Isekai #AnimeEdit #Reels #fyp #viral""",
        hashtags="#MushokuTensei #Anime #Summer2026 #Isekai #AnimeEdit",
        notes="Anime Corner Summer 2026 Week 3 poll #4 (4.35%). Fresh-season hype with huge franchise following.",
        category="power_up",
        division=1,
        match_require="mushoku",
    ),
    "kaiju_caramelise_ep5": Scene(
        slug="kaiju_caramelise_ep5",
        anime="Kaiju Girl Caramelise",
        search_query="kaiju girl caramelise episode 5 2026",
        trim_start_s=5,
        duration_s=35,
        text_overlay="KAIJU GIRL — SUMMER 2026'S SWEETEST SURPRISE",
        caption="""Kaiju Girl Caramelise Ep 5 just aired — AniList's freshly-released pick for the week. Rom-com + kaiju chaos.

Are you watching this one? 👇

#KaijuGirlCaramelise #Anime #Summer2026 #NewAnime #Romance #AnimeEdit #Reels #fyp""",
        hashtags="#KaijuGirlCaramelise #Anime #Summer2026 #AnimeEdit #Reels",
        notes="Freshly aired ep 5 (Jul 2026, AniList). Anime Corner poll #12 (2.10%). Fresh-season rom-com momentum.",
        category="comedy",
        division=1,
        match_require="kaiju girl|caramelise",
    ),
    "asta_black_divider": Scene(
        slug="asta_black_divider",
        anime="Black Clover",
        search_query="black clover asta black divider vs devil english dub",
        trim_start_s=20,
        duration_s=35,
        text_overlay="ASTA — BLACK DIVIDER",
        caption="""The boy who was born with no magic just became the devil's worst nightmare. Black Divider Asta is unmatched.

This is what never giving up looks like 👇

#BlackClover #Asta #BlackDivider #Anime #Reels #BlackCloverEdit #AnimeEdit #fyp""",
        hashtags="#BlackClover #Asta #BlackDivider #AnimeEdit #Reels",
        notes="Crunchyroll official clip (2.4M views): Asta & Yuno vs the Devil, Ep 119. Black Divider debut.",
        category="power_up",
        division=1,
        url_override="https://www.youtube.com/watch?v=4QsI1SKgkT0",
        match_require="black divider",
    ),
}
