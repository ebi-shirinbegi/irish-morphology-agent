"""Tests for the FastAPI tool/UI server and MCP server (in-memory, zero network required)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

import httpx
from fastapi.testclient import TestClient

from irish_agent.agent import AgentConfig, MorphologyFieldworkAgent
from irish_agent.api_server import create_app
from irish_agent.data import DatasetBundle
from irish_agent.http_client import HttpFieldworkClient
from irish_agent.mcp_server import create_mcp_server
from irish_agent.store import ResourceStore


def test_fastapi_tool_api_and_dashboard(tmp_path: Path):
    bundle = DatasetBundle()
    app = create_app(
        runs_dir=tmp_path / "runs",
        active_run_dir=tmp_path / "runs" / "live_test",
        bundle=bundle,
    )
    client = TestClient(app)

    # health, favicon, and html ui
    assert client.get("/favicon.ico").status_code == 204
    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["status"] == "ok"

    ui = client.get("/")
    assert ui.status_code == 200
    assert "Irish Morphology Agent" in ui.text

    # Tool: seed summary
    summary = client.get("/api/tools/seed_summary").json()
    assert summary["seed_noun_tokens"] == len(bundle.seed_nouns)

    # Tool: search unlabelled corpus
    probe = client.post(
        "/api/tools/search_corpus",
        json={"pattern": "gc", "side": "prefix", "replacement": "c"},
    ).json()
    assert probe["attestation_rate"] > 0.55

    # Tool: save valid rule -> verify lemmatizer uses it
    saved = client.post(
        "/api/tools/save_rule",
        json={"kind": "prefix", "old": "gc", "new": "c", "priority": 80, "rationale": "eclipsis"},
    ).json()
    assert saved["accepted"] is True

    lem = client.get("/api/lemmatize", params={"form": "gcéile", "prev_word": "i"}).json()
    assert lem["prediction"]["predicted_lemma"] == "céile"
    assert lem["prediction"]["method"] == "prefix_rule"


def test_mcp_server_registers_and_executes_tools(tmp_path: Path):
    bundle = DatasetBundle()
    server = create_mcp_server(tmp_path / "mcp_run", bundle=bundle)

    async def _run():
        tools = await server.list_tools()
        names = {t.name for t in tools}
        assert {
            "get_seed_summary",
            "inspect_residual_errors",
            "search_unlabelled_corpus",
            "inspect_resource",
            "validate_rule",
            "save_or_revise_rule",
            "supersede_rule",
            "lemmatize_noun",
        }.issubset(names)

        # Call tool via MCP dispatch (mcp v2 returns CallToolResult with .content)
        res = await server.call_tool("validate_rule", {"kind": "prefix", "old": "gc", "new": "c"})
        blocks = res.content if hasattr(res, "content") else (res[0] if isinstance(res, tuple) else res)
        payload = json.loads(blocks[0].text)
        assert payload["would_accept"] is True
        assert payload["seed_broken"] == 0

    asyncio.run(_run())


def test_http_fieldwork_client_against_fastapi(tmp_path: Path):
    # verify agent runs end-to-end through deployed fastapi tool endpoints
    from irish_agent.providers import LLMResponse

    class _StubProvider:
        model = "stub"

        def chat(self, messages, *, json_mode=True, tools=None, num_predict=None) -> LLMResponse:
            cand = json.loads(messages[1]["content"])["candidate"]
            kind = json.loads(messages[1]["content"])["kind"]
            dec = {"action": "propose", "old": cand["old"], "new": cand["new"], "rationale": "ok"}
            return LLMResponse(
                content=json.dumps(dec),
                parsed_json=dec,
                tool_calls=[],
                latency_seconds=0.01,
                input_tokens=10,
                output_tokens=10,
                estimated_cost_usd=0.0,
                cache_hit=False,
                raw_model="stub",
            )

    bundle = DatasetBundle()
    app = create_app(
        runs_dir=tmp_path / "runs",
        active_run_dir=tmp_path / "runs" / "api_live",
        bundle=bundle,
    )
    with TestClient(app) as http_client:
        remote_tk = HttpFieldworkClient("http://testserver", client=http_client)
        local_store = ResourceStore(tmp_path / "local_trace")
        cfg = AgentConfig(max_candidates_per_stage=2, allow_corpus_search=True, use_persistence=True)
        agent = MorphologyFieldworkAgent(_StubProvider(), remote_tk, local_store, cfg, run_id="http_test")
        summary = agent.run()
        assert summary["stop_reason"] == "completed_all_stages"
        assert summary["accepted_updates"] >= 2
        snap = remote_tk.fetch_resource()
        assert len(snap.active_rules()) >= 2
