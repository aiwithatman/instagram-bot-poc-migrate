"""Show current Instagram profile + recommended copy (bio must be set manually)."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.client import InstagramPublisher  # noqa: E402
from src.config import Settings  # noqa: E402

RECOMMENDED = {
    "name": "Anime News Daily 🇮🇳",
    "bio": (
        "📰 Daily anime news for India\n"
        "🔥 Debates • Manga • New episodes\n"
        "🍥 Follow for your daily anime fix\n"
        "👇 Latest drops below"
    ),
    "website": "https://www.animenewsnetwork.com/",
}


def main() -> int:
    settings = Settings.from_env()
    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    profile = publisher._request(
        "GET",
        settings.ig_user_id,
        params={
            "fields": "username,name,biography,website,followers_count,follows_count,media_count",
        },
    )

    print("Instagram Profile Setup\n")
    print("⚠️  Meta's API cannot UPDATE bio/name/website — read-only.")
    print("    Copy the recommended text below into the Instagram app.\n")

    print("── CURRENT ──")
    print(f"  Username:   @{profile.get('username', '?')}")
    print(f"  Name:       {profile.get('name', '(not set)')}")
    print(f"  Bio:        {profile.get('biography', '(empty)')}")
    print(f"  Website:    {profile.get('website', '(empty)')}")
    print(f"  Followers:  {profile.get('followers_count', 0)}")
    print(f"  Following:  {profile.get('follows_count', 0)}")
    print(f"  Posts:      {profile.get('media_count', 0)}")

    print("\n── RECOMMENDED (copy into Instagram → Edit profile) ──")
    print(f"  Name:\n    {RECOMMENDED['name']}\n")
    print(f"  Bio:\n")
    for line in RECOMMENDED["bio"].splitlines():
        print(f"    {line}")
    print(f"\n  Website:\n    {RECOMMENDED['website']}")

    print("\n── STEPS ──")
    print("  1. Open Instagram app → your profile → Edit profile")
    print("  2. Paste Name and Bio from above")
    print("  3. Upload profile pic: output/profile_pic.jpg")
    print("  4. Add Story Highlights: News, Debates, Gaming")
    print(f"\nFull guide: {ROOT / 'profile' / 'recommended_profile.txt'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
