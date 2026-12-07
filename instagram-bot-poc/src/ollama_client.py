"""Ollama local LLM integration — fallback/alternative to Gemini API.

Requires:
  1. Ollama installed: https://ollama.com/download
  2. Model pulled:     ollama pull llama3.2:1b  (or phi3:mini, gemma2:2b)

Usage:
    from src.ollama_client import OllamaClient
    client = OllamaClient()
    text = client.generate("Write a caption for Sukuna vs Mahoraga")
"""

from __future__ import annotations

import json
import logging
import subprocess
import time
from dataclasses import dataclass

logger = logging.getLogger(__name__)

OLLAMA_HOST = "http://127.0.0.1:11434"

DEFAULT_MODEL = "llama3.2:1b"  # 1.3 GB — small, fast, CPU-friendly
FALLBACK_MODELS = ["phi3:mini", "gemma2:2b", "tinyllama"]


@dataclass
class OllamaResult:
    text: str
    model: str
    duration_ms: int
    error: str | None = None


class OllamaNotAvailable(Exception):
    """Ollama is not installed or not running."""


class OllamaClient:
    def __init__(self, model: str = "", host: str = OLLAMA_HOST):
        self.host = host
        self.model = model or DEFAULT_MODEL
        self._available: bool | None = None

    def check_available(self) -> bool:
        import requests
        try:
            r = requests.get(f"{self.host}/api/tags", timeout=3)
            if r.status_code == 200:
                models = r.json().get("models", [])
                available = [m["name"] for m in models]
                if not available:
                    logger.warning("Ollama running but no models pulled. Run: ollama pull %s", self.model)
                else:
                    logger.info("Ollama available. Models: %s", ", ".join(available))
                self._available = True
                return True
        except requests.ConnectionError:
            pass
        self._available = False
        return False

    def ensure_running(self) -> None:
        if not self._check_ollama_process():
            logger.info("Starting Ollama...")
            try:
                subprocess.Popen(
                    ["ollama", "serve"],
                    stdout=subprocess.DEVNULL,
                    stderr=subprocess.DEVNULL,
                    creationflags=subprocess.CREATE_NO_WINDOW,
                )
                time.sleep(3)
            except FileNotFoundError:
                raise OllamaNotAvailable(
                    "Ollama not installed. Download from https://ollama.com/download"
                )
        if not self.check_available():
            raise OllamaNotAvailable(
                "Ollama not responding. Make sure ollama serve is running."
            )

    def _check_ollama_process(self) -> bool:
        try:
            r = subprocess.run(
                ["ollama", "--version"],
                capture_output=True, text=True, timeout=5,
            )
            return r.returncode == 0
        except FileNotFoundError:
            return False

    def generate(
        self,
        prompt: str,
        system: str = "",
        model: str | None = None,
        temperature: float = 0.7,
        max_tokens: int = 512,
    ) -> OllamaResult:
        import requests
        use_model = model or self.model
        payload = {
            "model": use_model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature,
                "num_predict": max_tokens,
            },
        }
        if system:
            payload["system"] = system

        start = time.time()
        try:
            r = requests.post(
                f"{self.host}/api/generate",
                json=payload,
                timeout=120,
            )
            r.raise_for_status()
            data = r.json()
            elapsed = int((time.time() - start) * 1000)
            text = data.get("response", "").strip()
            return OllamaResult(text=text, model=use_model, duration_ms=elapsed)
        except requests.ConnectionError:
            raise OllamaNotAvailable("Ollama not running. Start with: ollama serve")
        except Exception as e:
            return OllamaResult(text="", model=use_model, duration_ms=0, error=str(e))

    def punctuate(self, text: str) -> str:
        result = self.generate(
            f"Add punctuation and line breaks to this text. Return ONLY the punctuated text, no explanation:\n\n{text}",
            temperature=0.3,
            max_tokens=1024,
        )
        if result.error or not result.text:
            return text
        return result.text

    def describe_frame(self, frame_description: str) -> str:
        result = self.generate(
            f"Describe what's happening in this anime scene: {frame_description}",
            temperature=0.5,
            max_tokens=256,
        )
        if result.error or not result.text:
            return frame_description
        return result.text

    def generate_script(self, topic: str, character: str = "") -> str:
        system_prompt = ""
        if character:
            system_prompt = f"You are {character} from anime. Speak in character."
        result = self.generate(
            f"Write a short 15-30 second analysis script about {topic}. "
            f"Keep it punchy and engaging for Instagram Reels.",
            system=system_prompt,
            temperature=0.8,
            max_tokens=512,
        )
        if result.error or not result.text:
            return ""
        return result.text

    def generate_hook(self, scene_title: str, anime: str) -> str:
        """Generate a DM-share optimized hook for an anime scene."""
        result = self.generate(
            f"Write ONE short hook for an Instagram Reel about '{scene_title}' from {anime}. "
            f"The hook should make people want to DM it to a friend. "
            f"Keep it under 10 words. Return ONLY the hook, no quotes.",
            temperature=0.7,
            max_tokens=50,
        )
        if result.error or not result.text:
            return ""
        return result.text.strip().strip('"').strip("'")

    def generate_seo_caption(self, scene_title: str, anime: str, hook: str = "") -> str:
        """Generate a DM-optimized SEO caption for an anime reel."""
        hook_line = f"Hook: {hook}" if hook else ""
        result = self.generate(
            f"Write a short Instagram caption for a Reel about '{scene_title}' from {anime}. "
            f"{hook_line}\n"
            f"Style: DM-share focused, conversational, no hashtags. "
            f"End with a question to drive comments. 3-4 sentences.",
            temperature=0.6,
            max_tokens=200,
        )
        if result.error or not result.text:
            return ""
        return result.text.strip()

    def generate_hashtags(self, anime: str, scene_title: str, count: int = 8) -> str:
        """Generate trending hashtags for an anime reel."""
        result = self.generate(
            f"Generate {count} hashtags for an Instagram Reel about '{scene_title}' from {anime}. "
            f"Mix of anime-specific, trending, and discoverable tags. "
            f"Return as space-separated hashtags only.",
            temperature=0.5,
            max_tokens=150,
        )
        if result.error or not result.text:
            return ""
        return result.text.strip()

    def pick_best_scene(self, scenes: list[tuple[str, str]], trending: list[str]) -> str | None:
        """Given a list of (slug, anime_name) scenes and trending anime, pick the best one."""
        scene_list = "\n".join(f"- {s[0]} ({s[1]})" for s in scenes[:10])
        trending_str = ", ".join(trending[:10])
        result = self.generate(
            f"Which scene would perform BEST on Instagram Reels right now?\n\n"
            f"Available scenes:\n{scene_list}\n\n"
            f"Currently trending anime: {trending_str}\n\n"
            f"Pick ONE slug. Return ONLY the slug name.",
            temperature=0.3,
            max_tokens=30,
        )
        if result.error or not result.text:
            return None
        return result.text.strip()
