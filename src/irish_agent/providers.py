"""Unified LLM provider adapter (local Ollama + OpenAI GPT-5) with caching and cost ledger."""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
import json
import os
from pathlib import Path
import time
from typing import Any

import httpx


@dataclass
class LLMResponse:
    content: str
    parsed_json: dict[str, Any] | None
    tool_calls: list[dict[str, Any]]
    latency_seconds: float
    input_tokens: int | None
    output_tokens: int | None
    estimated_cost_usd: float
    cache_hit: bool
    raw_model: str


class DiskCache:
    """Content-addressed JSON response cache for reproducible replays."""

    def __init__(self, cache_dir: Path | None):
        self.cache_dir = cache_dir
        if self.cache_dir is not None:
            self.cache_dir.mkdir(parents=True, exist_ok=True)

    def _key_path(self, key_payload: dict[str, Any]) -> Path | None:
        if self.cache_dir is None:
            return None
        digest = hashlib.sha256(
            json.dumps(key_payload, sort_keys=True, ensure_ascii=False).encode("utf-8")
        ).hexdigest()
        return self.cache_dir / f"{digest}.json"

    def get(self, key_payload: dict[str, Any]) -> dict[str, Any] | None:
        path = self._key_path(key_payload)
        if path is not None and path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
        return None

    def put(self, key_payload: dict[str, Any], value: dict[str, Any]) -> None:
        path = self._key_path(key_payload)
        if path is not None:
            path.write_text(json.dumps(value, ensure_ascii=False, indent=2), encoding="utf-8")


def _try_parse_json(text: str) -> dict[str, Any] | None:
    text = text.strip()
    if not text:
        return None
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except ValueError:
        pass
    # Fallback: extract first {...} block
    start = text.find("{")
    end = text.rfind("}")
    if start != -1 and end > start:
        try:
            obj = json.loads(text[start : end + 1])
            return obj if isinstance(obj, dict) else None
        except ValueError:
            return None
    return None


class OllamaProvider:
    """Local Ollama adapter supporting both JSON chat completion and tool calling."""

    def __init__(
        self,
        model: str = "qwen3:8b",
        *,
        base_url: str = "http://127.0.0.1:11434",
        temperature: float = 0.0,
        seed: int = 7,
        num_ctx: int = 4096,
        num_predict: int = 256,
        think: bool = False,
        timeout: float = 180.0,
        cache_dir: Path | None = None,
    ):
        self.model = model
        self.base_url = base_url.rstrip("/")
        self.temperature = temperature
        self.seed = seed
        self.num_ctx = num_ctx
        self.num_predict = num_predict
        self.think = think
        self.timeout = timeout
        self.cache = DiskCache(cache_dir)

    def model_metadata(self) -> dict[str, Any]:
        with httpx.Client(timeout=15.0) as client:
            resp = client.get(f"{self.base_url}/api/tags")
            resp.raise_for_status()
            for item in resp.json().get("models", []):
                if item.get("name") == self.model:
                    return item
        return {"name": self.model, "status": "not_found_in_tags"}

    def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        json_mode: bool = True,
        tools: list[dict[str, Any]] | None = None,
        num_predict: int | None = None,
    ) -> LLMResponse:
        body: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": self.temperature,
                "seed": self.seed,
                "num_ctx": self.num_ctx,
                "num_predict": num_predict or self.num_predict,
            },
        }
        # Qwen3 models support explicit `think` toggle in Ollama >= 0.9
        if self.model.startswith("qwen3"):
            body["think"] = self.think
        if json_mode and not tools:
            body["format"] = "json"
        if tools:
            body["tools"] = tools

        cache_key = {"provider": "ollama", "body": body}
        cached = self.cache.get(cache_key)
        if cached is not None:
            return LLMResponse(
                content=cached["content"],
                parsed_json=_try_parse_json(cached["content"]),
                tool_calls=cached.get("tool_calls", []),
                latency_seconds=0.0,
                input_tokens=cached.get("input_tokens"),
                output_tokens=cached.get("output_tokens"),
                estimated_cost_usd=0.0,
                cache_hit=True,
                raw_model=self.model,
            )

        start = time.monotonic()
        with httpx.Client(timeout=self.timeout) as client:
            resp = client.post(f"{self.base_url}/api/chat", json=body)
            resp.raise_for_status()
            data = resp.json()
        elapsed = time.monotonic() - start

        msg = data.get("message", {})
        content = msg.get("content", "") or ""
        tool_calls = msg.get("tool_calls", []) or []
        in_tok = data.get("prompt_eval_count")
        out_tok = data.get("eval_count")

        self.cache.put(
            cache_key,
            {
                "content": content,
                "tool_calls": tool_calls,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
            },
        )
        return LLMResponse(
            content=content,
            parsed_json=_try_parse_json(content),
            tool_calls=tool_calls,
            latency_seconds=round(elapsed, 4),
            input_tokens=in_tok,
            output_tokens=out_tok,
            estimated_cost_usd=0.0,
            cache_hit=False,
            raw_model=self.model,
        )


