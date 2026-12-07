"""Free, quota-free model fallbacks so the pipeline never dies on API limits.

Providers (tried in order, first success wins):
  TEXT  : Pollinations text (anonymous, unlimited) -> Ollama local -> Gemini
  VISION: Ollama local vision model -> Gemini flash-lite

Gemini's free tier is only 20 requests/day PER MODEL, which is not enough for
2 videos/day when every downloaded photo gets verified. These alternatives keep
the channel running without any paid key.
"""
import base64
import json
import os
import time
from pathlib import Path

import requests

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
POLL_URL = "https://text.pollinations.ai/openai"
POLL_MODEL = "openai-fast"  # GPT-OSS 20B, anonymous tier

# --- quota/provider failover helpers ---

_PROVIDER_STATE = {}  # name -> cooldown_until_epoch
_BYTEZ_CLIENT = None


def _cooldown(name, seconds, reason=""):
    _PROVIDER_STATE[name] = max(_PROVIDER_STATE.get(name, 0.0), time.time() + seconds)
    if reason:
        _log(f"{name} cooldown {seconds}s: {reason}")


def _is_cooled(name):
    return _PROVIDER_STATE.get(name, 0.0) > time.time()


def _quotaish(status=None, text=""):
    t = (text or "").lower()
    if status in (401, 402, 403, 429):
        return True
    return any(k in t for k in (
        "quota", "rate limit", "rate-limit", "too many requests", "insufficient",
        "credit", "balance", "token limit", "tokens", "exceeded", "billing",
        "payment required", "free limit", "daily limit",
    ))


def _env(name, default=""):
    return (os.environ.get(name) or default).strip()


def _openai_compat_chat(base_url, api_key, model, prompt, system=None, max_tokens=1200, temperature=0.7, timeout=120):
    if not base_url or not api_key or not model:
        raise RuntimeError("missing base_url/api_key/model")
    url = base_url.rstrip("/") + "/chat/completions"
    msgs = []
    if system:
        msgs.append({"role": "system", "content": system})
    msgs.append({"role": "user", "content": prompt})
    headers = {"Authorization": f"Bearer {api_key}", "Content-Type": "application/json"}
    body = {"model": model, "messages": msgs, "max_tokens": max_tokens, "temperature": temperature}
    r = requests.post(url, json=body, headers=headers, timeout=(15, timeout))
    if r.status_code >= 400:
        txt = r.text[:300]
        err = RuntimeError(f"http {r.status_code}: {txt}")
        err.status = r.status_code
        err.body = txt
        raise err
    data = r.json()
    choices = data.get("choices") or []
    if not choices:
        raise RuntimeError(f"no choices: {str(data)[:180]}")
    msg = choices[0].get("message") or {}
    content = msg.get("content")
    if isinstance(content, list):
        content = "".join(p.get("text", "") if isinstance(p, dict) else str(p) for p in content)
    if not content and msg.get("reasoning_content"):
        content = msg.get("reasoning_content")
    return (content or "").strip()


def bytez_text(prompt, system=None, max_tokens=1200, temperature=0.7, timeout=180):
    global _BYTEZ_CLIENT
    key = _env("BYTEZ_API_KEY")
    model_id = _env("BYTEZ_MODEL") or _env("BYTEZ_TEXT_MODEL")
    if not key or not model_id:
        raise RuntimeError("BYTEZ_API_KEY/BYTEZ_MODEL not configured")
    try:
        from bytez import Bytez
    except Exception as e:
        raise RuntimeError(f"bytez sdk unavailable: {e}")
    if _BYTEZ_CLIENT is None:
        _BYTEZ_CLIENT = Bytez(key)
    text_in = f"{system}\n\n{prompt}" if system else prompt
    result = _BYTEZ_CLIENT.model(model_id).run([{"role": "user", "content": text_in}])
    err = getattr(result, "error", None)
    if err:
        e = RuntimeError(str(err))
        e.status = 429 if _quotaish(text=str(err)) else None
        e.body = str(err)
        raise e
    out = getattr(result, "output", None)
    if isinstance(out, str):
        return out.strip()
    if isinstance(out, list):
        # some APIs return message/content parts
        parts = []
        for it in out:
            if isinstance(it, dict):
                parts.append(it.get("content") or it.get("text") or json.dumps(it, ensure_ascii=False))
            else:
                parts.append(str(it))
        return "\n".join(p for p in parts if p).strip()
    if isinstance(out, dict):
        return (out.get("content") or out.get("text") or json.dumps(out, ensure_ascii=False)).strip()
    return str(out or "").strip()


