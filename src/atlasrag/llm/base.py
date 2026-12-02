from __future__ import annotations

from typing import Protocol

import httpx


class LLMError(Exception):
    pass


class LLM(Protocol):
    name: str
    external: bool  # True => data leaves the deployment

    def generate(self, system: str, user: str) -> str: ...


class OllamaLLM:
    """Local Ollama. UNVERIFIED in build env (no Ollama available)."""

    external = False

    def __init__(self, url: str, model: str) -> None:
        self.url, self.name = url.rstrip("/"), model

    def generate(self, system: str, user: str) -> str:
        try:
            r = httpx.post(f"{self.url}/api/chat", timeout=180, json={
                "model": self.name, "stream": False, "options": {"temperature": 0},
                "messages": [{"role": "system", "content": system},
                             {"role": "user", "content": user}]})
            r.raise_for_status()
            return str(r.json()["message"]["content"])
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise LLMError(f"ollama failed: {exc}") from exc


class OpenAICompatLLM:
    """OpenAI-compatible chat API. EXTERNAL: only constructed when allow_external_llm is True."""

    external = True

    def __init__(self, base_url: str, api_key: str, model: str) -> None:
        self.base_url, self.key, self.name = base_url.rstrip("/"), api_key, model

    def generate(self, system: str, user: str) -> str:
        try:
            r = httpx.post(f"{self.base_url}/chat/completions", timeout=120,
                           headers={"Authorization": f"Bearer {self.key}"},
                           json={"model": self.name, "temperature": 0, "messages": [
                               {"role": "system", "content": system},
                               {"role": "user", "content": user}]})
            r.raise_for_status()
            return str(r.json()["choices"][0]["message"]["content"])
        except (httpx.HTTPError, KeyError, ValueError) as exc:
            raise LLMError(f"openai-compatible call failed: {exc}") from exc


class ExtractiveLLM:
    """No-LLM fallback: returns the most query-relevant sentence(s) from the numbered sources,
    with their [n] markers. It cannot reason or compute; it just quotes. Offline/test use."""

    name = "extractive-fallback"
    external = False

    def generate(self, system: str, user: str) -> str:
        import re

        from ..embeddings.base import tokenize

        q = user.split("QUESTION:")[-1]
        qt = set(tokenize(q))
        best: tuple[float, str, str] = (0.0, "", "")
        for m in re.finditer(r"\[(\d+)\]\s*(.*?)(?=\n\[\d+\]|\nQUESTION:|\Z)", user, flags=re.S):
            n, body = m.group(1), m.group(2)
            for sent in re.split(r"(?<=[.;])\s+|\n+", body):
                s = sent.strip()
                if len(s) < 25:
                    continue
                st = set(tokenize(s))
                score = len(qt & st) / (len(qt) or 1)
                if score > best[0]:
                    best = (score, s[:400], n)
        if best[0] < 0.25:
            return "I couldn't verify this information from the available documents."
        return f"{best[1]} [{best[2]}]"


def get_llm(provider: str, *, ollama_url: str, ollama_model: str, allow_external: bool,
            openai_key: str | None, openai_base: str, openai_model: str) -> LLM:
    if provider == "extractive":
        return ExtractiveLLM()
    if provider == "ollama":
        return OllamaLLM(ollama_url, ollama_model)
    if provider == "openai":
        if not allow_external:
            raise LLMError("external LLM disabled: set ATLAS_ALLOW_EXTERNAL_LLM=true to opt in")
        if not openai_key:
            raise LLMError("ATLAS_OPENAI_API_KEY missing")
        return OpenAICompatLLM(openai_base, openai_key, openai_model)
    raise LLMError(f"unknown llm provider {provider}")
