"""LLM client for AI-powered sustainability insights.

Supports Anthropic Claude API (primary) and OpenAI (secondary).
Uses httpx directly — no SDK dependency required.

Falls back gracefully when no API key is configured.
"""

from __future__ import annotations

import os
from dataclasses import dataclass
from typing import TYPE_CHECKING

import httpx

if TYPE_CHECKING:
    from carbonshift.core.models import ScanResult

ANTHROPIC_API_URL = "https://api.anthropic.com/v1/messages"
OPENAI_API_URL = "https://api.openai.com/v1/chat/completions"


@dataclass
class LLMClient:
    """Client for LLM-powered sustainability insights.

    Usage:
        client = LLMClient()
        if client.is_configured:
            text = client.generate_insights(scan_result, context)
    """

    anthropic_api_key: str = ""
    openai_api_key: str = ""

    def __post_init__(self) -> None:
        if not self.anthropic_api_key:
            self.anthropic_api_key = os.environ.get("ANTHROPIC_API_KEY", "")
        if not self.openai_api_key:
            self.openai_api_key = os.environ.get("OPENAI_API_KEY", "")

    @property
    def is_configured(self) -> bool:
        """Whether at least one LLM API key is available."""
        return bool(self.anthropic_api_key or self.openai_api_key)

    def generate_insights(self, scan_result: ScanResult, context: dict[str, object]) -> str:
        """Generate sustainability insights from scan results.

        Tries Anthropic Claude first, then falls back to OpenAI.
        Returns the generated text, or an error message on failure.
        """
        prompt = _build_prompt(context)

        if self.anthropic_api_key:
            result = self._try_anthropic(prompt)
            if result is not None:
                return result

        if self.openai_api_key:
            result = self._try_openai(prompt)
            if result is not None:
                return result

        return "Unable to generate insights — API call failed."

    def _try_anthropic(self, prompt: str) -> str | None:
        """Call Anthropic Claude API."""
        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(
                    ANTHROPIC_API_URL,
                    headers={
                        "x-api-key": self.anthropic_api_key,
                        "anthropic-version": "2023-06-01",
                        "content-type": "application/json",
                    },
                    json={
                        "model": "claude-sonnet-4-20250514",
                        "max_tokens": 1024,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError, KeyError):
            return None

        content = data.get("content", [])
        if content and isinstance(content, list):
            return str(content[0].get("text", ""))
        return None

    def _try_openai(self, prompt: str) -> str | None:
        """Call OpenAI API."""
        try:
            with httpx.Client(timeout=60.0) as client:
                resp = client.post(
                    OPENAI_API_URL,
                    headers={
                        "Authorization": f"Bearer {self.openai_api_key}",
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "gpt-4o-mini",
                        "max_tokens": 1024,
                        "messages": [{"role": "user", "content": prompt}],
                    },
                )
                resp.raise_for_status()
                data = resp.json()
        except (httpx.HTTPError, ValueError, KeyError):
            return None

        choices = data.get("choices", [])
        if choices:
            return str(choices[0].get("message", {}).get("content", ""))
        return None


def _build_prompt(context: dict[str, object]) -> str:
    """Build the LLM prompt from scan context."""
    return f"""You are a cloud sustainability consultant. Analyze the following cloud \
infrastructure carbon footprint data and provide actionable recommendations.

## Infrastructure Summary
- Total carbon: {context.get("total_carbon_kg", 0):.2f} kg CO2e/month
- Total energy: {context.get("total_kwh", 0):.2f} kWh/month
- Total estimated cost: ${context.get("total_cost", 0):.2f}/month
- Resource count: {context.get("resource_count", 0)}
- Cloud provider(s): {context.get("providers", "unknown")}

## Resource Breakdown
{context.get("resource_summary", "No resource details available.")}

## Top Emitters
{context.get("top_emitters", "No emitter data available.")}

## Instructions
Provide exactly 3 specific, actionable optimization recommendations. For each:
1. What to change (specific resource and action)
2. Estimated carbon savings (percentage or absolute)
3. Cost impact (savings or additional cost)

Also briefly mention:
- Compliance context (EU CSRD, SBTi relevance)
- Quick wins vs. longer-term optimizations

Keep the response concise and practical. Use markdown formatting."""
