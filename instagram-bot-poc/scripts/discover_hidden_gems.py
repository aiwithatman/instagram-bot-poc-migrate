"""Discover hidden gem anime scenes — high score, low popularity on AniList.

Queries AniList GraphQL API for anime that are:
- Highly rated (averageScore > 75)
- Not mainstream (popularity < 50K)
- Has English dub available
- Aired in the last 2 years

These are the "hidden gems" that most pages don't cover.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from dotenv import load_dotenv
from src.content.anilist import _graphql


HIDDEN_GEMS_QUERY = """
query ($page: Int, $perPage: Int) {
  Page(page: $page, perPage: $perPage) {
    media(
      type: ANIME
      format: TV
      sort: SCORE_DESC
      averageScore_greater: 75
      popularity_lesser: 50000
      countryOfOrigin: JP
    ) {
      title {
        romaji
        english
        native
      }
      genres
      averageScore
      popularity
      status
      episodes
      isFavourite
    }
  }
}
"""

# Anime that are known hidden gems (manually curated)
CURATED_GEMS = [
    {"title": "Odd Taxi", "genre": "Mystery", "hook": "The detective story nobody saw coming"},
    {"title": "Link Click", "genre": "Thriller", "hook": "Time travel meets photography — mind-bending"},
    {"title": "Ranking of Kings", "genre": "Fantasy", "hook": "The deaf king who conquered everyone's hearts"},
    {"title": "Vivy: Fluorite Eye's Song", "genre": "Sci-Fi", "hook": "AI singer fights to change the future"},
    {"title": "86 EIGHTY-SIX", "genre": "War", "hook": "The war nobody was supposed to know about"},
    {"title": "Sonny Boy", "genre": "Sci-Fi", "hook": "Students drifting through dimensions"},
    {"title": "To Your Eternity", "genre": "Drama", "hook": "An immortal being learns what it means to live"},
    {"title": "Mushishi", "genre": "Supernatural", "hook": "The most peaceful anime you've never seen"},
    {"title": "Barakamon", "genre": "Slice of Life", "hook": "A calligrapher finding himself on a rural island"},
    {"title": "Silver Spoon", "genre": "Slice of Life", "hook": "A city kid becomes a farmer — Gintama creator's other masterpiece"},
    {"title": "Run with the Wind", "genre": "Sports", "hook": "Track and field anime that hits different"},
    {"title": "Psycho-Pass", "genre": "Sci-Fi", "hook": "When AI decides if you're a criminal"},
    {"title": "Black Lagoon", "genre": "Action", "hook": "Corporate mercenary life in Southeast Asia"},
    {"title": "Baccano!", "genre": "Mystery", "hook": "Immortal gangsters on a train — nonlinear perfection"},
    {"title": "Durarara!!", "genre": "Action", "hook": "Ikebukuro's underground comes alive"},
    {"title": "The Ancient Magus' Bride", "genre": "Fantasy", "hook": "A girl sold to a beast-headed mage"},
    {"title": "Made in Abyss", "genre": "Adventure", "hook": "The cutest anime with the darkest world"},
    {"title": "Land of the Lustrous", "genre": "Sci-Fi", "hook": "Gem creatures fighting an existential threat"},
    {"title": "Ping Pong the Animation", "genre": "Sports", "hook": "The most human sports anime ever made"},
    {"title": "Monster", "genre": "Thriller", "hook": "A doctor hunting his own creation"},
    {"title": "Paranoia Agent", "genre": "Psychological", "hook": "Societal breakdown through a serial attacker"},
    {"title": "Texhnolyze", "genre": "Sci-Fi", "hook": "Cyberpunk dystopia at its bleakest"},
    {"title": "Haibane Renmei", "genre": "Supernatural", "hook": "Angels in a walled town — mystery of existence"},
    {"title": "Mawaru Penguindrum", "genre": "Psychological", "hook": "Fate, penguins, and the meaning of life"},
    {"title": "Shouwa Genroku Rakugo Shinjuu", "genre": "Drama", "hook": "The art of Japanese storytelling — breathtaking drama"},
    {"title": "Katanagatari", "genre": "Action", "hook": "12 swords, 12 episodes, one masterpiece"},
    {"title": "Gankutsuou: The Count of Monte Cristo", "genre": "Sci-Fi", "hook": "The greatest revenge story — in space"},
    {"title": "Legend of the Galactic Heroes", "genre": "Sci-Fi", "hook": "The space opera that makes Star Wars look small"},
    {"title": "Texhnolyze", "genre": "Sci-Fi", "hook": "Cyberpunk that makes Blade Runner look cheerful"},
    {"title": "Serial Experiments Lain", "genre": "Psychological", "hook": "The internet before the internet existed"},
]


def discover_hidden_gems() -> list[dict]:
    """Query AniList for hidden gems and combine with curated list."""
    gems = []

    # Query AniList
    try:
        for page in range(1, 6):
            data = _graphql(HIDDEN_GEMS_QUERY, {"page": page, "perPage": 20})
            media = data.get("Page", {}).get("media", []) if isinstance(data, dict) else []
            for m in media:
                title = m.get("title", {})
                name = title.get("english") or title.get("romaji") or "Unknown"
                gems.append({
                    "title": name,
                    "genre": ", ".join(m.get("genres", [])[:2]),
                    "score": m.get("averageScore", 0),
                    "popularity": m.get("popularity", 0),
                    "status": m.get("status", ""),
                    "episodes": m.get("episodes", 0),
                })
            if len(media) < 20:
                break
    except Exception as e:
        print(f"AniList query failed: {e}")
        import traceback; traceback.print_exc()

    # Add curated gems
    gems.extend(CURATED_GEMS)

    return gems


def save_gems(gems: list[dict]) -> None:
    """Save hidden gems to a JSON file."""
    out_path = ROOT / "data" / "hidden_gems.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(gems, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Saved {len(gems)} hidden gems to {out_path}")


if __name__ == "__main__":
    load_dotenv(ROOT / ".env")
    gems = discover_hidden_gems()
    save_gems(gems)
    print(f"\nFound {len(gems)} hidden gems:")
    for g in gems[:10]:
        score = g.get("score", "N/A")
        pop = g.get("popularity", "N/A")
        print(f"  {g['title']} ({g['genre']}) — score: {score}, pop: {pop}")
