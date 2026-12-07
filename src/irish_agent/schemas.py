"""Typed schemas for data splits, linguistic resources, validation, traces, and evaluation."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


# ---------------------------------------------------------------------------
# Data records (strict separation between agent-visible & evaluator-only fields)
# ---------------------------------------------------------------------------


class PublicNounExample(BaseModel):
    """Labelled noun example exposed to induction tools (NO gold UD FEATS/DEPREL)."""

    id: str = Field(..., description="Stable sentence_id/token_id identifier")
    sent_id: str
    tok_id: int
    form: str = Field(..., description="Lowercased NFC surface form")
    raw_form: str = Field(..., description="Original-case NFC surface form")
    lemma: str = Field(..., description="Lowercased NFC gold lemma (only in labelled seed)")
    prev_word: str = Field(..., description="Lowercased preceding token or <BOS>")
    next_word: str = Field(..., description="Lowercased following token or <EOS>")
    sentence: str = Field(..., description="Full sentence text for context")


class UnlabelledNounQuery(BaseModel):
    """Inference-time noun query without gold lemma or UD features."""

    id: str
    sent_id: str
    tok_id: int
    form: str
    raw_form: str
    prev_word: str
    next_word: str
    sentence: str


class EvalNounExample(PublicNounExample):
    """Evaluator-only record containing gold UD FEATS for post-hoc linguistic diagnostics."""

    raw_lemma: str
    feats: str = "_"
    deprel: str = "_"
    category: str = Field(..., description="Diagnostic morphological category")
    is_duplicate_of_train: bool = False


class SplitManifest(BaseModel):
    """Immutable provenance record for dataset splits and experimental protocol."""

    dataset_name: str = "UD_Irish-IDT"
    release_commit: str = "a0f9f5aca253e793be73af2daf566fe3ff4e4aa8"
    license: str = "CC BY-SA 3.0"
    normalization: str = "NFC + lowercasing"
    train_sha256: str
    dev_sha256: str
    test_downloaded: bool = False
    seed_sentences: int
    seed_random_seed: int
    seed_noun_tokens: int
    seed_unique_forms: int
    seed_unique_lemmas: int
    unlabelled_sentences: int
    unlabelled_unique_tokens: int
    dev_sentences: int
    dev_noun_tokens: int
    dev_duplicate_train_sent_ids: list[str]
    dev_common_slice_size: int
    dev_common_slice_seed: int
    dev_common_slice_ids: list[str]
    created_at: str = Field(default_factory=utc_now_iso)


# ---------------------------------------------------------------------------
# Persistent linguistic resource schemas (semantic memory)
# ---------------------------------------------------------------------------


class RuleValidation(BaseModel):
    """Deterministic validation metrics computed strictly on permitted data."""

    seed_corrected: int = 0
    seed_broken: int = 0
    distinct_lemmas_fixed: int = 0
    corpus_candidates_checked: int = 0
    corpus_attested_hits: int = 0
    corpus_attestation_rate: float = 0.0
    evidence_ids: list[str] = Field(default_factory=list)
    counterexample_ids: list[str] = Field(default_factory=list)
    sample_corpus_transformations: list[tuple[str, str, bool]] = Field(
        default_factory=list,
        description="Sample (surface_form, proposed_lemma, attested_in_unlabelled_corpus) tuples",
    )


class MorphRule(BaseModel):
    """A conditioned, inspectable, versioned Irish morphological rule."""

    id: str = Field(..., description="Stable unique identifier")
    kind: Literal["prefix", "suffix"] = Field(..., description="Prefix (mutation) or suffix/stem rule")
    old: str = Field(..., min_length=1, max_length=10, description="Affix to match")
    new: str = Field(..., max_length=10, description="Replacement affix")
    right_context_regex: str | None = Field(
        default=None,
        description="Optional regex matched at start of remainder after prefix `old` (e.g. '^[aeiouáéíóú]')",
    )
    left_context_regex: str | None = Field(
        default=None,
        description="Optional regex matched at end of stem before suffix `old`",
    )
    prev_words: list[str] = Field(
        default_factory=list,
        description="Optional preceding-word triggers; empty means unrestricted",
    )
    min_stem_len: int = Field(
        default=2,
        ge=1,
        le=10,
        description="Minimum remaining characters outside `old` to avoid over-stripping short words",
    )
    require_corpus_attestation: bool = Field(
        default=False,
        description="If True, only fire when output exists in lexicon or unlabelled raw corpus",
    )
    priority: int = Field(
        default=50,
        description="Higher priority runs first within the same rule kind (e.g., bhf->f before bh->b)",
    )
    status: Literal["accepted", "rejected", "superseded"] = "accepted"
    rationale: str = ""
    revision_of: str | None = None
    validation: RuleValidation = Field(default_factory=RuleValidation)
    produced_by: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=utc_now_iso)


class LexiconEntry(BaseModel):
    """Persisted form->lemma lexical mapping with provenance and optional context trigger."""

    form: str
    lemma: str
    prev_word: str | None = Field(
        default=None,
        description="If set, applies only when preceded by this lowercased word (e.g. 'go' + 'dtí' -> 'dtí')",
    )
    support_count: int = 1
    source: Literal["seed", "agent_induced", "corpus_verified"] = "seed"
    evidence_ids: list[str] = Field(default_factory=list)
    confidence: float | None = Field(default=None, description="Optional model confidence (separate from evidence)")


class ResourceSnapshot(BaseModel):
    """Versioned persistent linguistic resource produced by an induction run or baseline."""

    version: int = 1
    language: str = "ga"
    name: str
    description: str = ""
    seed_manifest_id: str = ""
    lexicon: dict[str, LexiconEntry] = Field(default_factory=dict)
    contextual_lexicon: list[LexiconEntry] = Field(default_factory=list)
    rules: list[MorphRule] = Field(default_factory=list)
    rejected_rules: list[MorphRule] = Field(default_factory=list)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: str = Field(default_factory=utc_now_iso)

    def active_rules(self, kind: Literal["prefix", "suffix"] | None = None) -> list[MorphRule]:
        selected = [r for r in self.rules if r.status == "accepted" and (kind is None or r.kind == kind)]
        return sorted(selected, key=lambda r: (-r.priority, -len(r.old), r.id))


# ---------------------------------------------------------------------------
# Prediction, observability trace, and evaluation schemas
# ---------------------------------------------------------------------------


class PredictionTrace(BaseModel):
    """Explainable per-token lemmatization output."""

    id: str
    form: str
    prev_word: str
    predicted_lemma: str
    gold_lemma: str | None = None
    correct: bool | None = None
    method: str = Field(..., description="Rule/lexicon/model path that produced the prediction")
    applied_rules: list[str] = Field(default_factory=list)
    intermediate_forms: list[str] = Field(default_factory=list)


class TraceEvent(BaseModel):
    """Structured episodic log entry for observability (tool calls, LLM turns, validations)."""

    step: int
    event_type: Literal["llm_call", "tool_call", "validation", "resource_update", "checkpoint", "stop"]
    timestamp: str = Field(default_factory=utc_now_iso)
    actor: str = "agent"
    payload: dict[str, Any] = Field(default_factory=dict)
    latency_seconds: float | None = None
    input_tokens: int | None = None
    output_tokens: int | None = None
    estimated_cost_usd: float | None = None
    cache_hit: bool = False


class StratumMetrics(BaseModel):
    total: int
    correct: int
    accuracy: float


class EvalReport(BaseModel):
    """Comprehensive evaluation report for a system on a dataset split."""

    system_name: str
    split_name: str
    total_tokens: int
    correct_tokens: int
    token_accuracy: float
    dedup_total_tokens: int
    dedup_correct_tokens: int
    dedup_token_accuracy: float
    unique_form_type_accuracy: float
    lemma_macro_accuracy: float
    bootstrap_ci_95: tuple[float, float]
    by_generalization: dict[str, StratumMetrics]
    by_category: dict[str, StratumMetrics]
    by_method: dict[str, StratumMetrics]
    metadata: dict[str, Any] = Field(default_factory=dict)
