"""http client adapter so the agent can call deployed fastapi tools."""

from __future__ import annotations

from typing import Any, Literal

import httpx

from irish_agent.schemas import ResourceSnapshot


class HttpFieldworkClient:
    """calls the local fastapi /api/tools/* endpoints with the same interface as FieldworkToolkit."""

    def __init__(self, base_url: str, client: httpx.Client | None = None):
        self.base_url = base_url.rstrip("/")
        # allow injecting an in-memory httpx client in tests
        self._client = client or httpx.Client(base_url=self.base_url, timeout=60.0)

    def _get(self, path: str, params: dict[str, Any] | None = None) -> Any:
        resp = self._client.get(path, params=params)
        resp.raise_for_status()
        return resp.json()

    def _post(self, path: str, payload: dict[str, Any]) -> Any:
        resp = self._client.post(path, json=payload)
        resp.raise_for_status()
        return resp.json()

    def search_unlabelled_corpus(
        self,
        *,
        pattern: str,
        side: Literal["prefix", "suffix"] = "prefix",
        replacement: str | None = None,
        right_context_regex: str | None = None,
        prev_word: str | None = None,
        min_stem_len: int = 2,
        limit: int = 20,
    ) -> dict[str, Any]:
        return self._post(
            "/api/tools/search_corpus",
            {
                "pattern": pattern,
                "side": side,
                "replacement": replacement,
                "right_context_regex": right_context_regex,
                "prev_word": prev_word,
                "min_stem_len": min_stem_len,
                "limit": limit,
            },
        )

    def save_or_revise_rule(
        self,
        *,
        kind: Literal["prefix", "suffix"],
        old: str,
        new: str,
        rationale: str = "",
        right_context_regex: str | None = None,
        left_context_regex: str | None = None,
        prev_words: list[str] | None = None,
        min_stem_len: int = 2,
        require_corpus_attestation: bool = False,
        priority: int = 50,
        supersede_id: str | None = None,
        produced_by: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        return self._post(
            "/api/tools/save_rule",
            {
                "kind": kind,
                "old": old,
                "new": new,
                "rationale": rationale,
                "right_context_regex": right_context_regex,
                "left_context_regex": left_context_regex,
                "prev_words": prev_words,
                "min_stem_len": min_stem_len,
                "require_corpus_attestation": require_corpus_attestation,
                "priority": priority,
                "supersede_id": supersede_id,
            },
        )

    def mine_residual_patterns(
        self,
        *,
        kind: Literal["prefix", "suffix"] = "prefix",
        top_k: int = 12,
        use_active_rules: bool = True,
    ) -> dict[str, Any]:
        return self._post(
            "/api/tools/mine_patterns",
            {"kind": kind, "top_k": top_k, "use_active_rules": use_active_rules},
        )

    def mine_unlabelled_prefix_candidates(self, *, top_k: int = 8) -> list[dict[str, Any]]:
        return self._get("/api/tools/mine_unlabelled_prefixes", params={"top_k": top_k})

    def fetch_resource(self) -> ResourceSnapshot:
        data = self._get("/api/tools/resource_snapshot")
        return ResourceSnapshot.model_validate(data)