def configured_openai_providers():
    """Optional OpenAI-compatible providers via env vars.
    Each entry: (name, base_url_env, key_env, model_env, default_base_url, default_model)
    """
    specs = [
        ("bytez_openai", "BYTEZ_BASE_URL", "BYTEZ_API_KEY", "BYTEZ_MODEL", "https://api.bytez.com/models/v2/openai/v1", _env("BYTEZ_MODEL")),
        ("groq", "GROQ_BASE_URL", "GROQ_API_KEY", "GROQ_MODEL", "https://api.groq.com/openai/v1", "llama-3.1-8b-instant"),
        ("openrouter", "OPENROUTER_BASE_URL", "OPENROUTER_API_KEY", "OPENROUTER_MODEL", "https://openrouter.ai/api/v1", "meta-llama/llama-3.1-8b-instruct:free"),
        ("cerebras", "CEREBRAS_BASE_URL", "CEREBRAS_API_KEY", "CEREBRAS_MODEL", "https://api.cerebras.ai/v1", "llama3.1-8b"),
        ("together", "TOGETHER_BASE_URL", "TOGETHER_API_KEY", "TOGETHER_MODEL", "https://api.together.xyz/v1", "meta-llama/Llama-3.2-3B-Instruct-Turbo"),
        ("gemini_openai", "GEMINI_OPENAI_BASE_URL", "GEMINI_API_KEY", "GEMINI_OPENAI_MODEL", "https://generativelanguage.googleapis.com/v1beta/openai", _env("GEMINI_MODEL") or "gemini-2.5-flash"),
    ]
    out = []
    for name, bu_env, key_env, model_env, default_bu, default_model in specs:
        key = _env(key_env)
        if not key:
            continue
        base = _env(bu_env) or default_bu
        model = _env(model_env) or default_model
        if base and model:
            out.append((name, base, key, model))
    return out





def _log(msg):
    print(f"  [models] {msg}", flush=True)


# ---------------------------------------------------------------- text


_poll_next_ok = [0.0]  # pollinations free tier: 1 reply / 30s per IP (402)


def poll_text(prompt, system=None, max_tokens=2000, temperature=0.8, timeout=90):
    msgs = []
    if system:
        msgs.append({"role": "system", "content": system})
    msgs.append({"role": "user", "content": prompt})
    body = {"model": POLL_MODEL, "messages": msgs,
            "max_tokens": max_tokens, "temperature": temperature}
    # pollinations: 402 FREE_LIMIT (1 reply/30s) + read-timeouts -> pace + retry
    last = None
    read_timeout = min(timeout, 100) if max_tokens <= 1000 else 260
    for attempt in range(3):
        wait = _poll_next_ok[0] - time.time()
        if wait > 0:
            time.sleep(wait)
        try:
            r = requests.post(POLL_URL, json=body, timeout=(15, read_timeout))
            if r.status_code in (402, 429):
                _poll_next_ok[0] = time.time() + 31
                _log(f"pollinations free limit (HTTP {r.status_code}), "
                     f"waiting 31s before retry {attempt + 1}/3")
                last = RuntimeError(f"pollinations free limit (HTTP {r.status_code})")
                continue
            r.raise_for_status()
            data = r.json()
            choices = data.get("choices") or []
            if not choices:
                raise RuntimeError(f"no choices in response: {str(data)[:120]}")
            content = choices[0].get("message", {}).get("content", "")
            if content:
                return content
            raise RuntimeError("empty content")
        except Exception as e:
            last = e
            _log(f"pollinations attempt {attempt + 1}/3 failed ({type(e).__name__})")
            time.sleep(4 * (attempt + 1))
    raise last


