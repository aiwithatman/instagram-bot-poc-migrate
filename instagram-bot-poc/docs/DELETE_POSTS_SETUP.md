# Delete posts via API

Publishing uses **Instagram Login** (`IGA...` → `graph.instagram.com`).  
**Deleting** requires **Facebook Login** (`EAA...` → `graph.facebook.com`) with `instagram_manage_contents`.

## Quick setup

1. Open [Graph API Explorer](https://developers.facebook.com/tools/explorer/)
2. Select your Meta app
3. Add permissions:
   - `instagram_basic`
   - `instagram_manage_contents`
   - `pages_show_list` (if Page-linked)
4. Generate User Token → copy short-lived `EAA...` token
5. Exchange for long-lived token (same as publish token exchange)
6. Add to `.env`:

```env
META_FB_ACCESS_TOKEN=EAA...long_lived_token...
```

7. Delete:

```bash
python scripts/delete_post.py --match "rock lee" --yes
python scripts/delete_post.py 18215603161328661 --yes
```

## Without EAA token

Delete in the Instagram app: open post → **⋯** → **Delete**.

List IDs:

```bash
python scripts/delete_post.py --list
```
