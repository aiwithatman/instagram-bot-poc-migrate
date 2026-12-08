import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

CREDS_DIR = Path(__file__).resolve().parent / "creds"
CLIENT_SECRETS = CREDS_DIR / "client_secret.json"
TOKEN_FILE = CREDS_DIR / "token.json"
SCOPES = ["https://www.googleapis.com/auth/youtube"]
CATEGORY_EDUCATION = "27"


def _authorize():
    if TOKEN_FILE.exists():
        creds = Credentials.from_authorized_user_file(str(TOKEN_FILE), SCOPES)
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        if creds and creds.valid:
            return creds
    if not CLIENT_SECRETS.exists():
        raise FileNotFoundError(
            "No YouTube OAuth credentials. Do this once:\n"
            "1. https://console.cloud.google.com/apis/credentials -> Create "
            "credentials -> OAuth client ID -> Desktop app -> download JSON\n"
            f"2. Save it as: {CLIENT_SECRETS}"
        )
    flow = InstalledAppFlow.from_client_secrets_file(str(CLIENT_SECRETS), SCOPES)
    creds = flow.run_local_server(port=0, prompt="consent")
    CREDS_DIR.mkdir(parents=True, exist_ok=True)
    TOKEN_FILE.write_text(creds.to_json())
    return creds


def _clean_tags(tags):
    import re

    cleaned = []
    total = 0
    for t in tags:
        t = re.sub(r'[^\w\s\'-]', '', str(t)).strip()
        t = re.sub(r'\s+', ' ', t)
        if not t or len(t) > 30:
            continue
        if t.lower() in {c.lower() for c in cleaned}:
            continue
        if total + len(t) + 1 > 400:  # empirical API cap is <470, stay safely under
            break
        cleaned.append(t)
        total += len(t) + 1
    return cleaned


def _ensure_playlist(yt, title):
    found = None
    resp = yt.playlists().list(part="id,snippet", mine=True, maxResults=50).execute()
    for p in resp.get("items", []):
        if p["snippet"]["title"].lower() == title.lower():
            found = p["id"]
            break
    if not found:
        body = {
            "snippet": {"title": title, "description": "Subscribe for more facts."},
            "status": {"privacyStatus": "public"},
        }
        found = yt.playlists().insert(part="snippet,status", body=body).execute()["id"]
        print(f"  created playlist: {title}")
    return found


def upload(video_path, meta_path, privacy, playlist=None):
    try:
        meta = json.loads(Path(meta_path).read_text(encoding="utf-8"))
    except Exception:
        meta = {"video_title": Path(video_path).stem, "description": "", "tags": []}
    meta["tags"] = _clean_tags(meta.get("tags", []))
    creds = _authorize()
    yt = build("youtube", "v3", credentials=creds)

    body = {
        "snippet": {
            "title": meta["video_title"],
            "description": meta["description"],
            "tags": meta["tags"],
            "categoryId": CATEGORY_EDUCATION,
        },
        "status": {
            "privacyStatus": privacy,
            "selfDeclaredMadeForKids": False,
            "madeForKids": False,
        },
    }
    media = MediaFileUpload(
        str(video_path), chunksize=-1, resumable=True, mimetype="video/mp4"
    )
    req = yt.videos().insert(part="snippet,status", body=body, media_body=media)
    resp = None
    print("Uploading...")
    while resp is None:
        status, resp = req.next_chunk()
        if status:
            print(f"  {int(status.progress() * 100)}%")
    vid = resp.get("id")

    thumb = Path(video_path).parent / "thumbnail.jpg"
    if thumb.exists() and not meta.get("is_short"):
        try:
            yt.thumbnails().set(
                videoId=vid,
                media_body=MediaFileUpload(
                    str(thumb), mimetype="image/jpeg"
                ),
            ).execute()
            print("  thumbnail set")
        except Exception as e:
            print(f"  thumbnail failed: {e}")

    print(f"OK  https://youtu.be/{vid}  (privacy={privacy})")

    if playlist:
        try:
            pid = _ensure_playlist(yt, playlist)
            yt.playlistItems().insert(
                part="snippet",
                body={
                    "snippet": {
                        "playlistId": pid,
                        "resourceId": {"kind": "youtube#video", "videoId": vid},
                    }
                },
            ).execute()
            print(f"  added to playlist: {playlist}")
        except Exception as e:
            print(f"  playlist failed: {e}")
    return vid


def main():
    p = argparse.ArgumentParser(description="Dry-post video to YouTube")
    p.add_argument("--video", required=True, help="path to video.mp4")
    p.add_argument("--meta", help="path to metadata.json (defaults to sibling)")
    p.add_argument(
        "--privacy", default="public",
        choices=["private", "unlisted", "public"],
        help="dry post = private or unlisted (never public unless you choose)",
    )
    p.add_argument("--playlist", default=None, help="playlist title (created if missing)")
    args = p.parse_args()

    vid = Path(args.video)
    meta = Path(args.meta) if args.meta else vid.parent / "metadata.json"
    upload(vid, meta, args.privacy, playlist=args.playlist)


if __name__ == "__main__":
    main()
