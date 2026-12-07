"""Debug FakeYou API response directly."""
import requests, json, time, uuid

BASE = "https://api.fakeyou.com"

# Login first
s = requests.Session()
s.headers["Accept"] = "application/json"
login_resp = s.post(f"{BASE}/login", json={
    "username_or_email": "atmanashish1996@gmail.com",
    "password": "G.kz*2*8t6iPiXD",
})
print(f"Login: {login_resp.status_code}", login_resp.json().get("success"))

# Get session info
sess = s.get(f"{BASE}/session").json()
user = sess.get("user", {})
print(f"User: {user.get('username')}, plan: {user.get('fakeyou_plan')}")

# Make TTS job
uid = str(uuid.uuid4())
create = s.post(f"{BASE}/tts/inference", json={
    "uuid_idempotency_token": uid,
    "tts_model_token": "weight_ymc3szhr46qbfgbyed9fp33cf",
    "inference_text": "Hello, who is Why-Man?",
})
ijt = create.json().get("inference_job_token")
print(f"Job token: {ijt}")

# Poll
for i in range(30):
    time.sleep(2)
    r = s.get(f"{BASE}/tts/job/{ijt}")
    j = r.json()
    state = j.get("state", {})
    status = state.get("status")
    path = state.get("maybe_public_bucket_wav_audio_path")
    result_token = state.get("maybe_result_token")
    maybe_result_token = state.get("maybe_result_token")
    print(f"  [{i}] status={status} path={path} result_token={result_token}")
    print(f"    state keys: {list(state.keys())}")
    if status == "complete_success":
        if path:
            dl = s.get(f"https://cdn-2.fakeyou.com{path}")
            open("output/fakeyou_peter_login.wav", "wb").write(dl.content)
            print(f"Downloaded: {len(dl.content)} bytes")
        else:
            # Maybe the audio is available via a different endpoint
            print(f"Full state: {json.dumps(state, indent=2)[:1000]}")
            # Try alternative download via result token
            if result_token:
                dl2 = s.get(f"{BASE}/tts/result/{result_token}")
                print(f"Result download: {dl2.status_code}")
        break
    elif status in ("dead", "attempt_failed"):
        print(f"Failed: {json.dumps(j, indent=2)[:500]}")
        break
