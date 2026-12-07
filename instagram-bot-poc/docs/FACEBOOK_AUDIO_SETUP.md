# Facebook Login + Instagram Audio API — Your Setup Checklist

Use this when you're ready for **#2: licensed reel music** via Meta's Audio API.

Your bot today uses an **IGA** (Instagram Login) token → cannot search or attach Instagram's music library. You need an **EAA** (Facebook Login) token on `graph.facebook.com`.

---

## What you do (one-time, ~30–45 min)

### 1. Link Instagram to a Facebook Page

1. Open Instagram app → **Settings → Account → Linked accounts → Facebook**
2. Connect to a Facebook Page you admin (create one if needed: "Anime News Daily")
3. Confirm @your_animenews shows as the linked professional account

### 2. Meta Developer App — switch product

1. Go to [developers.facebook.com](https://developers.facebook.com/) → your app (`META_APP_ID` in `.env`)
2. Add product: **Instagram API with Facebook Login** (not Instagram Login only)
3. **App Review → Permissions** — request for Development mode (works for app admins/testers):
   - `instagram_basic`
   - `instagram_content_publish`
   - `pages_read_engagement`
   - `pages_show_list`

### 3. Generate an EAA token (not IGA)

1. [Graph API Explorer](https://developers.facebook.com/tools/explorer/)
2. Select **your app**
3. Add permissions above → **Generate Access Token**
4. Log in with the **Facebook account that owns the Page** linked to @your_animenews
5. Exchange for long-lived token:

```bash
curl "https://graph.facebook.com/v22.0/oauth/access_token?grant_type=fb_exchange_token&client_id=YOUR_APP_ID&client_secret=YOUR_APP_SECRET&fb_exchange_token=SHORT_LIVED_EAA_TOKEN"
```

6. Update `.env`:

```env
META_ACCESS_TOKEN=EAA...   # replace IGA... token
```

### 4. Verify IG user ID (same numeric ID usually works)

```bash
curl "https://graph.facebook.com/v22.0/me/accounts?access_token=EAA_TOKEN"
curl "https://graph.facebook.com/v22.0/PAGE_ID?fields=instagram_business_account&access_token=EAA_TOKEN"
```

Confirm `IG_USER_ID` matches `instagram_business_account.id`.

### 5. Test Audio API search

```bash
curl "https://graph.facebook.com/v22.0/ig_audio?audio_type=music&user_id=YOUR_IG_USER_ID&search_query=jujutsu%20kaisen&access_token=EAA_TOKEN"
```

If you get `audio` array with `audio_id` values → music attach will work.

If you get permission errors → app not in Development with your user as tester, or wrong login flow.

### 6. Test publish with silent video + audio_id

Reels must upload **mostly silent** MP4, then attach music:

```bash
# 1. Create silent reel locally
python scripts/publish_reel.py --preset jjk --no-music --dry-run

# 2. After we implement --ig-audio, publish will:
#    - search ig_audio for preset OST query
#    - POST /media with audio_configuration={"audio_id":"...","audio_volume":100,"video_volume":0}
```

---

## What the bot will do after you switch (not built until EAA works)

- `search_ig_audio(query)` → pick `audio_id`
- Publish reels with `--no-music` + `audio_configuration`
- Map presets to search queries from `data/anime_music_credits.json`

---

## Important limitations

| Expectation | Reality |
|-------------|---------|
| Full in-app music picker | API catalog is **smaller** (Sound Collection + authorized tracks) |
| Every anime OP/ED | Many won't appear in API search |
| Keep IGA token | **No** — Audio API requires Facebook Login |
| Preview before publish | Meta does **not** support previewing final reel with attached audio |

---

## Rollback

Keep your old `IGA...` token in a safe note. To revert:

```env
META_ACCESS_TOKEN=IGA...
```

Bot uses `graph.instagram.com` again; music attach disabled, everything else keeps working.

---

## When you're ready

Tell the AI: *"EAA token is in .env, ig_audio search works"* — then we implement `src/media/ig_audio.py` and `--ig-music` on `publish_reel.py`.
