"""Verify extracted clip accuracy against subtitle timestamps.
Acts as a 'reel inspector' — cross-references clip start/end times
with known subtitle dialogue so you don't publish wrong scenes."""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

# Known subtitle events for episodes 288-290 (from subarchivist data)
# Format: {episode: [(seconds, dialogue), ...]}
SUBTITLE_DB: dict[int, list[tuple[float, str]]] = {
    289: [
        (0, "Wealth, fame, power..."),
        (157, "The world has truly entered a Great Pirate Era!"),
        (169, "I can see the Gates of Justice now"),
        (198, "All right! I'm heading there now!"),
        (206, "Third Gear!"),
        (218, "What?! How come you're small now?!"),
        (227, "All right! My body's back to normal!"),
        (229, "Just wait, Robin! I'll beat the crap out of that pigeon guy!"),
        (240, "...Owl Thrashing!"),
        (245, "Chapapapapa!"),
        (248, "Beans Left!"),
        (258, "What was that?!"),
        (264, "That's right! He's on our side right now!"),
        (267, "I'll do what he told me to."),
        (269, "That's cola! Cola without doubt!"),
        (273, "Thanks!"),
        (275, "Super!"),
        (282, "Chapapa... What's the deal?"),
        (285, "It's not like drinking cola would make a difference."),
        (290, "Guard yourself."),
        (292, "Chapa? What a fool."),
        (294, "Are you gonna give me another pathetic punch?"),
        (298, "Strong... Hammer!"),
        (304, "Agh!"),
        (319, "Whoooa! Amazing!"),
        (320, "Sorry. My punches earlier were indeed pathetic."),
        (377, "Oh, that's right. Franky, I want to tell you something while I can."),
        (405, "What?! Then we can't do anything unless we find that #2 key first?!"),
        (410, "Yeah. That's right."),
        (414, "Well, at least I know what's going on."),
        (422, "Chapa!"),
        (426, "I'm really angry now! Chapapa!"),
        (432, "He sure is tough. He's up now."),
        (440, "Franky..."),
        (446, "...Destroyer Cannon!"),
        (449, "Ow, ow, ow! I don't like this attack because it dislocates my joints!"),
        (453, "What?! You shouldn't do it, then!"),
        (458, "Chapapa! What a moron."),
        (463, "I'm a Six Powers master. Cannonballs would never hit me!"),
        (466, "No matter how much you run around,"),
        (471, "you can't escape from my Franky Destroyer Cannon..."),
        (476, "...because it's got chasing cannonballs!"),
        (478, "Chasing cannonballs?!"),
        (493, "Could it be that the cannonballs sense the enemy and follow them?!"),
        (496, "I've never heard of such technology!"),
        (502, "What the heck is he?"),
        (505, "Huh?"),
        (508, "So it's you who chases the enemy?!"),
        (514, "Chapapa... I'm being fooled! That bastard!"),
        (523, "He disappeared again."),
        (528, "Where are you hiding?!"),
        (532, "It's no use searching for me."),
        (534, "I'm an expert at Shave, one of the Six Powers."),
        (538, "In addition to my lightning speed, I make no noise when moving about, just like owls when they hunt."),
        (546, "I carry out a perfect assassination."),
        (555, "An owl, huh?"),
        (556, "My target won't see me until the very moment he gets killed."),
        (563, "Take this!"),
        (566, "He was hiding here."),
        (569, "Looks like that attack caught you completely off guard, huh?"),
        (575, "I've never experienced such humiliation!"),
        (577, "I'm a CP9 member!"),
        (581, "Shave!"),
        (588, "Iron Ball!"),
        (594, "Ah! Watch out!"),
        (597, "Dammit! We're above the sea!"),
        (605, "Franky!"),
        (612, "This is terrible!"),
        (615, "If he gets swept away... he'll be headed straight to the basin of the waterfall!"),
        (624, "Franky! Hang in there!"),
        (631, "Chapapa! Even if I get thrown into the waterfall, I can use Moon Walk."),
        (639, "What a strong current! I can't keep holding my breath, either!"),
        (664, "Yoyoi! That voice... Don't tell me he broke the fridge door..."),
        (669, "I... I... I... I had a feast!"),
        (682, "He got a little fatter!"),
        (699, "Franky Butterfly!"),
        (723, "Chapapa! I'm not gonna let you do that! Moon Walk!"),
        (735, "Solid Beast!"),
        (741, "Hiyaaa!"),
        (749, "Paper Art! Slime!"),
        (768, "1.0 Cola Cannon! Coup de Boo!"),
        (782, "Did you learn your lesson? It takes more than just strength."),
        (789, "Strong Hammer! Paper Art."),
        (795, "Strong Right!"),
        (813, "Chapa! Let go of me, you bastard!"),
        (839, "Moon Walk with just one leg can't support two people!"),
        (847, "So why don't you bring both of us back to the shore before we fall?"),
        (876, "Chapapa! But I think the fight will end the moment we get there."),
        (912, "Robin! Robin! Can you hear me?! We're gonna rescue you for sure!"),
        (926, "We'll take you back no matter what! Robin!"),
        (944, "Isn't the #2 key here yet?"),
        (949, "Carry me on your back. I'm exhausted."),
        (953, "Tempest Kick."),
        (961, "Finger Pistol!"),
        (964, "You just aimed at me while pretending to attack those two, didn't you?!"),
        (976, "Looks like we can't avoid fighting, huh?"),
        (991, "Wait! I don't object to us fighting, but I won't let you have my prey!"),
        (1001, "Zoro-kun, which do you think is stronger, Mr. Giraffe or Mr. Wolf?"),
        (1012, "Don't you wanna see? I see! So you wanna see their fight, too, huh?!"),
        (1039, "Leave things to me here."),
        (1044, "Zoro-kun used to be a well-known pirate hunter... He says the wolf is stronger after all!"),
        (1074, "Wolves are just sly, that's all. The fact is, they aren't that capable at all."),
        (1078, "You son of a bitch! I can't take it anymore!"),
        (1080, "Do you wanna fight right here right now?"),
        (1086, "Oh, I see! It'd be good for us if we can get them to fight and kill each other."),
        (1092, "Hey! You're just noticing it now?! And don't say it so clearly!"),
        (1100, "Zoro-kun! What do I do with you? You completely ruined my plan!"),
        (1109, "Ah! Here is survival plan #2! Zoro-kun. Please make sure you keep your mouth shut this time."),
        (1119, "I wonder which one is cool, a giraffe or a wolf?!"),
        (1125, "Being strong isn't enough! True strength means one is beautiful and cool!"),
        (1140, "Hmm, I wonder which one. Hmm, he indeed has a point."),
        (1149, "There's nothing to discuss. It's obvious that wolves are stronger and cooler."),
        (1156, "Giraffes are definitely more popular among kids in a zoo than wolves!"),
        (1160, "So giraffes are cooler!"),
        (1162, "As expected, it seems we fight like cats and dogs."),
        (1169, "Now is our chance, Zoro-kun!"),
        (1172, "A trick like that won't last for long."),
        (1177, "We'll play rock-paper-scissors, Sogeking."),
        (1180, "There's a way to get them off of us."),
        (1188, "I'll cut off the hand of the loser."),
        (1194, "Wh-What's with you coming up with such a scary idea with a serious look?!"),
        (1200, "So the one who got the handcuffs off will hurry to Chopper with the cut-off hand."),
        (1209, "We're not stuffed animals! Don't be ridiculous!"),
        (1216, "I've got another idea."),
        (1238, "Snap!"),
        (1242, "Listen, Sogeking. Don't lose your posture. You are a sword!"),
        (1250, "Someone get me a lawyer! I'll sue you for sure!"),
    ],
    290: [
        (0, "Wealth, fame, power..."),
        (163, "Now, what're you gonna do?"),  # 02:43
        (181, "Super Cartwheel, Iron Ball!"),  # 03:01
        (277, "I had a feast!"),  # 04:55
        (320, "...the sword's name is Sogeking?"),  # (title card sync)
        (446, "I've never seen anyone with so little self-discipline."),  # 07:37
        (458, "You don't need to be concerned."),  # 07:44-08:08
        (501, "Life Return!"),  # 08:21
        (508, "Wh-What the heck?!"),  # 08:28
        (510, "Digest!"),  # 08:30
        (513, "Absorb!"),  # 08:33
        (514, "Now, I'm back to normal!"),  # 08:34
        (521, "What did you just do? Do it again."),  # 08:41
        (530, "Life Return!"),  # 08:50 (2nd time)
        (533, "Digest!"),  # 08:53
        (535, "Absorb!"),  # 08:55
        (538, "Amazing! One more time!"),  # 08:58
        (541, "Life Return!"),  # 09:01 (3rd time)
        (546, "Digest!"),  # 09:06
        (548, "Absorb!"),  # 09:08
        (553, "You're amazing! How does that work?!"),  # 09:13
        (562, "A thousand years at sea..."),  # 09:22
        (578, "Essentially, if you extend your consciousness everywhere,"),  # 09:38
        (600, "Life Return! Hair Bind!"),  # 10:31
    ],
}


