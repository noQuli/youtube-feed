from __future__ import annotations

import abc
import json
from typing import Any

import requests

from .types import ClassificationResult, Label, VideoCandidate


SYSTEM_PROMPT = (
    "You classify YouTube recommendations. "
    "Return only one label: TRASH or GOLD. "
    "TRASH = clickbait, low-signal entertainment, outrage-bait, gossip, low educational value. "
    "GOLD = high-signal science, engineering, programming, math, systems, deep educational content."
)


def _normalize_label(raw: str) -> Label:
    upper = raw.strip().upper()
    if "GOLD" in upper:
        return "GOLD"
    return "TRASH"


class BaseClassifier(abc.ABC):
    @abc.abstractmethod
    def classify(self, video: VideoCandidate) -> ClassificationResult:
        raise NotImplementedError


class OllamaClassifier(BaseClassifier):
    def __init__(self, base_url: str, model: str, timeout_seconds: int = 60) -> None:
        self._base_url = base_url.rstrip("/")
        self._model = model
        self._timeout_seconds = timeout_seconds

    def classify(self, video: VideoCandidate) -> ClassificationResult:
        payload = {
            "model": self._model,
            "prompt": (
                f"{SYSTEM_PROMPT}\n\n"
                f"Title: {video.title}\n"
                f"Channel: {video.channel}\n"
                f"URL: {video.url}\n\n"
                'Respond with JSON: {"label":"TRASH|GOLD","rationale":"..."}'
            ),
            "stream": False,
            "format": "json",
        }

        response = requests.post(
            f"{self._base_url}/api/generate",
            json=payload,
            timeout=self._timeout_seconds,
        )
        response.raise_for_status()

        data: dict[str, Any] = response.json()
        text = str(data.get("response", "")).strip()

        label: Label = "TRASH"
        rationale = ""

        try:
            parsed = json.loads(text)
            label = _normalize_label(str(parsed.get("label", "TRASH")))
            rationale = str(parsed.get("rationale", ""))
        except json.JSONDecodeError:
            label = _normalize_label(text)
            rationale = "fallback parse"

        return ClassificationResult(label=label, rationale=rationale)


class OpenAIClassifier(BaseClassifier):
    def __init__(self, api_key: str, model: str, base_url: str, timeout_seconds: int = 60) -> None:
        if not api_key:
            raise ValueError("OPENAI_API_KEY is required for openai provider")
        self._api_key = api_key
        self._model = model
        self._timeout_seconds = timeout_seconds
        self.base_url = base_url

    def classify(self, video: VideoCandidate) -> ClassificationResult:
        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": SYSTEM_PROMPT},
                {
                    "role": "user",
                    "content": (
                        "Classify this candidate and return JSON only: "
                        '{"label":"TRASH|GOLD","rationale":"..."}\n\n'
                        f"Title: {video.title}\n"
                        f"Channel: {video.channel}\n"
                        f"URL: {video.url}"
                    ),
                },
            ],
            "response_format": {"type": "json_object"},
            "temperature": 0,
        }

        response = requests.post(
            f"{self.base_url}/chat/completions",
            headers={
                "Authorization": f"Bearer {self._api_key}",
                "Content-Type": "application/json",
            },
            json=payload,
            timeout=self._timeout_seconds,
        )
        response.raise_for_status()

        data: dict[str, Any] = response.json()
        content = (
            data.get("choices", [{}])[0]
            .get("message", {})
            .get("content", '{"label":"TRASH","rationale":"empty"}')
        )

        try:
            parsed = json.loads(content)
        except (json.JSONDecodeError, TypeError):
            return ClassificationResult(
                label=_normalize_label(str(content)),
                rationale="fallback parse",
            )

        label = _normalize_label(str(parsed.get("label", "TRASH")))
        rationale = str(parsed.get("rationale", ""))
        return ClassificationResult(label=label, rationale=rationale)
    
