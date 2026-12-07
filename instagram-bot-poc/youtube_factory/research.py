import json
import re

import requests

import config
import models


def _gemini_only(prompt):
    """Gemini only (best script quality). Returns None if quota-blocked."""
    if not config.GEMINI_API_KEY:
        return None
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.85,
            "responseMimeType": "application/json",
        },
    }
    for model in (config.GEMINI_MODEL, config.GEMINI_FALLBACK_MODEL):
        url = (
            "https://generativelanguage.googleapis.com/v1beta/models/"
            f"{model}:generateContent?key={config.GEMINI_API_KEY}"
        )
        try:
            r = requests.post(url, json=body, timeout=90)
            r.raise_for_status()
            text = r.json()["candidates"][0]["content"]["parts"][0]["text"]
            return json.loads(text)
        except Exception as e:
            print(f"  [research] {model} failed ({type(e).__name__})")
    return None


STOP_WORDS = {
    "cinematic", "film", "still", "epic", "history", "documentary", "scene",
    "shot", "wide", "close", "up", "low", "angle", "high", "light", "golden",
    "warm", "dark", "dramatic", "volumetric", "photorealistic", "hyper",
    "detailed", "atmospheric", "haze", "moody", "shadow", "sunlight", "dawn",
    "dusk", "night", "view", "background", "extreme", "drone", "eye", "level",
    "overlooking", "engulfing", "stretching", "silhouette", "tiny", "ancient",
    "the", "a", "an", "of", "in", "on", "with", "and", "then", "over", "under",
}


def derive_stock(text):
    words = re.findall(r"[A-Za-z][A-Za-z'\-]+", str(text).lower())
    keep = [w for w in words if w not in STOP_WORDS]
    return " ".join(dict.fromkeys(keep))[:90]


