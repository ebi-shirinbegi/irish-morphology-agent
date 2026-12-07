"""Deterministic and direct-LLM baselines for Irish noun lemmatization."""

from __future__ import annotations

from collections import Counter
from typing import Mapping

from irish_agent.data import normalize_token, to_unlabelled_query
from irish_agent.morphology import (
    build_seed_lexicon,
    lemmatize_with_resource,
    validate_candidate_rule,
)
from irish_agent.schemas import (
    EvalNounExample,
    MorphRule,
    PredictionTrace,
    PublicNounExample,
    ResourceSnapshot,
    TraceEvent,
)


def build_identity_resource() -> ResourceSnapshot:
    return ResourceSnapshot(
        name="identity",
        description="Copy lowercased NFC input token unchanged.",
    )


def build_seed_lookup_resource(seed_nouns: list[PublicNounExample]) -> ResourceSnapshot:
    lex, ctx_lex = build_seed_lexicon(seed_nouns)
    return ResourceSnapshot(
        name="seed_lookup",
        description="Seed form + contextual disambiguation lookup with identity fallback.",
        lexicon=lex,
        contextual_lexicon=ctx_lex,
    )


def build_naive_prefix_miner_resource(seed_nouns: list[PublicNounExample]) -> ResourceSnapshot:
    """Reproduce the pilot's unconditioned suffix-stripping prefix miner on any seed."""
    lex, ctx_lex = build_seed_lexicon(seed_nouns)
    votes: Counter[tuple[str, str]] = Counter()
    for ex in seed_nouns:
        old, new = ex.form, ex.lemma
        while old and new and old[-1] == new[-1]:
            old, new = old[:-1], new[:-1]
        if old and max(len(old), len(new)) <= 4 and old != new:
            votes[(old, new)] += 1

    rules: list[MorphRule] = []
    rejected: list[MorphRule] = []
    for idx, ((old, new), count) in enumerate(votes.most_common()):
        if count < 2:
            break
        cand = MorphRule(
            id=f"naive_pref_{idx:02d}_{old}_{new or 'empty'}",
            kind="prefix",
            old=old,
            new=new,
            min_stem_len=1,
            priority=50 - idx,
            rationale="Unconditioned prefix edit extracted by stripping shared right ending.",
            produced_by={"method": "naive_prefix_miner"},
        )
        ok, _msg, val = validate_candidate_rule(cand, rules, seed_nouns)
        cand = cand.model_copy(update={"validation": val, "status": "accepted" if ok else "rejected"})
        if ok:
            rules.append(cand)
        else:
            rejected.append(cand)

    return ResourceSnapshot(
        name="naive_prefix_miner",
        description="Pilot-equivalent unconditioned prefix miner (known to over-generalize eclipsis like g->'').",
        lexicon=lex,
        contextual_lexicon=ctx_lex,
        rules=rules,
        rejected_rules=rejected,
    )


