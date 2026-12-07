"""Three-stage stateful fieldwork agent for Irish noun morphology (Graph + ReAct + Validation)."""

from __future__ import annotations

from dataclasses import dataclass
import json
import time
from typing import Any, Literal

from irish_agent.schemas import TraceEvent
from irish_agent.store import ResourceStore
from irish_agent.tools import FieldworkToolkit

PROMPT_VERSION = "graph_fieldwork_v1"

VOWEL_REGEX = "^[aeiouáéíóú]"

SYSTEM_PROMPT = """You are a computational linguist building a high-precision Irish noun lemmatization rule table.
For each candidate morphological pattern, inspect its examples, corpus attestation, and active rules, then reply with ONE strict JSON object:

To accept/propose a rule:
{"action": "propose", "old": "<str>", "new": "<str>", "vowel_only": false, "require_corpus_attestation": false, "min_stem_len": 2, "priority": 70, "rationale": "<short reason>"}

To skip/reject a noisy, irregular, or non-productive pattern:
{"action": "reject", "rationale": "<short reason>"}

Guidelines:
- prefix rule: output = new + form[len(old):]. suffix rule: output = form[:-len(old)] + new.
- Accept genuine Irish initial mutations (lenition, eclipsis, t-/n-/h- prothesis) and productive noun plural/genitive suffixes.
- Reject irregular single-word pairs (like suppletive plurals), typos, or overly broad rules that break normal words.
- Set vowel_only=true ONLY for single-letter prothesis before vowels (like "h" before a vowel); keep vowel_only=false for consonant mutations.
- Set require_corpus_attestation=true for ALL suffix rules and for single-letter prefixes (like "h"); keep false for clear 2-3 letter consonant mutations.
- Priorities: prothesis (t-, n-, h) = 90, length-3 prefix = 85, length-2 prefix = 70, suffix = 40.
- For suffix rules, use min_stem_len=3 (or 4 for 1-letter suffixes)."""


@dataclass
class AgentConfig:
    max_candidates_per_stage: int = 18
    max_retries_per_candidate: int = 1
    max_wall_seconds: float = 480.0
    allow_corpus_search: bool = True
    use_persistence: bool = True


