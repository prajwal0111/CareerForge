"""Provider-independent LLM gateway with retry/backoff, quota vs 429 handling, and mock mode."""

from __future__ import annotations

import json
import random
import time
from dataclasses import dataclass

import httpx

from app.core.config import get_settings
from app.core.logging import get_logger
from app.services.ai.prompts import PROMPT_VERSION

logger = get_logger(__name__)


class AIProviderError(Exception):
    def __init__(self, code: str, message: str, retryable: bool = False):
        super().__init__(message)
        self.code = code
        self.message = message
        self.retryable = retryable


@dataclass
class AIResponse:
    text: str
    provider: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    latency_ms: float
    is_mock: bool = False
    prompt_version: str = PROMPT_VERSION


def _estimate_tokens(text: str) -> int:
    return max(1, len(text) // 4)


def _estimate_cost(provider: str, prompt_tokens: int, completion_tokens: int) -> float:
    if provider == "mock":
        return 0.0
    # Conservative approximate pricing per 1K tokens for budgeting telemetry only
    return round((prompt_tokens * 0.0005 + completion_tokens * 0.0015) / 1000.0, 6)


def estimate_cost_usd(provider: str, prompt_tokens: int, completion_tokens: int) -> float:
    return _estimate_cost(provider, prompt_tokens, completion_tokens)


class AIProvider:
    def __init__(self) -> None:
        self.settings = get_settings()

    @property
    def provider_name(self) -> str:
        return self.settings.ai_provider

    def _call_mock(self, feature: str, prompt: str) -> AIResponse:
        started = time.perf_counter()
        summary = (
            f"[Local Mock AI — not a live LLM response] "
            f"Automated guidance for '{feature}': focus on concrete, measurable examples, "
            f"prioritize core missing fundamentals first, and verify every claim before submitting."
        )
        elapsed_ms = (time.perf_counter() - started) * 1000.0
        return AIResponse(
            text=summary,
            provider="mock",
            model="careerforge-mock-v1",
            prompt_tokens=_estimate_tokens(prompt),
            completion_tokens=_estimate_tokens(summary),
            latency_ms=round(elapsed_ms, 2),
            is_mock=True,
        )

    def _call_openai(self, system: str, prompt: str, max_tokens: int) -> AIResponse:
        key = self.settings.openai_api_key
        if not key:
            raise AIProviderError("missing_api_key", "OPENAI_API_KEY is not configured.", retryable=False)
        model = self.settings.ai_model or "gpt-4o-mini"
        payload = {
            "model": model,
            "instructions": system,
            "input": prompt,
            "max_output_tokens": max_tokens,
            "store": False,
        }
        headers = {"Authorization": f"Bearer {key}", "Content-Type": "application/json"}
        started = time.perf_counter()
        with httpx.Client(timeout=self.settings.ai_timeout_seconds) as client:
            resp = client.post("https://api.openai.com/v1/responses", headers=headers, json=payload)
        elapsed_ms = (time.perf_counter() - started) * 1000.0

        if resp.status_code == 429:
            body_lower = resp.text.lower()
            if "insufficient_quota" in body_lower or "billing" in body_lower:
                raise AIProviderError("quota_exceeded", "AI provider quota or billing limit reached.", retryable=False)
            raise AIProviderError("rate_limited", "AI provider rate limit hit. Please retry shortly.", retryable=True)
        if resp.status_code in (401, 403):
            raise AIProviderError("auth_failed", "AI provider rejected credentials.", retryable=False)
        if resp.status_code >= 500:
            raise AIProviderError("provider_unavailable", "AI provider is temporarily unavailable.", retryable=True)
        if resp.status_code >= 400:
            raise AIProviderError("provider_bad_request", "AI provider rejected the request.", retryable=False)

        try:
            data = resp.json()
        except json.JSONDecodeError as exc:
            raise AIProviderError("invalid_response", "Invalid JSON returned by AI provider.", retryable=False) from exc

        text = (data.get("output_text") or "").strip()
        if not text:
            # Handle nested Responses API output array
            for item in data.get("output", []):
                if item.get("type") == "message":
                    for part in item.get("content", []):
                        if part.get("type") == "output_text" and part.get("text"):
                            text += part["text"]
            text = text.strip()
        if not text:
            raise AIProviderError("empty_response", "AI provider returned an empty response.", retryable=False)

        usage = data.get("usage") or {}
        return AIResponse(
            text=text,
            provider="openai",
            model=model,
            prompt_tokens=int(usage.get("input_tokens") or _estimate_tokens(system + prompt)),
            completion_tokens=int(usage.get("output_tokens") or _estimate_tokens(text)),
            latency_ms=round(elapsed_ms, 2),
        )

    def _call_gemini(self, system: str, prompt: str, max_tokens: int) -> AIResponse:
        key = self.settings.gemini_api_key
        if not key:
            raise AIProviderError("missing_api_key", "GEMINI_API_KEY is not configured.", retryable=False)
        model = self.settings.ai_model or "gemini-3.5-flash-lite"
        url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
        payload = {
            "system_instruction": {"parts": [{"text": system}]},
            "contents": [{"role": "user", "parts": [{"text": prompt}]}],
            "generationConfig": {"maxOutputTokens": max_tokens},
        }
        headers = {"x-goog-api-key": key, "Content-Type": "application/json"}
        started = time.perf_counter()
        with httpx.Client(timeout=self.settings.ai_timeout_seconds) as client:
            resp = client.post(url, headers=headers, json=payload)
        elapsed_ms = (time.perf_counter() - started) * 1000.0

        if resp.status_code == 429:
            body_lower = resp.text.lower()
            if "billing" in body_lower or "quota exceeded" in body_lower:
                raise AIProviderError("quota_exceeded", "AI provider quota or billing limit reached.", retryable=False)
            raise AIProviderError("rate_limited", "AI provider rate limit hit.", retryable=True)
        if resp.status_code >= 500:
            raise AIProviderError("provider_unavailable", "AI provider temporarily unavailable.", retryable=True)
        if resp.status_code >= 400:
            raise AIProviderError("provider_error", "AI provider returned an error.", retryable=False)

        data = resp.json()
        candidates = data.get("candidates") or []
        parts = candidates[0].get("content", {}).get("parts", []) if candidates else []
        text = "".join(p.get("text", "") for p in parts).strip()
        if not text:
            raise AIProviderError("empty_response", "AI provider returned an empty response.", retryable=False)

        meta = data.get("usageMetadata") or {}
        return AIResponse(
            text=text,
            provider="gemini",
            model=model,
            prompt_tokens=int(meta.get("promptTokenCount") or _estimate_tokens(system + prompt)),
            completion_tokens=int(meta.get("candidatesTokenCount") or _estimate_tokens(text)),
            latency_ms=round(elapsed_ms, 2),
        )

    def generate(self, feature: str, system: str, prompt: str, max_tokens: int = 600) -> AIResponse:
        provider = self.settings.ai_provider
        if provider == "mock":
            return self._call_mock(feature, prompt)

        last_exc: AIProviderError | None = None
        for attempt in range(self.settings.ai_max_retries + 1):
            try:
                if provider == "openai":
                    return self._call_openai(system, prompt, max_tokens)
                if provider == "gemini":
                    return self._call_gemini(system, prompt, max_tokens)
                raise AIProviderError("unsupported_provider", f"Unsupported provider: {provider}", retryable=False)
            except AIProviderError as exc:
                last_exc = exc
                if not exc.retryable or attempt >= self.settings.ai_max_retries:
                    raise
                sleep_s = (0.5 * (2**attempt)) + random.uniform(0.05, 0.25)
                time.sleep(sleep_s)
            except (httpx.TimeoutException, httpx.NetworkError) as exc:
                last_exc = AIProviderError("network_error", "Unable to reach AI provider.", retryable=True)
                if attempt >= self.settings.ai_max_retries:
                    raise last_exc from exc
                time.sleep(0.5 * (2**attempt))
        raise last_exc or AIProviderError("unknown", "AI request failed.")