def build_conditioned_miner_resource(
    seed_nouns: list[PublicNounExample],
    *,
    attested_vocab: Mapping[str, int] | None = None,
    include_suffixes: bool = True,
    use_corpus_attestation: bool = True,
) -> ResourceSnapshot:
    """Stronger deterministic baseline: right-context-preserving prefix miner + corpus-guarded suffix miner.

    Unlike naive suffix stripping (which reduces gcéile->céile to `g -> ''`), this miner preserves
    1 char of right context whenever `new == ''` (yielding `gc -> c`, `bhf -> f`, `dt -> t`, `mb -> b`),
    ranks candidates by net seed gain + unlabelled corpus attestation, and optionally mines suffix rules.
    """
    lex, ctx_lex = build_seed_lexicon(seed_nouns)

    # 1. Extract prefix candidates (both raw and 1-char right-context-conditioned)
    prefix_votes: Counter[tuple[str, str]] = Counter()
    for ex in seed_nouns:
        if ex.form == ex.lemma:
            continue
        i = 0
        while i < len(ex.form) and i < len(ex.lemma) and ex.form[-(i + 1)] == ex.lemma[-(i + 1)]:
            i += 1
        if i < 2:
            continue
        old = ex.form[: len(ex.form) - i]
        new = ex.lemma[: len(ex.lemma) - i]
        if not old or old == new or max(len(old), len(new)) > 4:
            continue
        if new == "" and i >= 3:
            # Right-context-conditioned version: e.g. g + c -> c, bh + f -> f, t- + a -> a
            rc = ex.lemma[0]
            if len(old) + 1 <= 4:
                prefix_votes[(old + rc, rc)] += 1
            # Keep raw deletion too for hyphenated markers like t-, n-
            if old.endswith("-"):
                prefix_votes[(old, "")] += 1
        else:
            prefix_votes[(old, new)] += 1

    # Prefer longer/more specific prefixes first (e.g. bhf->f before bh->b)
    sorted_prefixes = sorted(prefix_votes.items(), key=lambda kv: (-len(kv[0][0]), -kv[1], kv[0]))

    rules: list[MorphRule] = []
    rejected: list[MorphRule] = []

    for idx, ((old, new), count) in enumerate(sorted_prefixes):
        if count < 2:
            continue
        # Guard ambiguous single-char deletions or low-attestation prefixes with corpus check if enabled
        cand_raw = MorphRule(
            id=f"cond_pref_{idx:02d}_{old}_{new or 'empty'}",
            kind="prefix",
            old=old,
            new=new,
            min_stem_len=2,
            require_corpus_attestation=False,
            priority=70 + len(old) * 5,
            rationale="Right-context-preserving deterministic prefix candidate.",
            produced_by={"method": "conditioned_miner"},
        )
        ok, _msg, val = validate_candidate_rule(cand_raw, rules, seed_nouns, attested_vocab=attested_vocab)
        # If corpus attestation is enabled and unguarded attestation rate is low (<0.30), require corpus check
        if ok and use_corpus_attestation and attested_vocab and val.corpus_candidates_checked >= 10:
            if val.corpus_attestation_rate < 0.30:
                cand_guarded = cand_raw.model_copy(update={"require_corpus_attestation": True})
                ok_g, _msg_g, val_g = validate_candidate_rule(
                    cand_guarded, rules, seed_nouns, attested_vocab=attested_vocab
                )
                if ok_g:
                    cand_raw, val = cand_guarded, val_g
                else:
                    ok = False
        cand_final = cand_raw.model_copy(update={"validation": val, "status": "accepted" if ok else "rejected"})
        if ok:
            rules.append(cand_final)
        else:
            rejected.append(cand_final)

    # 2. Optionally mine suffix/stem-ending candidates (corpus-attestation guarded to prevent over-stripping)
    if include_suffixes:
        suffix_votes: Counter[tuple[str, str]] = Counter()
        for ex in seed_nouns:
            if ex.form == ex.lemma:
                continue
            j = 0
            while j < len(ex.form) and j < len(ex.lemma) and ex.form[j] == ex.lemma[j]:
                j += 1
            if j < 2:
                continue
            old = ex.form[j:]
            new = ex.lemma[j:]
            if not old or old == new or len(old) > 6 or len(new) > 4:
                continue
            suffix_votes[(old, new)] += 1

        sorted_suffixes = sorted(suffix_votes.items(), key=lambda kv: (-kv[1], -len(kv[0][0]), kv[0]))
        for idx, ((old, new), count) in enumerate(sorted_suffixes):
            if count < 2:
                continue
            cand = MorphRule(
                id=f"cond_suff_{idx:02d}_{old}_{new or 'empty'}",
                kind="suffix",
                old=old,
                new=new,
                min_stem_len=3,
                require_corpus_attestation=bool(use_corpus_attestation and attested_vocab),
                priority=40 + len(old) * 2,
                rationale="Deterministic suffix/inflection candidate.",
                produced_by={"method": "conditioned_miner"},
            )
            ok, _msg, val = validate_candidate_rule(cand, rules, seed_nouns, attested_vocab=attested_vocab)
            cand_final = cand.model_copy(update={"validation": val, "status": "accepted" if ok else "rejected"})
            if ok:
                rules.append(cand_final)
            else:
                rejected.append(cand_final)

    name = (
        "conditioned_corpus_miner"
        if (include_suffixes and use_corpus_attestation)
        else ("conditioned_prefix_suffix_miner" if include_suffixes else "conditioned_prefix_miner")
    )
    return ResourceSnapshot(
        name=name,
        description="Deterministic right-context-preserving prefix (+ optional suffix & corpus attestation) miner.",
        lexicon=lex,
        contextual_lexicon=ctx_lex,
        rules=rules,
        rejected_rules=rejected,
    )


