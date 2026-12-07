import requests

url = "https://text.pollinations.ai/openai"
tests = [("openai-fast", 2000), ("openai-fast", 400), ("openai", 2000), ("gpt-oss", 2000)]
for m, mt in tests:
    body = {"model": m, "messages": [{"role": "user", "content": "Reply with just: OK"}],
            "max_tokens": mt, "temperature": 0.8}
    try:
        r = requests.post(url, json=body, timeout=(15, 60))
        print(f"model={m} max_tokens={mt} -> {r.status_code}  {r.text[:130]!r}")
    except Exception as e:
        print(f"model={m} max_tokens={mt} EXC {type(e).__name__}: {str(e)[:90]}")
