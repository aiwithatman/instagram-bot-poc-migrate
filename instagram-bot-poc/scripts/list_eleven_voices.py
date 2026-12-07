"""List ElevenLabs voices."""
import requests, os, json
from dotenv import load_dotenv
load_dotenv(".env")
key = os.getenv("ELEVENLABS_API_KEY")
resp = requests.get(
    "https://api.elevenlabs.io/v1/voices",
    headers={"xi-api-key": key},
)
for v in resp.json().get("voices", []):
    print(f'{v["voice_id"]} | {v["name"]} | {v.get("category","")} | {v.get("labels",{})}')