def verify_clip(
    episode: int,
    start_sec: float,
    duration: float,
    expected_scene_desc: str,
) -> dict[str, Any]:
    """Check what subtitle events fall within the clip window."""
    end_sec = start_sec + duration
    subs = SUBTITLE_DB.get(episode, [])

    inside = []
    before = []
    after = []

    for ts, text in subs:
        if start_sec <= ts <= end_sec:
            inside.append((ts, text))
        elif ts < start_sec:
            before.append((ts, text))
        else:
            after.append((ts, text))

    # What we captured vs what we intended
    captured_keywords = " ".join(t.lower() for _, t in inside)
    expected_keywords = expected_scene_desc.lower()

    # Match score: what fraction of expected keywords appear in captured text
    import re
    def _words(s):
        return set(re.sub(r'[^\w\s]', ' ', s.lower()).split())
    expected_words = _words(expected_scene_desc)
    captured_words = _words(captured_keywords)
    if expected_words:
        overlap = expected_words & captured_words
        match_pct = len(overlap) / len(expected_words) * 100
    else:
        match_pct = 0

    # Generate report
    report = {
        "episode": episode,
        "clip_window": f"{_fmt(start_sec)}-{_fmt(end_sec)} ({duration}s)",
        "expected_scene": expected_scene_desc,
        "match_score": round(match_pct, 1),
        "captured_dialogue": [(f"{_fmt(ts)}", text[:80]) for ts, text in inside],
        "missed_before": [(f"{_fmt(ts)}", text[:80]) for ts, text in before[-3:]] if before else [],
        "missed_after": [(f"{_fmt(ts)}", text[:80]) for ts, text in after[:3]] if after else [],
        "verdict": "PASS" if match_pct >= 25 else "FAIL",
    }
    return report


