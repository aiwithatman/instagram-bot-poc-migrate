"""Validate Meta / Instagram API setup before publishing."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.client import InstagramAPIError, InstagramPublisher  # noqa: E402
from src.config import Settings  # noqa: E402


def main() -> int:
    print("Instagram Bot POC — setup check\n")

    try:
        settings = Settings.from_env()
    except ValueError as exc:
        print(f"FAIL  {exc}")
        return 1

    publisher = InstagramPublisher(
        access_token=settings.meta_access_token,
        ig_user_id=settings.ig_user_id,
        api_version=settings.graph_api_version,
    )

    checks: list[tuple[str, bool, str]] = []

    # Token debug — Facebook Login tokens only (EAA...). Instagram Login (IGA...) uses a different host.
    if settings.meta_access_token.startswith("IGA"):
        checks.append((
            "Token type",
            True,
            "Instagram Login (IGA) — uses graph.instagram.com",
        ))
    elif settings.meta_app_id and settings.meta_app_secret:
        try:
            import requests

            resp = requests.get(
                f"https://graph.facebook.com/{settings.graph_api_version}/debug_token",
                params={
                    "input_token": settings.meta_access_token,
                    "access_token": f"{settings.meta_app_id}|{settings.meta_app_secret}",
                },
                timeout=30,
            )
            data = resp.json().get("data", {})
            valid = data.get("is_valid", False)
            scopes = data.get("scopes", [])
            checks.append(("Access token valid", valid, f"scopes: {', '.join(scopes) or 'none'}"))
            for required in ("instagram_basic", "instagram_content_publish"):
                has_scope = required in scopes or f"instagram_business_{required.split('_', 1)[1]}" in scopes
                checks.append((f"Scope: {required}", has_scope, "grant in Graph API Explorer if missing"))
        except Exception as exc:
            checks.append(("Token debug", False, str(exc)))
    else:
        checks.append(("App ID/secret for token debug", False, "optional — set META_APP_ID/SECRET"))

    # IG profile reachable
    try:
        profile = publisher._request(
            "GET",
            settings.ig_user_id,
            params={"fields": "username,name,profile_picture_url"},
        )
        username = profile.get("username", "?")
        checks.append(("Instagram account reachable", True, f"@{username}"))
    except InstagramAPIError as exc:
        checks.append(("Instagram account reachable", False, str(exc)))

    print("Results:")
    all_ok = True
    for name, ok, detail in checks:
        status = "OK  " if ok else "FAIL"
        print(f"  [{status}] {name} — {detail}")
        all_ok = all_ok and ok

    print()
    if all_ok:
        print("Ready to publish. Try: python scripts/publish_post.py --dry-run posts/example_post.json")
        return 0

    print("Fix the failures above, then re-run this script.")
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