def ollama_text(prompt, system=None, model=None, max_tokens=2000,
                temperature=0.8, timeout=240):
    model = model or os.environ.get("LOCAL_TEXT_MODEL") or "qwen3.5:4b"
    prompt_full = f"{system}\n\n{prompt}" if system else prompt
    payload = {"model": model, "prompt": prompt_full, "stream": False,
               "think": False,
               "options": {"num_predict": max_tokens, "temperature": temperature}}
    r = requests.post(f"{OLLAMA_HOST}/api/generate", json=payload, timeout=timeout)
    r.raise_for_status()
    j = r.json()
    resp = (j.get("response") or "").strip()
    if not resp and j.get("thinking"):
        # some models return content only after thinking; retry with small think budget allowance
        payload2 = dict(payload); payload2.pop("think", None)
        payload2["options"] = dict(payload["options"]); payload2["options"]["num_predict"] = max(max_tokens, 400)
        r2 = requests.post(f"{OLLAMA_HOST}/api/generate", json=payload2, timeout=timeout)
        r2.raise_for_status()
        j = r2.json(); resp = (j.get("response") or "").strip() or (j.get("thinking") or "").strip()
    return resp


def _gemini_native_text(prompt, max_tokens=2000, temperature=0.8):
    import config
    if not getattr(config, "GEMINI_API_KEY", None):
        raise RuntimeError("gemini key missing")
    for model in (config.GEMINI_MODEL, config.GEMINI_FALLBACK_MODEL):
        url = (f"https://generativelanguage.googleapis.com/v1beta/models/"
               f"{model}:generateContent?key={config.GEMINI_API_KEY}")
        body = {"contents": [{"parts": [{"text": prompt}]}],
                "generationConfig": {"temperature": temperature, "maxOutputTokens": max_tokens}}
        r = requests.post(url, json=body, timeout=120)
        if r.status_code >= 400:
            e = RuntimeError(f"gemini {model} http {r.status_code}: {r.text[:180]}")
            e.status = r.status_code; e.body = r.text
            if _quotaish(r.status_code, r.text):
                _cooldown(f"gemini:{model}", 600, f"http {r.status_code}")
            raise e
        parts = r.json()["candidates"][0]["content"].get("parts") or []
        out = " ".join(p.get("text", "") for p in parts).strip()
        if out:
            return out
    raise RuntimeError("gemini empty")


def _try_provider(name, fn):
    if _is_cooled(name):
        return None, f"{name}: cooling down"
    try:
        out = fn()
        if out and len(str(out).strip()) > 8:
            return str(out).strip(), None
        return None, f"{name}: empty"
    except Exception as e:
        status = getattr(e, "status", None)
        body = getattr(e, "body", "") or str(e)
        if _quotaish(status=status, text=body):
            cd = 1800 if status in (402, 429) or "quota" in body.lower() or "daily" in body.lower() or "free limit" in body.lower() else 300
            _cooldown(name, cd, f"{status or type(e).__name__}")
        return None, f"{name}: {type(e).__name__}:{str(e)[:160]}"


