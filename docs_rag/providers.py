"""Thin HTTP clients for the two API shapes most LLM vendors speak.

- "anthropic": the Messages API (Claude, and gateways that mirror it)
- "openai": Chat Completions (OpenAI, OpenRouter, vLLM, most others)

Plain httpx, no vendor SDK, so switching model is a config change.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field

import httpx
from dotenv import load_dotenv

load_dotenv()

RETRY_STATUS = {408, 409, 429, 500, 502, 503, 504, 529}


@dataclass
class Settings:
    provider: str = "anthropic"
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    auth: str = "x-api-key"  # or "bearer"; only used by the anthropic provider
    price_in: float | None = None  # USD per 1M input tokens, if known
    price_out: float | None = None
    timeout_s: float = 120.0
    max_tokens: int = 2048

    @classmethod
    def from_env(cls, prefix: str = "LLM_") -> "Settings":
        """Read settings; a different prefix (e.g. JUDGE_) lets the grader use another model."""
        def env(name: str, default: str = "") -> str:
            return os.getenv(prefix + name, os.getenv("LLM_" + name, default)).strip()

        def price(name: str) -> float | None:
            raw = env(name)
            return float(raw) if raw else None

        provider = env("PROVIDER", "anthropic")
        default_url = "https://api.anthropic.com" if provider == "anthropic" else "https://api.openai.com/v1"
        return cls(
            provider=provider,
            base_url=env("BASE_URL", default_url).rstrip("/"),
            api_key=env("API_KEY"),
            model=env("MODEL"),
            auth=env("AUTH", "x-api-key"),
            price_in=price("PRICE_IN_PER_M"),
            price_out=price("PRICE_OUT_PER_M"),
            max_tokens=int(env("MAX_TOKENS", "2048")),
            timeout_s=float(env("TIMEOUT_S", "120")),
        )

    def cost(self, tokens_in: int, tokens_out: int) -> float | None:
        if self.price_in is None or self.price_out is None:
            return None
        return (tokens_in * self.price_in + tokens_out * self.price_out) / 1_000_000


@dataclass
class Reply:
    text: str
    input_tokens: int = 0
    output_tokens: int = 0
    raw: dict = field(default_factory=dict, repr=False)


def _post(url: str, headers: dict, body: dict, timeout: float) -> dict:
    """POST with retries on rate limits and transient server errors."""
    for attempt in range(4):
        try:
            r = httpx.post(url, headers=headers, json=body, timeout=timeout)
        except (httpx.TimeoutException, httpx.TransportError):
            if attempt == 3:
                raise
        else:
            if r.status_code not in RETRY_STATUS or attempt == 3:
                if r.status_code >= 400:
                    raise RuntimeError(f"HTTP {r.status_code}: {r.text[:300]}")
                return r.json()
        time.sleep(2 ** attempt * 2)
    raise RuntimeError("unreachable")


def complete(s: Settings, system: str, prompt: str) -> Reply:
    """One user turn; returns the model's text and token usage."""
    if not s.api_key or not s.model:
        raise RuntimeError("Set LLM_API_KEY and LLM_MODEL (see .env.example)")
    if s.provider == "anthropic":
        data = _post(
            f"{s.base_url}/v1/messages",
            {
                # Anthropic itself uses x-api-key; some Messages-API gateways want a bearer token.
                **({"Authorization": f"Bearer {s.api_key}"} if s.auth == "bearer" else {"x-api-key": s.api_key}),
                "anthropic-version": "2023-06-01",
                "content-type": "application/json",
            },
            {"model": s.model, "max_tokens": s.max_tokens, "system": system,
             "messages": [{"role": "user", "content": prompt}], "temperature": 0},
            s.timeout_s,
        )
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
        usage = data.get("usage", {})
        return Reply(text, usage.get("input_tokens", 0), usage.get("output_tokens", 0), data)

    if s.provider == "openai":
        data = _post(
            f"{s.base_url}/chat/completions",
            {"Authorization": f"Bearer {s.api_key}", "content-type": "application/json"},
            {"model": s.model, "max_tokens": s.max_tokens, "temperature": 0,
             "messages": [{"role": "system", "content": system}, {"role": "user", "content": prompt}]},
            s.timeout_s,
        )
        choice = data["choices"][0]
        text = choice["message"].get("content") or ""
        if not text and choice.get("finish_reason") == "length":
            raise RuntimeError(f"output cut at max_tokens={s.max_tokens} before any answer; raise LLM_MAX_TOKENS")
        usage = data.get("usage", {})
        return Reply(text, usage.get("prompt_tokens", 0), usage.get("completion_tokens", 0), data)

    raise ValueError(f"unknown LLM_PROVIDER {s.provider!r}")
