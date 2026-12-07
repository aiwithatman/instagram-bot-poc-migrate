import json

import requests

import config


def _gemini_json(prompt):
    if not config.GEMINI_API_KEY:
        return None
    try:
        import models
        data = models.text_json(
            prompt,
            system=("You are a YouTube SEO strategist. You always reply with valid "
                    "JSON only, no prose, no markdown fences."),
            temperature=0.9,
            max_tokens=2500,
        )
        if isinstance(data, dict):
            return data
        print("  [seo] free providers returned non-JSON")
    except Exception as e:
        print(f"  [seo] free providers failed ({type(e).__name__}: {e})")
    body = {
        "contents": [{"parts": [{"text": prompt}]}],
        "generationConfig": {
            "temperature": 0.9,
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
            return json.loads(r.json()["candidates"][0]["content"]["parts"][0]["text"])
        except Exception as e:
            print(f"  [seo] {model} failed ({e})")
    print("  [seo] using fallback metadata")
    return None


NICHE_SEO = {
    "history": {
        "tags": [
            "history", "historical mysteries", "ancient history", "documentary",
            "lost civilizations", "unsolved mysteries", "forgotten history",
            "archaeology", "history explained", "ancient civilizations",
            "mystery", "history documentary", "vanished history", "ancient secrets",
            "explained", "education", "world history", "dark history",
            "untold history", "history facts", "archaeological discoveries",
            "lost history", "historical documentary", "true history",
        ],
        "hashtags": "#ancienthistory #historydocumentary #mystery #historyfacts",
    },
    "animal": {
        "tags": [
            "animals", "animal facts", "wildlife", "nature", "wild animals",
            "animal documentary", "deep sea creatures", "ocean animals",
            "strange animals", "weird animals", "biology", "marine life",
            "animal kingdom", "nature documentary", "sea creatures",
            "rare animals", "animal science", "evolution", "wildlife documentary",
            "funny facts", "did you know", "animals facts", "nature facts",
            "science", "biology explained", "ocean life",
        ],
        "hashtags": "#animalfacts #wildlife #deepseacreatures #naturedocumentary",
    },
}


SHORTS_SEO = {
    "history": {
        "tags": ["history", "history facts", "historical mysteries", "shorts",
                 "history documentary", "ancient history", "mystery", "facts",
                 "did you know", "history explained"],
        "hashtags": "#shorts #history #historyfacts #mystery",
    },
    "animal": {
        "tags": ["animals", "animal facts", "wildlife", "shorts", "nature",
                 "deep sea creatures", "strange animals", "facts", "did you know",
                 "wildlife documentary"],
        "hashtags": "#shorts #animalfacts #wildlife #nature",
    },
}


def write_metadata(script, topic, out_path, niche="history", shorts=False):
    if out_path.exists() and not config.FRESH:
        try:
            existing = json.loads(out_path.read_text(encoding="utf-8"))
            if existing.get("video_title"):
                print("  [seo] reusing existing metadata.json")
                return existing
        except Exception:
            pass
    seo = (SHORTS_SEO if shorts else NICHE_SEO).get(niche)
    if shorts:
        prompt = f"""You are a YouTube Shorts strategist for a faceless
documentary channel (niche: {niche}).

Topic: {script.get('title', topic)}
Hook: {script['hook']}

This is a VERTICAL SHORT under 60 seconds. Optimize for browse/feed CTR.
- Titles under 60 characters. Start with the shocking fact or a question.
- The FIRST LINE of the description IS the hook shown on the Short - make it
  irresistible on its own.
- Use at most 3 hashtags, including #shorts.
- Facts must be TRUE. Never mention the channel name.

Return JSON exactly like:
{{
  "titles": ["5 short punchy titles under 60 chars"],
  "description": "one irresistible hook line, then 1-2 short sentences, ending with 'Subscribe for more facts.', then hashtags like {seo['hashtags']}",
  "tags": ["8-12 tags, no channel names"],
  "thumbnail_text": "2-3 punchy words",
  "accent_word": "one word from thumbnail_text"
}}"""
    else:
        prompt = f"""You are a YouTube SEO strategist for a faceless
documentary channel (niche: {niche}).

Video title/topic: {script.get('title', topic)}
Hook: {script['hook']}

Optimize for CTR and search impressions (US/UK audience).
- Every tag must be a real search term people actually type. NO channel names.
- NEVER mention the channel name in the description or tags. End the description
  with: "Subscribe for more facts."
- Facts in the description must be TRUE and match the hook.

Return JSON exactly like:
{{
  "titles": ["5 clickable titles under 60 chars, curiosity-gap style"],
  "description": "3-4 sentence description with keywords, ending with 'Subscribe for more facts.', then a line of hashtags like {seo['hashtags']}",
  "tags": ["20-25 tags, mix of broad and long-tail searches, no channel names"],
  "thumbnail_text": "2-4 punchy words for the thumbnail",
  "accent_word": "one word from thumbnail_text to highlight"
}}"""
    data = _gemini_json(prompt) or {}

    title = script.get("title", topic)
    short_title = title.split(":")[0][:60]
    fallback = {
        "titles": (
            [f"{short_title}?", f"{short_title} Explained", f"The Truth About {short_title}",
             f"{short_title} - Shorts", f"Why {short_title} Is Stranger Than You Think"]
            if shorts else
            [f"{title} | The Untold Truth",
             f"What Really Happened to {title}?",
             f"{title}: History's Strangest Mystery",
             f"The Lost Secret of {title}",
             f"{title} - Explained"]
        ),
        "description": (
            f"{script['hook']}\n\nSubscribe for more facts.\n\n{seo['hashtags']}"
            if shorts else
            f"{script['hook']}\n\n"
            f"Subscribe for more facts.\n\n"
            f"{seo['hashtags']}"
        ),
        "tags": list(seo["tags"]),
        "thumbnail_text": ("LOST FOREVER?" if niche == "history" else "NO WAY?"),
        "accent_word": None,
    }
    for k, v in fallback.items():
        data.setdefault(k, v)

    payload = {
        "channel": config.CHANNEL_NAME,
        "video_title": data["titles"][0],
        "title_options": data["titles"],
        "description": data["description"],
        "tags": data["tags"],
        "thumbnail_text": data["thumbnail_text"],
        "accent_word": data.get("accent_word"),
        "category": "Education",
        "made_for_kids": False,
        "privacy": "public",
        "is_short": bool(shorts),
    }
    out_path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
    return payload