class AlwaysAcceptProvider:
    """No-LLM control: proposes every mined candidate unchanged and never judges it.

    Rule flags are left to the agent's defaults. If the validator rejects a proposal, the
    control gives up on that candidate, because it has no way to revise it.
    """

    model = "always_accept"

    def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        json_mode: bool = True,
        tools: list[dict[str, Any]] | None = None,
        num_predict: int | None = None,
    ) -> LLMResponse:
        candidate = json.loads(messages[1]["content"])["candidate"]
        if len(messages) > 2:  # validator feedback is present, so this is a retry
            decision = {"action": "reject", "rationale": "Control does not revise rules."}
        else:
            decision = {
                "action": "propose",
                "old": candidate["old"],
                "new": candidate["new"],
                "rationale": "Accepted without judgement (no-LLM control).",
            }
        return LLMResponse(
            content=json.dumps(decision, ensure_ascii=False),
            parsed_json=decision,
            tool_calls=[],
            latency_seconds=0.0,
            input_tokens=0,
            output_tokens=0,
            estimated_cost_usd=0.0,
            cache_hit=False,
            raw_model=self.model,
        )


def _load_dotenv() -> None:
    # load local .env file from repo root if present
    env_path = Path(__file__).resolve().parents[2] / ".env"
    if not env_path.is_file():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        key = key.strip()
        val = val.strip()
        if len(val) >= 2 and val[0] == val[-1] and val[0] in ("'", '"'):
            val = val[1:-1]
        if key:
            os.environ.setdefault(key, val)


class OpenAIProvider:
    """Budget-capped OpenAI adapter for the required GPT-5 baseline."""

    # conservative fallback per-1m token pricing table
    DEFAULT_PRICING = {
        "gpt-5.4": (2.50, 15.00),
        "gpt-5.4-mini": (0.75, 4.50),
        "gpt-5.2": (1.75, 14.00),
        "gpt-5": (1.25, 10.00),
        "gpt-5-mini": (0.25, 2.00),
        "gpt-5-nano": (0.05, 0.40),
    }

    def __init__(
        self,
        model: str = "gpt-5.4",
        *,
        api_key: str | None = None,
        max_budget_usd: float = 2.0,
        temperature: float | None = None,
        reasoning_effort: str | None = "none",
        max_completion_tokens: int = 256,
        pricing_per_1m: tuple[float, float] | None = None,
        cache_dir: Path | None = None,
    ):
        from openai import OpenAI

        _load_dotenv()
        key = api_key or os.environ.get("OPENAI_API_KEY")
        if not key:
            raise RuntimeError("OPENAI_API_KEY is not set.")
        self.client = OpenAI(api_key=key)
        self.model = model
        self.max_budget_usd = max_budget_usd
        self.spent_usd = 0.0
        self.temperature = temperature
        self.reasoning_effort = reasoning_effort
        self.max_completion_tokens = max_completion_tokens
        self.pricing = pricing_per_1m or self.DEFAULT_PRICING.get(model, (5.0, 20.0))
        self.cache = DiskCache(cache_dir)

    def _estimate_cost(self, in_tok: int, out_tok: int) -> float:
        in_price, out_price = self.pricing
        return (in_tok / 1_000_000.0) * in_price + (out_tok / 1_000_000.0) * out_price

    def chat(
        self,
        messages: list[dict[str, Any]],
        *,
        json_mode: bool = True,
        tools: list[dict[str, Any]] | None = None,
        num_predict: int | None = None,
    ) -> LLMResponse:
        # keep enough completion budget for reasoning plus json
        kwargs: dict[str, Any] = {
            "model": self.model,
            "messages": messages,
            "max_completion_tokens": max(256, num_predict or self.max_completion_tokens),
        }
        if self.temperature is not None:
            kwargs["temperature"] = self.temperature
        if self.reasoning_effort is not None and self.model.startswith("gpt-5"):
            kwargs["reasoning_effort"] = self.reasoning_effort
        if json_mode and not tools:
            kwargs["response_format"] = {"type": "json_object"}
        if tools:
            kwargs["tools"] = tools

        cache_key = {"provider": "openai", "kwargs": kwargs}
        cached = self.cache.get(cache_key)
        if cached is not None:
            return LLMResponse(
                content=cached["content"],
                parsed_json=_try_parse_json(cached["content"]),
                tool_calls=cached.get("tool_calls", []),
                latency_seconds=0.0,
                input_tokens=cached.get("input_tokens"),
                output_tokens=cached.get("output_tokens"),
                estimated_cost_usd=0.0,
                cache_hit=True,
                raw_model=cached.get("raw_model", self.model),
            )

        if self.spent_usd >= self.max_budget_usd:
            raise RuntimeError(
                f"OpenAI budget ceiling reached (${self.spent_usd:.4f} >= ${self.max_budget_usd:.4f})."
            )

        start = time.monotonic()
        resp = self.client.chat.completions.create(**kwargs)
        elapsed = time.monotonic() - start

        choice = resp.choices[0].message
        content = choice.content or ""
        tool_calls = [tc.model_dump() for tc in (choice.tool_calls or [])]
        in_tok = resp.usage.prompt_tokens if resp.usage else 0
        out_tok = resp.usage.completion_tokens if resp.usage else 0
        cost = self._estimate_cost(in_tok, out_tok)
        self.spent_usd += cost

        self.cache.put(
            cache_key,
            {
                "content": content,
                "tool_calls": tool_calls,
                "input_tokens": in_tok,
                "output_tokens": out_tok,
                "raw_model": resp.model,
            },
        )
        return LLMResponse(
            content=content,
            parsed_json=_try_parse_json(content),
            tool_calls=tool_calls,
            latency_seconds=round(elapsed, 4),
            input_tokens=in_tok,
            output_tokens=out_tok,
            estimated_cost_usd=round(cost, 6),
            cache_hit=False,
            raw_model=resp.model,
        )
