"""Auto-categorize all scenes into types: fight|power_up|reveal|sad|comedy|thriller|meta|misc."""
from __future__ import annotations

import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
POPULAR_PATH = ROOT / "data" / "popular_scenes.json"

POWER_UP_KEYWORDS = [
    "bankai", "gear", "mode", "union", "sage", "kaioken", "ultra_instinct",
    "mastered_ui", "mugetsu", "berserk", "release", "final_atonement",
    "six_paths", "rinnegan", "awakened", "kcm", "harvest_festival",
    "demon_lord", "spirit_bomb", "baryon", "ifrit", "ssj", "ssjg", "ssjb",
    "vegito", "gogeta", "super_saiyan", "full_control", "blackwhip",
    "flow_state", "true_power", "second_release", "curse_mark",
    "nuclear", "rage_power", "limit_break", "transcend", "ascension",
    "sage_mode", "gate_of_death", "8_gates", "night_guy", "kyuubi",
    "god_mod", "union_mode", "valkyrie", "stardress", "dragon_force",
    "godspeed", "released", "transforms", "adult_form", "rage",
    "founding_titan", "hinokami", "hollow_purple", "flying_raijin",
    "rasengan", "chidori", "sharingan", "mangekyo", "rinnegan",
    "susanoo", "haki", "conqueror", "gear_5", "gear_4", "gear_2",
    "hollowfication", "vasto_lorde", "segunda_etapa", "resurreccion",
    "vollstandig", "letzt_stil", "domain_expansion", "simple_domain",
    "hollow_purple", "purple",
]

REVEAL_KEYWORDS = [
    "reveal", "debut", "first_time", "first_appearance", "intro",
    "first_meeting", "first_kill", "first", "mask_break", "true_identity",
    "truth", "secret", "discovery", "unveil", "awakening", "origin",
    "zero_reveal", "tobi_mask", "who_are_you", "entrance",
    "debut_buu", "debut_wano", "first_revival", "first_spell",
    "first_fight", "first_quick", "first_day", "first_creampuff",
    "first_transform", "first_transformation", "first_shokugeki",
    "first_match", "first_100", "first_dmail", "first_ramune",
]

SAD_KEYWORDS = [
    "death", "funeral", "cry", "sacrifice", "goodbye", "farewell",
    "tragedy", "tears", "last_stand", "final_words", "i_want_to_live",
    "nothing_happened", "i_love_you", "depression", "letter",
    "sign_language", "crying", "mourning", "loss", "grief", "regret",
    "atonement", "return_by_death",
]

COMEDY_KEYWORDS = [
    "anya", "kazuma", "megumin", "takemichi", "bondman", "creampuff",
    "explosion", "comedy", "funny", "joke", "dance", "bathroom",
    "soma_bear", "onizuka", "gintoki", "joseph_next_line", "cream_puff",
    "shokugeki", "kaguya", "miyuki", "hori", "miyamura",
]

THRILLER_KEYWORDS = [
    "death_note", "code_geass", "lelouch", "light_yagami", "johan",
    "tenma", "ayanokoji", "manipulation", "master_plan", "mind_game",
    "brainwash", "psycho", "torture", "white_whale", "return_by_death",
    "reinhard", "za_warudo", "kira", "suspense", "death_game",
]

META_KEYWORDS = [
    "meta", "deconstruction", "parody", "satire", "fourth_wall",
    "nichijou", "slice", "gintama", "saiki",
]


# Manual overrides for edge cases keywords can't handle
MANUAL_OVERRIDES = {
    "gintoki_benizakura": "fight",       # Benizakura is a serious battle arc
    "mob_reigen_emotional": "sad",       # Emotional mentor moment
    "naofumi_rage": "power_up",          # Rage/curse series power-up
    "eren_founding_titan": "power_up",   # Founding Titan power
    "gojo_purple": "power_up",           # Hollow Purple technique
    "ichigo_vs_byakuya_bankai": "fight", # Primarily a fight scene
    "gon_adult_form": "power_up",        # Transformation
    "rem_subaru_confession": "sad",      # Emotional confession, not thriller
    "dio_vs_joseph_wine": "comedy",      # JoJo wine trick scene
    "hinata_closing_eyes": "sad",        # Emotional eyes-closing moment
    "dio_vs_jotaro": "fight",            # Primarily a fight
    "dio_za_warudo": "thriller",         # The World reveal is thriller
    "spike_vs_vicious_final": "sad",     # Tragic ending, not just fight
}


def _categorize_slug(slug: str, anime: str, notes: str = "") -> str:
    s = slug.lower()

    if slug in MANUAL_OVERRIDES:
        return MANUAL_OVERRIDES[slug]

    n = (anime + " " + notes).lower()
    all_text = s + " " + n

    # priority: power_up > reveal > thriller > sad > comedy > meta > fight > misc

    if any(kw in s for kw in POWER_UP_KEYWORDS):
        return "power_up"

    if any(kw in s for kw in REVEAL_KEYWORDS):
        return "reveal"

    if any(kw in s for kw in THRILLER_KEYWORDS):
        return "thriller"

    if any(kw in s for kw in SAD_KEYWORDS):
        return "sad"

    if any(kw in s for kw in COMEDY_KEYWORDS):
        return "comedy"

    if any(kw in s for kw in META_KEYWORDS):
        return "meta"

    # vs_ pattern → fight
    if "_vs_" in s or s.startswith("vs_") or " vs " in all_text:
        return "fight"

    return "misc"


def main():
    raw = json.loads(POPULAR_PATH.read_text(encoding="utf-8"))
    for anime, scenes in raw.items():
        for sc in scenes:
            slug = sc.get("slug", "")
            notes = sc.get("notes", "")
            cat = _categorize_slug(slug, anime, notes)
            sc["category"] = cat

    POPULAR_PATH.write_text(
        json.dumps(raw, indent=2, ensure_ascii=False), encoding="utf-8"
    )
    counts: dict[str, int] = {}
    for anime, scenes in raw.items():
        for sc in scenes:
            counts[sc.get("category", "?")] = counts.get(sc.get("category", "?"), 0) + 1

    print("Category distribution:")
    for k, v in sorted(counts.items(), key=lambda x: -x[1]):
        print(f"  {k}: {v}")
    print(f"\nTotal: {sum(counts.values())} scenes across {len(raw)} anime")


if __name__ == "__main__":
    main()
