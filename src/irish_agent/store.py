"""Persistent versioned resource store (semantic memory) and episodic trace ledger."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from irish_agent.schemas import MorphRule, ResourceSnapshot, TraceEvent


class ResourceStore:
    """File-backed versioned store for ResourceSnapshots and Run Traces."""

    def __init__(self, run_dir: Path, initial_resource: ResourceSnapshot | None = None):
        self.run_dir = Path(run_dir)
        self.run_dir.mkdir(parents=True, exist_ok=True)
        self.snapshots_dir = self.run_dir / "snapshots"
        self.snapshots_dir.mkdir(parents=True, exist_ok=True)
        self.resource_path = self.run_dir / "resource.json"
        self.trace_path = self.run_dir / "trace.jsonl"
        self.checkpoint_path = self.run_dir / "checkpoint.json"

        if self.resource_path.exists():
            self.resource = ResourceSnapshot.model_validate_json(
                self.resource_path.read_text(encoding="utf-8")
            )
        elif initial_resource is not None:
            self.resource = initial_resource
            self._persist_snapshot()
        else:
            self.resource = ResourceSnapshot(name="unnamed")
            self._persist_snapshot()

    def _persist_snapshot(self) -> None:
        payload = self.resource.model_dump_json(indent=2)
        self.resource_path.write_text(payload, encoding="utf-8")
        snap_file = self.snapshots_dir / f"v{self.resource.version:03d}.json"
        snap_file.write_text(payload, encoding="utf-8")

    def add_accepted_rule(self, rule: MorphRule, *, supersede_id: str | None = None) -> ResourceSnapshot:
        """Persist a validated rule, optionally superseding a previous rule, and bump version."""
        updated_rules: list[MorphRule] = []
        for existing in self.resource.rules:
            if supersede_id and existing.id == supersede_id:
                updated_rules.append(existing.model_copy(update={"status": "superseded"}))
            else:
                updated_rules.append(existing)
        if supersede_id:
            rule = rule.model_copy(update={"revision_of": supersede_id})
        updated_rules.append(rule.model_copy(update={"status": "accepted"}))
        self.resource = self.resource.model_copy(
            update={"version": self.resource.version + 1, "rules": updated_rules}
        )
        self._persist_snapshot()
        return self.resource

    def add_rejected_rule(self, rule: MorphRule) -> ResourceSnapshot:
        """Record a rejected hypothesis so the agent remembers dead ends and audits failures."""
        rejected = list(self.resource.rejected_rules) + [rule.model_copy(update={"status": "rejected"})]
        self.resource = self.resource.model_copy(
            update={"version": self.resource.version + 1, "rejected_rules": rejected}
        )
        self._persist_snapshot()
        return self.resource

    def supersede_rule(self, rule_id: str, reason: str = "") -> tuple[bool, ResourceSnapshot]:
        found = False
        updated: list[MorphRule] = []
        for r in self.resource.rules:
            if r.id == rule_id and r.status == "accepted":
                found = True
                note = f"{r.rationale} [Superseded: {reason}]".strip() if reason else r.rationale
                updated.append(r.model_copy(update={"status": "superseded", "rationale": note}))
            else:
                updated.append(r)
        if not found:
            return False, self.resource
        self.resource = self.resource.model_copy(
            update={"version": self.resource.version + 1, "rules": updated}
        )
        self._persist_snapshot()
        return True, self.resource

    def append_trace(self, event: TraceEvent) -> None:
        with self.trace_path.open("a", encoding="utf-8") as f:
            f.write(event.model_dump_json() + "\n")

    def read_traces(self) -> list[TraceEvent]:
        if not self.trace_path.exists():
            return []
        events: list[TraceEvent] = []
        for line in self.trace_path.read_text(encoding="utf-8").splitlines():
            if line.strip():
                events.append(TraceEvent.model_validate_json(line))
        return events

    def save_checkpoint(self, state: dict[str, Any]) -> None:
        self.checkpoint_path.write_text(
            json.dumps(state, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    def load_checkpoint(self) -> dict[str, Any] | None:
        if not self.checkpoint_path.exists():
            return None
        return json.loads(self.checkpoint_path.read_text(encoding="utf-8"))

    def list_versions(self) -> list[int]:
        versions = []
        for p in sorted(self.snapshots_dir.glob("v*.json")):
            try:
                versions.append(int(p.stem[1:]))
            except ValueError:
                pass
        return versions