def _normalize(data, n):
    if not isinstance(data, dict):
        return None
    scenes = data.get("scenes")
    if not isinstance(scenes, list) or not scenes:
        return None
    out_scenes = []
    for sc in scenes[:n]:
        if not isinstance(sc, dict):
            continue
        narration = next(
            (sc[k] for k in ("narration", "text", "voiceover", "script", "vo") if sc.get(k)),
            None,
        )
        visual = next(
            (sc[k] for k in ("visual", "image_prompt", "visual_prompt", "image") if sc.get(k)),
            None,
        )
        if not narration:
            continue
        out_scenes.append({
            "narration": str(narration),
            "visual": str(visual or narration),
            "stock": str(sc.get("stock") or derive_stock(str(visual or narration))),
        })
    if len(out_scenes) < max(n // 2, 3):
        return None
    return {
        "title": str(data.get("title") or data.get("topic") or "Untitled"),
        "hook": str(data.get("hook") or data.get("intro") or ""),
        "scenes": out_scenes,
        "outro": str(data.get("outro") or data.get("cta") or ""),
    }


NICHE_BRIEF = {
    "history": (
        "a viral faceless YouTube channel telling cinematic documentary stories about "
        "lost civilizations, vanished people, unsolved historical mysteries and "
        "forgotten events."
    ),
    "animal": (
        "a viral faceless YouTube channel telling cinematic documentary stories about "
        "the strangest real animals on Earth - deep sea creatures, extreme survival "
        "adaptations, animal legends and biology that sounds impossible."
    ),
}

ACCURACY_RULES = """ACCURACY (critical - the channel must stay factually correct):
- Every claim must be TRUE and verifiable. Use well-documented, established facts only.
- Prefer concrete, specific, checkable details (exact years, measurements, species
  names, expedition names) over vague or invented-sounding claims.
- NEVER invent statistics, quotes, dates or scientific studies.
- If a popular belief is a MYTH (e.g. a movie, a legend, a hoax), make that crystal
  clear in the narration instead of stating it as fact.
- Do not repeat urban legends or internet rumors as truth."""


MIN_SCENE_WORDS = 30
MIN_HOOK_WORDS = 22
MIN_OUTRO_WORDS = 12
SHORT_MIN_SCENE_WORDS = 18
SHORT_MIN_HOOK_WORDS = 14
MAX_SHORT_WORDS = 140  # ~2.5 words/sec measured + pads -> ~58s worst case


def _script_problems(data, n, shorts=False):
    """Free models often compress scenes. Detect it so we can retry."""
    if not isinstance(data, dict):
        return ["not a dict"]
    min_scene = SHORT_MIN_SCENE_WORDS if shorts else MIN_SCENE_WORDS
    min_hook = SHORT_MIN_HOOK_WORDS if shorts else MIN_HOOK_WORDS
    problems = []
    if len(data.get("hook", "").split()) < min_hook:
        problems.append(f"hook too short (<{min_hook} words)")
    if len(data.get("outro", "").split()) < MIN_OUTRO_WORDS - 4:
        problems.append("outro too short")
    scenes = data.get("scenes") or []
    if len(scenes) < max(n - 1, 3):
        problems.append(f"only {len(scenes)} scenes, need ~{n}")
    short = [i for i, sc in enumerate(scenes)
             if len(sc.get("narration", "").split()) < min_scene]
    if short:
        problems.append(f"scenes {short} under {min_scene} words")
    nostock = [i for i, sc in enumerate(scenes) if len(sc.get("stock", "")) < 4]
    if nostock:
        problems.append(f"scenes {nostock} missing stock keywords")
    if shorts:
        total = (len(data.get("hook", "").split())
                 + sum(len(sc.get("narration", "").split()) for sc in scenes)
                 + len(data.get("outro", "").split()))
        if total > MAX_SHORT_WORDS:
            problems.append(f"total {total} words exceeds {MAX_SHORT_WORDS} (would run over 60s)")
    return problems


SCENE_SYS = (
    "You are a documentary narrator. You reply with valid JSON only. "
    "No prose, no markdown fences. End scenes with a strong final beat and include a natural CTA."
)


def _free_text(prompt, system=None, max_tokens=1000, temperature=0.85):
    return models.text(prompt, system=system, max_tokens=max_tokens,
                       temperature=temperature, allow_gemini=False)


def _scene_beats(topic, niche, n):
    """Ask for the scene PLAN only (small, reliable response)."""
    ask = (
        f"List exactly {n} distinct scene topics for a documentary about: {topic}\n"
        "Reply ONLY with JSON: {\"scenes\": [{\"beat\": \"...\", \"stock\": \"keywords\", "
        "\"visual\": \"one cinematic shot\"}, ...]}\n"
        "Each beat is ONE SHORT PHRASE (max 8 words). Keep the whole answer under 150 words."
    )
    data = models.text_json(ask, system=SCENE_SYS, temperature=0.8, max_tokens=700)
    beats = (data or {}).get("scenes")
    if not isinstance(beats, list) or not beats:
        raise RuntimeError("no scene plan returned")
    out = []
    for b in beats[:n]:
        if not isinstance(b, dict):
            continue
        if not str(b.get("beat") or "").strip():
            continue
        out.append({
            "beat": str(b.get("beat") or "").strip(),
            "stock": str(b.get("stock") or "").strip().lower(),
            "visual": str(b.get("visual") or "").strip(),
        })
    if len(out) < max(n - 2, 3):
        raise RuntimeError(f"only {len(out)} scene beats")
    return out


def _expand(topic, beat, stock, visual, kind="scene", shorts=False):
    """Expand one beat into full narration (small, reliable call)."""
    if kind == "hook":
        if shorts:
            ask = (f"Write an 18-25 word hook for a YouTube Short about {topic}. The very "
                   "first sentence must be the most shocking true fact. No buildup, no "
                   "greeting.\nReply ONLY with JSON: {\"narration\": \"...\"}")
        else:
            ask = (f"Write a 30-40 word hook for a documentary about {topic}. It must open with "
                   "a shocking true fact or question that makes people curious. No greetings. "
                   'Reply ONLY with JSON: {"narration": "..."}')
    elif shorts:
        ask = (f"Write 22-32 words of punchy narration for a YouTube Short scene about "
               f"{topic}.\nThis scene covers: {beat}\n"
               "Simple powerful English, present tense, factually accurate, one idea only, "
               "no channel name.\nReply ONLY with JSON: {\"narration\": \"...\"}")
    else:
        ask = (f"Write 40-55 words of documentary narration for a scene about {topic}.\n"
               f"This scene covers: {beat}\n"
               "Simple powerful English, short sentences, present tense, factually accurate, "
               "no channel name, no 'welcome'. Make it vivid and specific.\n"
               'Reply ONLY with JSON: {"narration": "..."}')
    data = models.text_json(ask, system=SCENE_SYS, temperature=0.85, max_tokens=700)
    narr = (data or {}).get("narration", "").strip()
    floor = 18 if shorts else 12  # must match SHORT_MIN_SCENE_WORDS or we reject forever
    if len(narr.split()) < floor:
        raise RuntimeError("narration too short")
    return narr


def _script_chunked(topic, n, niche, stock_hint, shorts=False):
    """Build a full script from many SMALL reliable calls instead of one huge one."""
    beats = _scene_beats(topic, niche, n)
    while len(beats) < n:
        beats.append(dict(beats[-1]))
    scenes = []
    for i, b in enumerate(beats[:n]):
        try:
            narr = _expand(topic, b["beat"], b["stock"], b["visual"], shorts=shorts)
        except Exception as e:
            print(f"  [research] scene {i} narration failed ({type(e).__name__}), retrying")
            narr = _expand(topic, b["beat"], b["stock"], b["visual"], shorts=shorts)
        stock_kw = b["stock"] or derive_stock(b["visual"] or b["beat"])
        scenes.append({
            "narration": narr,
            "visual": b["visual"] or narr,
            "stock": stock_kw,
        })
    hook = _expand(topic, beats[0]["beat"], "", "", kind="hook", shorts=shorts)
    title = _free_text(
        f"Give ONE punchy YouTube title under 60 characters for a documentary about "
        f"{topic}. Reply with ONLY the title text.",
        system="You reply with the title text only.", max_tokens=120, temperature=0.7,
    ).strip().strip('"').split("\n")[0][:70]
    return {
        "title": title or topic,
        "hook": hook,
        "scenes": scenes,
        "outro": ("Subscribe for more facts."),
    }


SHORT_RULES = """- This is a YouTube SHORT (vertical, under 60 seconds). Total narration
  across hook + all scenes + outro must stay under 140 words.
- Hook narration: 18-25 words. It must state the most shocking fact in the FIRST
  sentence, with no buildup.
- Each scene narration: 22-32 words ONLY. One idea per scene, no padding.
- Outro narration: 8-12 words, ending with "Subscribe for more facts."
- Every sentence must be worth reading on a phone with sound on."""


def generate_script(topic, scene_count=None, niche="history", shorts=False):
    n = scene_count or (config.SHORT_SCENE_COUNT if shorts else config.SCENE_COUNT)
    brief = NICHE_BRIEF.get(niche, NICHE_BRIEF["history"])
    stock_hint = (
        'e.g. "egyptian temple ruins", "persian relief carving", "sahara desert dunes"'
        if niche == "history"
        else 'e.g. "oarfish underwater", "jellyfish deep sea", "octopus reef", '
             '"arctic landscape", "whale underwater"'
    )
    length_rules = SHORT_RULES if shorts else (
        "- Each scene narration: 40-55 words. IMPORTANT: write FULL paragraphs, never one-line\n"
        "  summaries. Every scene must be substantial enough to read aloud for ~20 seconds.\n"
        "- Hook narration: 30-40 words. Outro narration: 20-30 words, ending with\n"
        '  "Subscribe for more facts." Never mention the channel name in narration.'
    )
    prompt = f"""You are the head writer of "{config.CHANNEL_NAME}", {brief}

Write a mini-documentary script about: {topic}

Rules:
- HOOK: create massive curiosity (a shocking TRUE fact, a question, a "what if").
  No greetings, no "welcome to the channel".
- Narration in simple, powerful English. Short sentences. Present tense where possible.
{length_rules}
- Never mention the channel name in narration.
- Visual prompts: describe ONE cinematic shot each, camera angle + lighting + subject.
  Never name modern things. Style suffix is added automatically; do not include
  "cinematic" or "8k" yourself.
- stock: 2-5 lowercase search keywords a stock-photo site would return REAL photos
  for (the actual subject, real places, real animals, e.g. {stock_hint}).
  No style words. This is the top priority.

{ACCURACY_RULES}

Return JSON exactly like:
{{
  "title": "...",
  "hook": "...",
  "scenes": [
    {{"narration": "...", "visual": "...", "stock": "..."}}
  ],
  "outro": "..."
}}
The scenes array must contain exactly {n} items."""

    # 1) Gemini first: best quality, 20/day is plenty for 2 videos.
    data = _normalize(_gemini_only(prompt), n)
    if data and not _script_problems(data, n, shorts):
        return _anchor_subject(data, topic, niche)
    if data:
        problems = _script_problems(data, n, shorts)
        print(f"  [research] gemini script rejected: {'; '.join(problems)}")
        # One corrective retry: usually the model just needs to hear the exact
        # check it failed (word count is the common one for Shorts).
        retry = _normalize(_gemini_only(
            f"{prompt}\n\nIMPORTANT: Your previous attempt failed these exact "
            f"checks: {'; '.join(problems)}. Fix precisely those and nothing else."), n)
        if retry and not _script_problems(retry, n, shorts):
            print("  [research] gemini corrective retry accepted")
            return _anchor_subject(retry, topic, niche)
        if retry:
            print("  [research] gemini retry rejected: "
                  + "; ".join(_script_problems(retry, n, shorts)))

    # 2) Free unlimited providers, built from small reliable chunks.
    for attempt in range(1, 3):
        try:
            script = _script_chunked(topic, n, niche, stock_hint, shorts=shorts)
        except Exception as e:
            print(f"  [research] chunked attempt {attempt} failed ({type(e).__name__}: {e})")
            continue
        problems = _script_problems(script, n, shorts)
        if not problems:
            print(f"  [research] script built via chunked free provider (attempt {attempt})")
            return _anchor_subject(script, topic, niche)
        print(f"  [research] chunked attempt {attempt} rejected: {'; '.join(problems)}")

    log_fallback(niche, topic)
    return _anchor_subject(_fallback_script(topic, n, niche, shorts), topic, niche)


def log_fallback(niche, topic):
    print(f"  [research] !! GEMINI UNAVAILABLE - using generic {niche} fallback for {topic!r}")
    print("  [research] !! This video should NOT be uploaded as-is (low quality script)")


STOP_HEAD = {"the", "a", "an", "how", "why", "what", "when", "where", "who",
              "that", "this", "of", "and"}
# verbs / descriptive tails - the real subject ends before these
STOP_TAIL = {
    # linking verbs: subject ends here ("The Platypus Is a Mammal" -> "platypus")
    "is", "are", "was", "were", "be", "been", "being", "seem", "seems",
    "punches", "has", "have", "had", "lives", "live", "survives", "survive",
    "wears", "wear", "builds", "build", "shoots", "shoot", "holds", "hold",
    "remembers", "remember", "looks", "look", "refuses", "refuse", "changes",
    "change", "reverses", "rebuilds", "rebuild", "returned", "returns",
    "sank", "sinks", "vanished", "vanish", "disappeared", "disappear",
    "outlived", "outlive", "circles", "killed", "kills", "made", "makes",
    "bites", "bite", "swims", "swim", "hunts", "hunt", "hides", "hide",
    "speaks", "speak", "walks", "walk", "sees", "see", "grew", "grow",
    "fights", "fight", "eats", "eat", "spins", "spin", "plays", "play",
    "died", "dies", "fought", "defeated", "built", "went", "made", "took",
    "became", "never", "always", "every", "most", "more", "than", "with",
    "literally", "committed", "blockaded", "sank", "died", "lost", "spend",
    "wasted", "took", "made", "gets", "get", "goes", "go", "came", "come",
    "survived", "rescued", "found", "refuses", "bites", "calls", "screams",
}


def subject_phrase(topic, max_words=3):
    """'The Mantis Shrimp Punches So Fast It Boils Water' -> 'mantis shrimp'."""
    text = re.split(r"[:;,]", topic)[0].lower()
    words = re.findall(r"[a-z]+", text)
    keep = []
    for w in words:
        if w in STOP_HEAD:
            continue
        if w in STOP_TAIL and keep:
            break
        keep.append(w)
        if len(keep) >= max_words:
            break
    return " ".join(keep) or topic.lower()


def _anchor_subject(script, topic, niche):
    """Force the SUBJECT into every scene's stock keywords.

    Without this, a scene about 'cavitation bubbles' searches for bubbles and the
    viewer never sees the animal they are watching a video about.
    """
    subj = subject_phrase(topic)
    head = " ".join(subj.split()[:2])
    for sc in script.get("scenes", []):
        st = (sc.get("stock") or "").strip().lower()
        if subj[:12] in st or head in st:
            continue
        sc["stock"] = f"{subj} {st}".strip()[:90]
    return script


def _fallback_short_subject(topic):
    return topic


SHORT_STOCK = {
    # generic photography terms only - never name a different animal/place
    "animal": ["wildlife close up", "animal in natural habitat", "macro wildlife shot"],
    "history": ["ancient stone texture", "aged historical site", "old artifact close up"],
}


def _short_stock(niche, i):
    pool = SHORT_STOCK.get(niche, SHORT_STOCK["history"])
    return pool[i % len(pool)]


def _fallback_script(topic, n, niche="history", shorts=False):
    if shorts:
        beats = [
            (f"{topic}. This is documented, photographed and proven.",
             "the animal in its natural habitat", _short_stock(niche, 0)),
            ("Scientists measured it, and the numbers do not make sense.",
             "close up of the animal's body", _short_stock(niche, 1)),
            ("That is why the stories about it never died out.",
             "the animal moving in its habitat", _short_stock(niche, 2)),
        ]
    elif niche == "animal":
        beats = [
            ("What looks impossible in the deep ocean often turns out to be real.",
             "dark deep ocean water with faint blue light from above", "deep ocean underwater"),
            (f"{topic} is one of the strangest animals on record, and it is real.",
             "unusual wild animal close up in its natural habitat", "wild animal close up"),
            ("Scientists documented it in detail, and the evidence is hard to argue with.",
             "wildlife biologist examining an animal in the field", "wildlife research field"),
            ("Its survival tricks are the reason stories about it never died out.",
             "animal hiding among rocks in its natural environment", "animal in nature"),
            ("Even today, seeing one alive is rare for most people on Earth.",
             "vast natural habitat landscape seen from above", "wild landscape nature"),
            ("And the next one you meet may be the last one ever filmed.",
             "sunset over a remote coastline with open sea", "coastline sunset sea"),
        ]
    else:
        beats = [
            ("For centuries, scholars believed this was only a legend. The evidence "
             "says otherwise.", "ancient ruins half buried in desert sand at dusk",
             "desert ruins"),
            (f"The story of {topic} begins in a world radically different from ours.",
             "vast ancient city skyline with stone temples under storm clouds",
             "ancient city ruins"),
            ("What the records describe should not have been possible.",
             "close up of ancient carved stone tablets with mysterious symbols",
             "ancient carvings tablets"),
            ("Then, in the evidence, a pattern emerged that changed everything.",
             "archaeologists brushing dust off a monumental discovery by torchlight",
             "archaeology excavation dig"),
            ("Every answer revealed a deeper question no one was prepared for.",
             "dark underground chamber illuminated by a single shaft of light",
             "ancient underground chamber"),
            ("And what was found at the end still divides experts to this day.",
             "sunrise over a forgotten monument reclaimed by the desert",
             "ancient monument desert"),
        ]
    scenes = []
    for i in range(n):
        narration, visual, stock = beats[i % len(beats)]
        scenes.append({"narration": narration, "visual": visual, "stock": stock})
    if niche == "animal":
        hook = (
            f"{topic}. It sounds impossible, but scientists have documented it in "
            "the wild. What you are about to see is not fiction."
        )
    else:
        hook = (
            f"{topic}. What really happened has been debated for thousands of years. "
            "The truth is stranger than anything you were taught."
        )
    if shorts:
        hook = f"{topic}. It is documented, proven, and almost nobody knows about it."
    outro = "Subscribe for more facts."
    return {
        "title": topic,
        "fallback": True,
        "hook": hook,
        "scenes": scenes[:n],
        "outro": outro,
    }


if __name__ == "__main__":
    s = generate_script("The Lost Army of Cambyses")
    print(json.dumps(s, indent=2)[:1200])
