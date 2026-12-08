"""Optional LLM layer (SRS FR-47, NFR-16; SDD D21). Off unless a caller passes a client.

Only free open-weight models are used (Lighton, December 7, 2026): the client speaks the OpenAI-style
``/v1/chat/completions`` protocol, which Ollama, vLLM and the llama.cpp server all offer, so a model
running on the laptop (Ollama) or on a free Kaggle GPU (vLLM) can be used. No paid API, no key needed.
The web service never creates a client: the deployed tool is rule-based only.

Usage: ``etdcheck check thesis.pdf --llm http://localhost:11434#qwen3:8b`` (URL, then ``#``, then model).
"""

from __future__ import annotations

import json
import re
import urllib.request
from dataclasses import dataclass, field

DEFAULT_MODEL = "qwen3:8b"  # Qwen3-8B, Apache-2.0; Llama 3.1 8B is the comparison model for the paper


@dataclass
class LLMClient:
    base_url: str
    model: str = DEFAULT_MODEL
    timeout: float = 120.0
    calls: list[dict] = field(default_factory=list)  # prompts and answers, kept for the report (reproducibility)

    @classmethod
    def from_spec(cls, spec: str) -> LLMClient:
        url, _, model = spec.partition("#")
        if not url.startswith(("http://", "https://")):
            raise ValueError("--llm takes URL#model, e.g. http://localhost:11434#qwen3:8b")
        return cls(base_url=url.rstrip("/"), model=model or DEFAULT_MODEL)

    def _post(self, payload: dict) -> dict:  # separated so tests can replace it with recorded answers
        req = urllib.request.Request(
            f"{self.base_url}/v1/chat/completions",
            data=json.dumps(payload).encode(),
            headers={"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:  # noqa: S310 (URL given by the operator)
            return json.loads(resp.read())

    def ask_json(self, system: str, user: str) -> dict:
        """One deterministic call (temperature 0); the answer must be a JSON object."""
        payload = {
            "model": self.model,
            "temperature": 0,
            "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        }
        raw = self._post(payload)
        text = raw["choices"][0]["message"]["content"]
        text = re.sub(r"<think>.*?</think>", "", text, flags=re.DOTALL)  # reasoning models (Qwen3) think first
        m = re.search(r"\{.*\}", text, re.DOTALL)
        answer = json.loads(m.group(0)) if m else {}
        self.calls.append({"model": self.model, "user": user[:2000], "answer": answer})
        return answer
