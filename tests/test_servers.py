"""Tests for the FastAPI tool/UI server and MCP server (in-memory, zero network required)."""

from __future__ import annotations

import asyncio
import json
from pathlib import Path

from fastapi.testclient import TestClient

from irish_agent.api_server import create_app
from irish_agent.data import DatasetBundle
from irish_agent.mcp_server import create_mcp_server


def test_fastapi_tool_api_and_dashboard(tmp_path: Path):
    bundle = DatasetBundle()
    app = create_app(
        runs_dir=tmp_path / "runs",
        active_run_dir=tmp_path / "runs" / "live_test",
        bundle=bundle,
    )
    client = TestClient(app)

    # Health and HTML UI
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
