"""Tests for the 3-stage MorphologyFieldworkAgent loop, self-correction, and persistence."""

from __future__ import annotations

import json
from pathlib import Path

from irish_agent.agent import AgentConfig, MorphologyFieldworkAgent
from irish_agent.data import REPO_ROOT, DatasetBundle
from irish_agent.providers import AlwaysAcceptProvider, LLMResponse
from irish_agent.schemas import ResourceSnapshot
from irish_agent.store import ResourceStore
from irish_agent.tools import FieldworkToolkit


class MockFieldworkProvider:
    """Deterministic mock LLM provider that proposes good rules and rejects irregulars."""

    def __init__(self):
        self.model = "mock-fieldwork"

    def chat(self, messages, *, json_mode=True, tools=None, num_predict=None) -> LLMResponse:
        user_data = json.loads(messages[1]["content"])
        cand = user_data["candidate"]
        kind = user_data["kind"]
        old, new = cand["old"], cand["new"]

        if old == "dao":
            decision = {"action": "reject", "rationale": "Suppletive single-word irregular."}
        else:
            decision = {
                "action": "propose",
                "old": old,
                "new": new,
                "vowel_only": (kind == "prefix" and old == "h"),
                "require_corpus_attestation": (kind == "suffix" or old == "h"),
                "min_stem_len": 2 if kind == "prefix" else 3,
                "priority": 90 if old in ("t-", "n-", "h") else (85 if len(old) >= 3 and kind == "prefix" else 70 if kind == "prefix" else 40),
                "rationale": f"Productive {kind} pattern.",
            }
        content = json.dumps(decision, ensure_ascii=False)
        return LLMResponse(
            content=content,
            parsed_json=decision,
            tool_calls=[],
            latency_seconds=0.01,
            input_tokens=120,
            output_tokens=30,
            estimated_cost_usd=0.0,
            cache_hit=False,
            raw_model=self.model,
        )


def test_three_stage_agent_runs_all_stages_and_persists(tmp_path: Path):
    bundle = DatasetBundle()
    store = ResourceStore(tmp_path / "agent_test")
    toolkit = FieldworkToolkit(bundle, store)

    cfg = AgentConfig(max_candidates_per_stage=3, allow_corpus_search=True, use_persistence=True)
    agent = MorphologyFieldworkAgent(MockFieldworkProvider(), toolkit, store, cfg, run_id="unit_agent")
    summary = agent.run()

    assert summary["stop_reason"] == "completed_all_stages"
    assert summary["active_rules_count"] >= 5
    assert summary["invalid_calls"] == 0
    assert len(store.read_traces()) >= 10
    assert store.load_checkpoint() is not None


def test_always_accept_control_finds_the_same_rewrites_as_qwen3(tmp_path: Path):
    store = ResourceStore(tmp_path / "control")
    toolkit = FieldworkToolkit(DatasetBundle(), store)
    MorphologyFieldworkAgent(AlwaysAcceptProvider(), toolkit, store, run_id="control").run()

    snapshot = REPO_ROOT / "examples" / "agent_qwen3" / "resource.json"
    qwen3 = ResourceSnapshot.model_validate_json(snapshot.read_text(encoding="utf-8"))

    def rewrites(resource: ResourceSnapshot) -> set[tuple[str, str, str]]:
        return {(r.kind, r.old, r.new) for r in resource.active_rules()}

    assert rewrites(store.resource) == rewrites(qwen3)
