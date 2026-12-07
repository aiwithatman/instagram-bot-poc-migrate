"""Check cvoice.ai dataset for Peter Griffin."""
import requests, json

r = requests.get("https://cvoice.ai/dataset_search.json", timeout=60)
chars = r.json()

found = []
for c in chars:
    name = c.get("name", "").lower()
    if "peter" in name:
        found.append(c)

print(f"Total chars: {len(chars)}")
print(f"Found {len(found)} with 'peter' in name:")
for c in found:
    uname = c.get("username", "")
    vc = c.get("voice_count", 0)
    print(f'  {c["name"]} (username={uname}, voices={vc})')

# Now get their voice IDs
if found:
    r2 = requests.get("https://cvoice.ai/dataset_voices.json", timeout=60)
    vmap = r2.json()
    for c in found:
        uname = c.get("username", "")
        voices = vmap.get(uname, [])
        for v in voices:
            print(f'  Voice: {v["name"]} id={v["voice_id"]} curated={v.get("curated")}')
