"""Resolve Instagram Business Account ID from a Facebook Page access token."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import requests
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


def main() -> int:
    load_dotenv(ROOT / ".env")

    parser = argparse.ArgumentParser(description="Find IG_USER_ID from Meta access token")
    parser.add_argument("--token", help="Override META_ACCESS_TOKEN from .env")
    parser.add_argument("--version", default="v22.0", help="Graph API version")
    args = parser.parse_args()

    import os

    token = args.token or os.getenv("META_ACCESS_TOKEN", "").strip()
    if not token:
        print("ERROR: Set META_ACCESS_TOKEN in .env or pass --token")
        return 1

    base = f"https://graph.facebook.com/{args.version}"

    pages_resp = requests.get(
        f"{base}/me/accounts",
        params={"access_token": token, "fields": "id,name,access_token"},
        timeout=30,
    )
    pages_data = pages_resp.json()

    if "error" in pages_data:
        print(f"ERROR: {pages_data['error'].get('message')}")
        return 1

    pages = pages_data.get("data", [])
    if not pages:
        print("No Facebook Pages found. Link a Page to your Instagram account first.")
        return 1

    print(f"Found {len(pages)} Facebook Page(s):\n")

    for page in pages:
        page_id = page["id"]
        page_name = page.get("name", page_id)
        page_token = page.get("access_token", token)

        ig_resp = requests.get(
            f"{base}/{page_id}",
            params={
                "fields": "instagram_business_account{id,username}",
                "access_token": page_token,
            },
            timeout=30,
        )
        ig_data = ig_resp.json()
        ig_account = ig_data.get("instagram_business_account")

        if ig_account:
            print(f"  Page: {page_name}")
            print(f"  IG_USER_ID: {ig_account['id']}")
            print(f"  Username:   @{ig_account.get('username', '?')}")
            print()
        else:
            print(f"  Page: {page_name} — no Instagram account linked")
            print()

    print("Add IG_USER_ID to your .env file.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