def text(prompt, system=None, max_tokens=2000, temperature=0.8, allow_gemini=True):
    """Best-effort text generation with automatic quota/rate-limit failover."""
    errors = []
    chain = []

    # Optional OpenAI-compatible/cloud providers from env (keys not stored in code)
    for name, base, key, model in configured_openai_providers():
        if name == "bytez_openai" and _env("BYTEZ_API_KEY") and _env("BYTEZ_MODEL") and not _env("BYTEZ_BASE_URL"):
            # prefer SDK path for Bytez by default; OpenAI-compat can be enabled via BYTEZ_BASE_URL
            pass
        chain.append((f"{name}:{model}", lambda b=base, k=key, m=model: _openai_compat_chat(b, k, m, prompt, system=system, max_tokens=max_tokens, temperature=temperature)))

    # Bytez SDK path (if configured)
    if _env("BYTEZ_API_KEY") and _env("BYTEZ_MODEL"):
        chain.append(("bytez:sdk", lambda: bytez_text(prompt, system=system, max_tokens=max_tokens, temperature=temperature)))

    # Existing free/local fallbacks
    chain.append(("pollinations", lambda: poll_text(prompt, system=system, max_tokens=max_tokens, temperature=temperature)))
    chain.append(("ollama", lambda: ollama_text(prompt, system=system, max_tokens=max_tokens, temperature=temperature)))
    if allow_gemini:
        chain.append(("gemini", lambda: _gemini_native_text(prompt, max_tokens=max_tokens, temperature=temperature)))

    for name, fn in chain:
        out, err = _try_provider(name, fn)
        if err:
            errors.append(err)
            continue
        if name.split(":")[0] not in ("ollama", "pollinations"):
            _log(f"using {name}")
        return out
    raise RuntimeError("all text providers failed: " + " | ".join(errors[-8:]))


def text_json(prompt, system=None, temperature=0.8, max_tokens=2000):
    """Generate JSON, tolerating models that wrap it in prose or code fences."""
    raw = text(prompt, system=system, max_tokens=max_tokens, temperature=temperature)
    return _extract_json(raw)


def _extract_json(raw):
    if not raw:
        return None
    s = raw.strip()
    if "```" in s:
        parts = s.split("```")
        for p in parts:
            p = p.strip()
            if p.startswith("{"):
                s = p
                break
            if p.startswith("json"):
                s = p[4:].strip()
                break
    start = s.find("{")
    end = s.rfind("}")
    if start == -1 or end == -1:
        return None
    try:
        return json.loads(s[start:end + 1])
    except Exception:
        return None


# ---------------------------------------------------------------- vision

VISION_MODELS = ["qwen3.5:4b", "moondream", "llava", "llama3.2-vision"]
LOCAL_VISION_MODEL = os.environ.get("LOCAL_VISION_MODEL", "qwen3.5:4b")


def ollama_available():
    try:
        requests.get(f"{OLLAMA_HOST}/api/tags", timeout=3).raise_for_status()
        return True
    except Exception:
        return False


def ollama_vision_models():
    try:
        r = requests.get(f"{OLLAMA_HOST}/api/tags", timeout=5)
        r.raise_for_status()
        names = [m["name"] for m in r.json().get("models", [])]
        pref = [LOCAL_VISION_MODEL] if LOCAL_VISION_MODEL else []
        ordered = pref + [m for m in VISION_MODELS if m not in pref]
        return [m for m in ordered if any(n == m or n.startswith(m.split(":")[0] + ":") or n == m.split(":")[0] for n in names)]
    except Exception:
        return []


def ollama_vision(image_path, question, timeout=300, model=None):
    models = [model] if model else ollama_vision_models()
    if not models:
        raise RuntimeError("no local vision model installed (ollama pull moondream)")
    import base64 as _b64
    with open(image_path, "rb") as f:
        b64 = _b64.b64encode(f.read()).decode()
    last = None
    for m in models:
        try:
            payload = {"model": m, "prompt": question, "stream": False,
                       "images": [b64], "think": False,
                       "options": {"num_predict": 12, "temperature": 0}}
            r = requests.post(f"{OLLAMA_HOST}/api/generate", json=payload, timeout=timeout)
            r.raise_for_status()
            j = r.json()
            resp = (j.get("response") or "").strip()
            if not resp and j.get("thinking"): continue
            return resp
        except Exception as e:
            last = e
    raise RuntimeError(f"ollama vision failed: {last}")


if __name__ == "__main__":
    print("ollama running:", ollama_available())
    print("vision models :", ollama_vision_models() or "NONE - run: ollama pull moondream")
    try:
        print("pollinations  :", poll_text("Say OK")[:40])
    except Exception as e:
        print("pollinations  : ERR", e)