def _fmt(seconds: float) -> str:
    m, s = divmod(int(seconds), 60)
    return f"{m:02d}:{s:02d}"


def print_report(r: dict[str, Any]) -> None:
    print(f"\n{'='*60}")
    print(f"REEL INSPECTOR — Episode {r['episode']}")
    print(f"{'='*60}")
    print(f"  Clip:       {r['clip_window']}")
    print(f"  Expected:   {r['expected_scene']}")
    print(f"  Match:      {r['match_score']}%")
    print(f"  Verdict:    {'✅ PASS' if r['match_score'] >= 25 else '❌ FAIL'}")
    if r["missed_before"]:
        print(f"\n  ⚠️  Just before clip starts:")
        for ts, t in r["missed_before"]:
            print(f"      {ts}  {t}")
    if r["captured_dialogue"]:
        print(f"\n  ✅ Captured in clip:")
        for ts, t in r["captured_dialogue"]:
            print(f"      {ts}  {t}")
    if r["missed_after"]:
        print(f"\n  ⏩ Just after clip ends:")
        for ts, t in r["missed_after"]:
            print(f"      {ts}  {t}")
    print()


if __name__ == "__main__":
    if len(sys.argv) < 4:
        print("Usage: python verify_clip.py <episode> <start_sec> <duration> <expected_scene>")
        print("Example: python verify_clip.py 290 521 30 'Life Return digest absorb chopper amazed'")
        sys.exit(1)

    ep = int(sys.argv[1])
    start = float(sys.argv[2])
    dur = float(sys.argv[3])
    desc = " ".join(sys.argv[4:])
    report = verify_clip(ep, start, dur, desc)
    print_report(report)
