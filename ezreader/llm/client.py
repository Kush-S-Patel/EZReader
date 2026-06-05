"""LLM client abstraction.

Two providers are supported:

* ``openai`` -- any OpenAI-compatible Chat Completions endpoint. Used for the
  real GPT-5 calls described in the architecture.
* ``mock``   -- a fully offline provider. It returns deterministic, structurally
  valid responses so the entire pipeline can be exercised without API keys or
  network access. Agents also carry their own local fallbacks for mock mode, so
  this client is mostly a thin shim there.

Agents inspect ``client.provider`` to decide whether to call out to a model or
run their deterministic offline path.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass
from typing import Optional


@dataclass
class LLMResponse:
    text: str
    raw: Optional[object] = None

    def json(self) -> object:
        """Parse the response as JSON, tolerating ```json fences."""
        return _loads_lenient(self.text)


def _loads_lenient(text: str) -> object:
    text = (text or "").strip()
    if text.startswith("```"):
        # strip a leading fence like ```json ... ```
        lines = text.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip().startswith("```"):
            lines = lines[:-1]
        text = "\n".join(lines).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # last resort: find the outermost {...} or [...]
        start = min(
            (i for i in (text.find("{"), text.find("[")) if i != -1),
            default=-1,
        )
        if start != -1:
            for end in range(len(text), start, -1):
                snippet = text[start:end]
                try:
                    return json.loads(snippet)
                except json.JSONDecodeError:
                    continue
        raise


class LLMClient:
    """Provider-agnostic chat client."""

    def __init__(self, provider: str = "mock", api_key: str | None = None,
                 base_url: str | None = None, max_retries: int = 3):
        self.provider = provider
        self.max_retries = max_retries
        self._client = None
        if provider == "openai":
            from openai import OpenAI  # imported lazily

            self._client = OpenAI(api_key=api_key, base_url=base_url)

    @property
    def is_mock(self) -> bool:
        return self.provider == "mock"

    def complete(self, system: str, user: str, *, model: str,
                 temperature: float = 0.2, json_mode: bool = False,
                 reasoning_effort: str | None = None,
                 max_tokens: int | None = None) -> LLMResponse:
        if self.provider == "mock":
            return LLMResponse(text=_mock_complete(system, user, json_mode))

        last_err: Exception | None = None
        for attempt in range(self.max_retries):
            try:
                # GPT-5 only supports the default temperature (1), so we do not
                # send the parameter. The per-agent `temperature` value is kept
                # in the signature for config/documentation and other backends.
                kwargs: dict = {
                    "model": model,
                    "messages": [
                        {"role": "system", "content": system},
                        {"role": "user", "content": user},
                    ],
                }
                if json_mode:
                    kwargs["response_format"] = {"type": "json_object"}
                # reasoning_effort drastically affects cost on GPT-5 (hidden
                # reasoning tokens are billed as output). "minimal"/"low" make
                # extraction and translation far cheaper.
                if reasoning_effort:
                    kwargs["reasoning_effort"] = reasoning_effort
                if max_tokens:
                    kwargs["max_completion_tokens"] = max_tokens
                resp = self._client.chat.completions.create(**kwargs)
                return LLMResponse(text=resp.choices[0].message.content or "", raw=resp)
            except Exception as e:  # network / rate-limit / transient
                last_err = e
                time.sleep(min(2 ** attempt, 8))
        raise RuntimeError(f"LLM call failed after {self.max_retries} retries: {last_err}")


def _mock_complete(system: str, user: str, json_mode: bool) -> str:
    """Minimal deterministic stand-in.

    Agents in mock mode generally bypass the client entirely and use their own
    local logic, so this only needs to be safe and structurally valid.
    """
    if json_mode:
        return "{}"
    return "[mock] " + (user[:120].replace("\n", " "))


def build_client(settings) -> LLMClient:
    import os

    return LLMClient(
        provider=settings.provider,
        api_key=os.getenv("OPENAI_API_KEY"),
        base_url=os.getenv("OPENAI_BASE_URL"),
        max_retries=settings.max_retries,
    )
