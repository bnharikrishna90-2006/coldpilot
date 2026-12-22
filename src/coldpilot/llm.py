"""Provider-agnostic LLM adapters using Python stdlib urllib only.

Supported providers:
  - offline : deterministic template/persona engine (ZERO keys, ZERO network)
  - ollama  : local Ollama daemon (default http://127.0.0.1:11434)
  - openai  : any OpenAI-compatible chat completions endpoint (OpenAI, Groq, DeepSeek, etc.)
  - gemini  : Google Gemini Generative Language API

Every call returns `provider_used` explicitly so callers always know whether
output came from a live LLM or the offline engine.
"""

from __future__ import annotations

import json
import os
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Optional


@dataclass
class LLMResponse:
    text: str
    provider_used: str
    model: str
    fallback_reason: Optional[str] = None


def _post_json(url: str, payload: dict, headers: dict, timeout: float = 20.0) -> dict:
    req = urllib.request.Request(
        url,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json", **headers},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8"))


def generate_with_provider(
    prompt: str,
    provider: str = "auto",
    timeout: float = 20.0,
) -> Optional[LLMResponse]:
    """Attempt live LLM generation when configured; return None for offline mode."""
    selected = (provider or os.getenv("COLDPILOT_PROVIDER", "auto")).lower().strip()
    if selected == "offline":
        return None

    # OpenAI-compatible API
    if selected in ("openai", "auto") and os.getenv("OPENAI_API_KEY"):
        base = os.getenv("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/")
        model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
        try:
            data = _post_json(
                f"{base}/chat/completions",
                {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": "You write crisp, honest, zero-fluff cold emails under 110 words with one polite opt-out line and one low-friction CTA question."},
                        {"role": "user", "content": prompt},
                    ],
                    "temperature": 0.4,
                },
                {"Authorization": f"Bearer {os.environ['OPENAI_API_KEY']}"},
                timeout=timeout,
            )
            content = data["choices"][0]["message"]["content"].strip()
            return LLMResponse(text=content, provider_used="openai", model=model)
        except Exception as exc:
            if selected == "openai":
                return LLMResponse(text="", provider_used="offline_fallback", model="deterministic", fallback_reason=str(exc))

    # Google Gemini API
    if selected in ("gemini", "auto") and os.getenv("GEMINI_API_KEY"):
        model = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        key = os.environ["GEMINI_API_KEY"]
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}"
        try:
            data = _post_json(
                url,
                {"contents": [{"parts": [{"text": prompt}]}]},
                {},
                timeout=timeout,
            )
            content = data["candidates"][0]["content"]["parts"][0]["text"].strip()
            return LLMResponse(text=content, provider_used="gemini", model=model)
        except Exception as exc:
            if selected == "gemini":
                return LLMResponse(text="", provider_used="offline_fallback", model="deterministic", fallback_reason=str(exc))

    # Local Ollama
    if selected == "ollama":
        base = os.getenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
        model = os.getenv("OLLAMA_MODEL", "llama3.2")
        try:
            data = _post_json(
                f"{base}/api/generate",
                {"model": model, "prompt": prompt, "stream": False},
                {},
                timeout=timeout,
            )
            content = data.get("response", "").strip()
            if content:
                return LLMResponse(text=content, provider_used="ollama", model=model)
        except Exception as exc:
            return LLMResponse(text="", provider_used="offline_fallback", model="deterministic", fallback_reason=str(exc))

    return None