def run_resource_predictions(
    examples: list[EvalNounExample],
    resource: ResourceSnapshot,
    *,
    attested_vocab: Mapping[str, int] | None = None,
) -> list[PredictionTrace]:
    """Run deterministic resource-backed lemmatization on an evaluation split."""
    return [
        lemmatize_with_resource(
            ex.form,
            ex.prev_word,
            resource,
            attested_vocab=attested_vocab,
            use_lexicon=True,
            token_id=ex.id,
            gold_lemma=ex.lemma,
        )
        for ex in examples
    ]


def select_few_shot_seed_examples(
    seed_nouns: list[PublicNounExample],
    k: int = 8,
) -> list[PublicNounExample]:
    """Deterministically select k diverse (form != lemma) examples from the permitted seed."""
    chosen: list[PublicNounExample] = []
    seen_lemmas: set[str] = set()
    # First pick mutated/inflected examples with distinct lemmas, plus 2 identity examples
    for ex in seed_nouns:
        if ex.form != ex.lemma and ex.lemma not in seen_lemmas:
            chosen.append(ex)
            seen_lemmas.add(ex.lemma)
            if len(chosen) >= max(1, k - 2):
                break
    for ex in seed_nouns:
        if ex.form == ex.lemma and ex.lemma not in seen_lemmas:
            chosen.append(ex)
            seen_lemmas.add(ex.lemma)
            if len(chosen) >= k:
                break
    return chosen[:k]


def run_direct_llm_predictions(
    examples: list[EvalNounExample],
    provider: object,
    *,
    few_shot_examples: list[PublicNounExample] | None = None,
    method_label: str = "direct_llm",
) -> tuple[list[PredictionTrace], list[TraceEvent]]:
    """Run direct contextual LLM lemmatization with strict unlabelled queries and full trace logging."""
    import json

    sys_prompt = (
        "You are an Irish linguistics assistant. Given an Irish noun token in sentence context, "
        "return its lowercase dictionary citation form (lemma) as strict JSON: {\"lemma\": \"...\"}. "
        "Undo initial mutations (lenition, eclipsis, t-/h-prothesis) and noun inflection (plural/genitive) "
        "when applicable; keep already-uninflected base forms unchanged. Output ONLY JSON."
    )
    if few_shot_examples:
        shots = [
            {
                "form": ex.raw_form,
                "prev_word": ex.prev_word,
                "sentence": ex.sentence,
                "lemma": ex.lemma,
            }
            for ex in few_shot_examples
        ]
        sys_prompt += "\n\nLabelled seed examples:\n" + json.dumps(shots, ensure_ascii=False)

    predictions: list[PredictionTrace] = []
    traces: list[TraceEvent] = []

    for step, ex in enumerate(examples, start=1):
        query = to_unlabelled_query(ex)
        user_payload = {
            "form": query.raw_form,
            "prev_word": query.prev_word,
            "sentence": query.sentence,
        }
        messages = [
            {"role": "system", "content": sys_prompt},
            {"role": "user", "content": json.dumps(user_payload, ensure_ascii=False)},
        ]
        resp = provider.chat(messages, json_mode=True, num_predict=64)
        raw_pred = (resp.parsed_json or {}).get("lemma")
        if isinstance(raw_pred, str) and raw_pred.strip():
            pred_lemma = normalize_token(raw_pred.strip())
            parsed_ok = True
        else:
            pred_lemma = ex.form  # safe fallback on malformed output
            parsed_ok = False

        predictions.append(
            PredictionTrace(
                id=ex.id,
                form=ex.form,
                prev_word=ex.prev_word,
                predicted_lemma=pred_lemma,
                gold_lemma=ex.lemma,
                correct=(pred_lemma == ex.lemma),
                method=method_label if parsed_ok else f"{method_label}_fallback",
                applied_rules=[],
                intermediate_forms=[ex.form, pred_lemma] if pred_lemma != ex.form else [ex.form],
            )
        )
        traces.append(
            TraceEvent(
                step=step,
                event_type="llm_call",
                actor=resp.raw_model,
                payload={
                    "token_id": ex.id,
                    "form": ex.form,
                    "predicted_lemma": pred_lemma,
                    "parsed_ok": parsed_ok,
                    "raw_content": resp.content,
                },
                latency_seconds=resp.latency_seconds,
                input_tokens=resp.input_tokens,
                output_tokens=resp.output_tokens,
                estimated_cost_usd=resp.estimated_cost_usd,
                cache_hit=resp.cache_hit,
            )
        )

    return predictions, traces