class MorphologyFieldworkAgent:
    """Three-stage stateful agent with semantic memory, corpus probing, and self-correction.

    Stages:
      1. Seed prefix induction (initial mutations seen in labelled seed)
      2. Unsupervised raw-corpus prefix fieldwork (rare mutations verified on unlabelled text)
      3. Post-mutation suffix/stem induction (composed after Stages 1-2 via persistent memory)
    """

    def __init__(
        self,
        provider: Any,
        toolkit: FieldworkToolkit,
        store: ResourceStore,
        config: AgentConfig | None = None,
        *,
        run_id: str = "agent_run",
    ):
        self.provider = provider
        self.toolkit = toolkit
        self.store = store
        self.config = config or AgentConfig()
        self.run_id = run_id

    def _ask_decision(
        self,
        *,
        step: int,
        stage: str,
        kind: Literal["prefix", "suffix"],
        candidate: dict[str, Any],
        corpus_probe: dict[str, Any] | None,
        feedback: str | None = None,
    ) -> tuple[dict[str, Any], Any]:
        active = (
            [
                f"{r.kind}:{r.old}->{r.new or 'empty'}"
                for r in self.store.resource.active_rules()
            ]
            if self.config.use_persistence
            else []
        )
        payload = {
            "stage": stage,
            "kind": kind,
            "candidate": candidate,
            "corpus_probe": corpus_probe,
            "active_rules": active,
        }
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": json.dumps(payload, ensure_ascii=False)},
        ]
        if feedback:
            messages.append(
                {
                    "role": "user",
                    "content": (
                        f"Your previous proposal was rejected by the validator: {feedback}\n"
                        "Either revise the rule (narrower old/new, vowel_only, min_stem_len, or "
                        "require_corpus_attestation=true) or return action='reject'."
                    ),
                }
            )

        resp = self.provider.chat(messages, json_mode=True, tools=None, num_predict=180)
        parsed = resp.parsed_json if isinstance(resp.parsed_json, dict) else {}
        self.store.append_trace(
            TraceEvent(
                step=step,
                event_type="llm_call",
                actor=resp.raw_model,
                payload={"stage": stage, "candidate": candidate, "decision": parsed},
                latency_seconds=resp.latency_seconds,
                input_tokens=resp.input_tokens,
                output_tokens=resp.output_tokens,
                estimated_cost_usd=resp.estimated_cost_usd,
                cache_hit=resp.cache_hit,
            )
        )
        return parsed, resp

    def _process_candidate(
        self,
        *,
        step: int,
        stage: str,
        kind: Literal["prefix", "suffix"],
        candidate: dict[str, Any],
        stats: dict[str, Any],
    ) -> int:
        # Probe unlabelled corpus when allowed so the LLM sees real raw-text attestation
        corpus_probe = None
        if self.config.allow_corpus_search:
            corpus_probe = self.toolkit.search_unlabelled_corpus(
                pattern=candidate["old"],
                side=kind,
                replacement=candidate["new"],
                right_context_regex=VOWEL_REGEX if (kind == "prefix" and candidate["old"] == "h") else None,
                limit=6,
            )
            self.store.append_trace(
                TraceEvent(
                    step=step,
                    event_type="tool_call",
                    actor="search_unlabelled_corpus",
                    payload={
                        "pattern": candidate["old"],
                        "replacement": candidate["new"],
                        "side": kind,
                        "attestation_rate": corpus_probe.get("attestation_rate"),
                        "checked": corpus_probe.get("checked_types"),
                    },
                )
            )

        feedback: str | None = None
        for attempt in range(self.config.max_retries_per_candidate + 1):
            step += 1
            decision, resp = self._ask_decision(
                step=step,
                stage=stage,
                kind=kind,
                candidate=candidate,
                corpus_probe=corpus_probe,
                feedback=feedback,
            )
            stats["in_tokens"] += resp.input_tokens or 0
            stats["out_tokens"] += resp.output_tokens or 0
            stats["cost_usd"] += resp.estimated_cost_usd or 0.0

            action = str(decision.get("action", "")).lower().strip()
            if action not in ("propose", "reject"):
                stats["invalid_calls"] += 1
                break

            if action == "reject":
                self.store.append_trace(
                    TraceEvent(
                        step=step,
                        event_type="tool_call",
                        actor="agent_reject",
                        payload={"candidate": candidate, "rationale": decision.get("rationale", "")},
                    )
                )
                break

            old = str(decision.get("old", candidate["old"])).lower().strip()
            new = str(decision.get("new", candidate["new"])).lower().strip()
            if not old or old == new:
                stats["invalid_calls"] += 1
                break

            vowel_only = bool(decision.get("vowel_only", False))
            right_regex = VOWEL_REGEX if (kind == "prefix" and vowel_only) else None
            default_guard = kind == "suffix" or (kind == "prefix" and len(old) == 1)
            require_att = bool(decision.get("require_corpus_attestation", default_guard))
            if not self.config.allow_corpus_search:
                require_att = False
            default_stem = 2 if kind == "prefix" else (4 if len(old) == 1 else 3)
            min_stem = int(decision.get("min_stem_len", default_stem))
            default_prio = 90 if old.endswith("-") or old == "h" else (85 if len(old) >= 3 and kind == "prefix" else (70 if kind == "prefix" else 40))
            priority = int(decision.get("priority", default_prio))

            result = self.toolkit.save_or_revise_rule(
                kind=kind,
                old=old,
                new=new,
                rationale=str(decision.get("rationale", "")),
                right_context_regex=right_regex,
                min_stem_len=max(1, min(min_stem, 6)),
                require_corpus_attestation=require_att,
                priority=priority,
                produced_by={
                    "run_id": self.run_id,
                    "model": getattr(self.provider, "model", "unknown"),
                    "stage": stage,
                    "step": step,
                    "prompt_version": PROMPT_VERSION,
                },
            )
            accepted = bool(result.get("accepted"))
            self.store.append_trace(
                TraceEvent(
                    step=step,
                    event_type="resource_update" if accepted else "validation",
                    actor="save_or_revise_rule",
                    payload={"old": old, "new": new, "kind": kind, "result": result},
                )
            )
            if accepted:
                stats["accepted"] += 1
                break

            # Allow one self-correction retry using the validator's exact counterexamples
            feedback = json.dumps(
                {
                    "reason": result.get("reason"),
                    "seed_corrected": result.get("seed_corrected"),
                    "seed_broken": result.get("seed_broken"),
                    "loss_samples": result.get("loss_samples", [])[:5],
                    "corpus_attestation_rate": result.get("corpus_attestation_rate"),
                },
                ensure_ascii=False,
            )
            if attempt >= self.config.max_retries_per_candidate:
                break

        self.store.save_checkpoint(
            {
                "run_id": self.run_id,
                "stage": stage,
                "step": step,
                "resource_version": self.store.resource.version,
                "active_rules": len(self.store.resource.active_rules()),
                "total_input_tokens": stats["in_tokens"],
                "total_output_tokens": stats["out_tokens"],
                "total_cost_usd": round(stats["cost_usd"], 6),
            }
        )
        return step

    def run(self) -> dict[str, Any]:
        """Run all three fieldwork stages with bounded budget, tracing, and checkpoints."""
        start_wall = time.monotonic()
        stats = {"in_tokens": 0, "out_tokens": 0, "cost_usd": 0.0, "invalid_calls": 0, "accepted": 0}
        step = 0
        stop_reason = "completed_all_stages"

        # Stage 1: Seed prefix candidates
        seed_prefixes = [
            p
            for p in self.toolkit.mine_residual_patterns(kind="prefix", top_k=self.config.max_candidates_per_stage)[
                "candidate_patterns"
            ]
            if p["residual_count"] >= 2
        ]
        # Prefer length-3 prefixes before length-2 prefixes (e.g. bhf->f before bh->b)
        seed_prefixes.sort(key=lambda p: (-len(p["old"]), -p["residual_count"]))
        for cand in seed_prefixes:
            if time.monotonic() - start_wall > self.config.max_wall_seconds:
                stop_reason = "wall_timeout"
                break
            step = self._process_candidate(step=step, stage="stage1_seed_prefixes", kind="prefix", candidate=cand, stats=stats)

        # Stage 2: Unsupervised raw-corpus rare prefix fieldwork (only when corpus track enabled)
        if stop_reason == "completed_all_stages" and self.config.allow_corpus_search:
            rare_prefixes = self.toolkit.mine_unlabelled_prefix_candidates(top_k=10)
            for cand in rare_prefixes:
                if time.monotonic() - start_wall > self.config.max_wall_seconds:
                    stop_reason = "wall_timeout"
                    break
                step = self._process_candidate(
                    step=step, stage="stage2_unlabelled_rare_prefixes", kind="prefix", candidate=cand, stats=stats
                )

        # Stage 3: Post-mutation suffix / stem candidates (uses persisted prefix rules when use_persistence=True)
        if stop_reason == "completed_all_stages":
            seed_suffixes = [
                p
                for p in self.toolkit.mine_residual_patterns(
                    kind="suffix",
                    top_k=self.config.max_candidates_per_stage,
                    use_active_rules=self.config.use_persistence,
                )["candidate_patterns"]
                if p["residual_count"] >= 2
            ]
            for cand in seed_suffixes:
                if time.monotonic() - start_wall > self.config.max_wall_seconds:
                    stop_reason = "wall_timeout"
                    break
                step = self._process_candidate(
                    step=step, stage="stage3_seed_suffixes", kind="suffix", candidate=cand, stats=stats
                )

        summary = {
            "run_id": self.run_id,
            "model": getattr(self.provider, "model", "unknown"),
            "prompt_version": PROMPT_VERSION,
            "steps_completed": step,
            "stop_reason": stop_reason,
            "resource_version": self.store.resource.version,
            "active_rules_count": len(self.store.resource.active_rules()),
            "rejected_rules_count": len(self.store.resource.rejected_rules),
            "accepted_updates": stats["accepted"],
            "invalid_calls": stats["invalid_calls"],
            "wall_seconds": round(time.monotonic() - start_wall, 2),
            "total_input_tokens": stats["in_tokens"],
            "total_output_tokens": stats["out_tokens"],
            "total_cost_usd": round(stats["cost_usd"], 6),
        }
        self.store.append_trace(
            TraceEvent(step=step, event_type="stop", actor="harness", payload=summary)
        )
        return summary
