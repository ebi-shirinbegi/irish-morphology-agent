"""Model Context Protocol (MCP) server exposing the Irish Morphology Fieldwork Toolkit.

Run over stdio:
    python -m irish_agent.mcp_server --run-dir runs/mcp_session
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Literal

try:
    from mcp.server.mcpserver import MCPServer
except ImportError:  # pragma: no cover - mcp v1 compatibility fallback
    from mcp.server.fastmcp import FastMCP as MCPServer  # type: ignore

from irish_agent.data import REPO_ROOT, DatasetBundle
from irish_agent.morphology import lemmatize_with_resource
from irish_agent.store import ResourceStore
from irish_agent.tools import FieldworkToolkit


def create_mcp_server(
    run_dir: Path,
    *,
    bundle: DatasetBundle | None = None,
    allow_corpus_track: bool = True,
) -> MCPServer:
    """Create a configured MCPServer wrapping FieldworkToolkit (strictly zero dev/test access)."""
    ds = bundle or DatasetBundle()
    store = ResourceStore(run_dir)
    toolkit = FieldworkToolkit(ds, store, allow_corpus_track=allow_corpus_track)

    server = MCPServer(
        name="irish-morphology-fieldwork",
        instructions=(
            "Tools for iterative Irish noun morphological fieldwork over a small labelled seed "
            "and a raw unlabelled Irish text corpus. Always inspect residual errors and test "
            "hypotheses against both seed counterexamples and raw corpus attestation before saving."
        ),
    )

    @server.tool()
    def get_seed_summary() -> str:
        """Return seed coverage, current rule-only seed accuracy, and top unexplained affix patterns."""
        return json.dumps(toolkit.get_seed_summary(), ensure_ascii=False)

    @server.tool()
    def inspect_residual_errors(
        pattern: str | None = None,
        side: Literal["prefix", "suffix", "any"] = "any",
        offset: int = 0,
        limit: int = 25,
    ) -> str:
        """Inspect labelled seed noun pairs still mispredicted by the current active rules."""
        return json.dumps(
            toolkit.inspect_residual_errors(pattern=pattern, side=side, offset=offset, limit=limit),
            ensure_ascii=False,
        )

    @server.tool()
    def search_unlabelled_corpus(
        pattern: str,
        side: Literal["prefix", "suffix"] = "prefix",
        replacement: str | None = None,
        right_context_regex: str | None = None,
        prev_word: str | None = None,
        min_stem_len: int = 2,
        limit: int = 20,
    ) -> str:
        """Search raw unlabelled Irish text for forms matching an affix and check corpus attestation."""
        return json.dumps(
            toolkit.search_unlabelled_corpus(
                pattern=pattern,
                side=side,
                replacement=replacement,
                right_context_regex=right_context_regex,
                prev_word=prev_word,
                min_stem_len=min_stem_len,
                limit=limit,
            ),
            ensure_ascii=False,
        )

    @server.tool()
    def inspect_resource(include_rejected: bool = True) -> str:
        """Inspect persisted active morphological rules, rejected hypotheses, and lexicon size."""
        return json.dumps(
            toolkit.inspect_resource(include_rejected=include_rejected),
            ensure_ascii=False,
        )

    @server.tool()
    def validate_rule(
        kind: Literal["prefix", "suffix"],
        old: str,
        new: str,
        right_context_regex: str | None = None,
        left_context_regex: str | None = None,
        prev_words: list[str] | None = None,
        min_stem_len: int = 2,
        require_corpus_attestation: bool = False,
        priority: int = 50,
        supersede_id: str | None = None,
    ) -> str:
        """Dry-run validation of a candidate morphological rule against seed + raw unlabelled corpus."""
        return json.dumps(
            toolkit.validate_rule(
                kind=kind,
                old=old,
                new=new,
                right_context_regex=right_context_regex,
                left_context_regex=left_context_regex,
                prev_words=prev_words,
                min_stem_len=min_stem_len,
                require_corpus_attestation=require_corpus_attestation,
                priority=priority,
                supersede_id=supersede_id,
            ),
            ensure_ascii=False,
        )

    @server.tool()
    def save_or_revise_rule(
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
    ) -> str:
        """Validate and persist a candidate rule (recording both accepted and rejected hypotheses)."""
        return json.dumps(
            toolkit.save_or_revise_rule(
                kind=kind,
                old=old,
                new=new,
                rationale=rationale,
                right_context_regex=right_context_regex,
                left_context_regex=left_context_regex,
                prev_words=prev_words,
                min_stem_len=min_stem_len,
                require_corpus_attestation=require_corpus_attestation,
                priority=priority,
                supersede_id=supersede_id,
                produced_by={"interface": "mcp"},
            ),
            ensure_ascii=False,
        )

    @server.tool()
    def supersede_rule(rule_id: str, reason: str = "") -> str:
        """Deactivate/supersede an existing rule from semantic memory."""
        return json.dumps(
            toolkit.supersede_rule(rule_id=rule_id, reason=reason),
            ensure_ascii=False,
        )

    @server.tool()
    def lemmatize_noun(form: str, prev_word: str = "") -> str:
        """Apply the currently persisted morphological resource to lemmatize an Irish noun."""
        trace = lemmatize_with_resource(
            form.strip().lower(),
            prev_word.strip().lower(),
            toolkit.resource,
            attested_vocab=toolkit._unlabelled_vocab,
        )
        return trace.model_dump_json()

    @server.resource("irish://resource/current")
    def current_resource_snapshot() -> str:
        """Read the full JSON snapshot of the active Irish morphological resource."""
        return toolkit.resource.model_dump_json(indent=2)

    return server


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--run-dir",
        type=Path,
        default=REPO_ROOT / "runs" / "mcp_session",
        help="Directory for persisted resource snapshots and checkpoints.",
    )
    parser.add_argument(
        "--transport",
        choices=["stdio", "streamable-http", "sse"],
        default="stdio",
    )
    args = parser.parse_args()
    server = create_mcp_server(args.run_dir)
    server.run(transport=args.transport)


if __name__ == "__main__":
    main()
