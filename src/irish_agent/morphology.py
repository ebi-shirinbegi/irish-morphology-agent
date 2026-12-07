"""Conditioned Irish morphological rule engine, composable lemmatizer, and deterministic validator."""

from __future__ import annotations

from collections import Counter, defaultdict
import re
from typing import Mapping

from irish_agent.schemas import (
    LexiconEntry,
    MorphRule,
    PredictionTrace,
    PublicNounExample,
    ResourceSnapshot,
    RuleValidation,
)

IRISH_VOWELS = "aeiouáéíóú"


def _regex_valid(pattern: str | None) -> bool:
    if pattern is None:
        return True
    try:
        re.compile(pattern)
        return True
    except re.error:
        return False


def is_attested(
    candidate: str,
    *,
    lexicon: Mapping[str, LexiconEntry] | None = None,
    known_lemmas: set[str] | None = None,
    attested_vocab: Mapping[str, int] | None = None,
    min_corpus_freq: int = 1,
) -> bool:
    if lexicon and candidate in lexicon:
        return True
    if known_lemmas and candidate in known_lemmas:
        return True
    if attested_vocab and attested_vocab.get(candidate, 0) >= min_corpus_freq:
        return True
    return False


def apply_morph_rule(
    form: str,
    rule: MorphRule,
    *,
    prev_word: str = "",
    lexicon: Mapping[str, LexiconEntry] | None = None,
    known_lemmas: set[str] | None = None,
    attested_vocab: Mapping[str, int] | None = None,
    min_corpus_freq: int = 1,
) -> str | None:
    """Apply a single conditioned MorphRule to `form`. Returns transformed string or None."""
    if rule.prev_words and prev_word not in rule.prev_words:
        return None

    if rule.kind == "prefix":
        if not form.startswith(rule.old):
            return None
        remainder = form[len(rule.old) :]
        if len(remainder) < rule.min_stem_len:
            return None
        if rule.right_context_regex:
            try:
                if not re.match(rule.right_context_regex, remainder):
                    return None
            except re.error:
                return None
        candidate = rule.new + remainder
    else:  # suffix
        if not form.endswith(rule.old):
            return None
        stem = form[: -len(rule.old)]
        if len(stem) < rule.min_stem_len:
            return None
        if rule.left_context_regex:
            try:
                if not re.search(rule.left_context_regex, stem):
                    return None
            except re.error:
                return None
        candidate = stem + rule.new

    if candidate == form or not candidate:
        return None

    if rule.require_corpus_attestation and not is_attested(
        candidate,
        lexicon=lexicon,
        known_lemmas=known_lemmas,
        attested_vocab=attested_vocab,
        min_corpus_freq=min_corpus_freq,
    ):
        return None

    return candidate


def build_seed_lexicon(
    seed_nouns: list[PublicNounExample],
) -> tuple[dict[str, LexiconEntry], list[LexiconEntry]]:
    """Build deterministic form lexicon + contextual disambiguation entries from labelled seed."""
    form_counts: dict[str, Counter[str]] = defaultdict(Counter)
    form_evidence: dict[tuple[str, str], list[str]] = defaultdict(list)

    ctx_counts: dict[tuple[str, str], Counter[str]] = defaultdict(Counter)
    ctx_evidence: dict[tuple[str, str, str], list[str]] = defaultdict(list)

    for ex in seed_nouns:
        form_counts[ex.form][ex.lemma] += 1
        form_evidence[(ex.form, ex.lemma)].append(ex.id)
        ctx_counts[(ex.prev_word, ex.form)][ex.lemma] += 1
        ctx_evidence[(ex.prev_word, ex.form, ex.lemma)].append(ex.id)

    lexicon: dict[str, LexiconEntry] = {}
    for form, counter in form_counts.items():
        # Deterministic tie-break: highest count, then identity if tied, then alphabetical
        best_lemma = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0] != form, kv[0]))[0][0]
        lexicon[form] = LexiconEntry(
            form=form,
            lemma=best_lemma,
            support_count=counter[best_lemma],
            source="seed",
            evidence_ids=form_evidence[(form, best_lemma)][:10],
        )

    # Only add contextual overrides when (prev_word, form) disagrees with default form lemma
    contextual: list[LexiconEntry] = []
    for (prev_w, form), counter in sorted(ctx_counts.items()):
        if len(form_counts[form]) <= 1:
            continue
        best_ctx_lemma, count = sorted(counter.items(), key=lambda kv: (-kv[1], kv[0]))[0]
        if best_ctx_lemma != lexicon[form].lemma and count >= 1:
            contextual.append(
                LexiconEntry(
                    form=form,
                    lemma=best_ctx_lemma,
                    prev_word=prev_w,
                    support_count=count,
                    source="seed",
                    evidence_ids=ctx_evidence[(prev_w, form, best_ctx_lemma)][:10],
                )
            )
    return lexicon, contextual


def lemmatize_with_resource(
    form: str,
    prev_word: str,
    resource: ResourceSnapshot,
    *,
    attested_vocab: Mapping[str, int] | None = None,
    use_lexicon: bool = True,
    token_id: str = "",
    gold_lemma: str | None = None,
    min_corpus_freq: int = 1,
) -> PredictionTrace:
    """Composable deterministic lemmatizer backed by a ResourceSnapshot.

    Execution order:
      1. Contextual lexicon override `(prev_word, form) -> lemma`
      2. Direct lexicon lookup `form -> lemma`
      3. Prefix (initial mutation) rule -> post-mutation lexicon lookup
      4. Suffix/stem inflection rule (skipped if current form is already an attested known lemma)
      5. Identity fallback
    """
    lexicon = resource.lexicon if use_lexicon else {}
    known_lemmas = {e.lemma for e in lexicon.values()} if use_lexicon else set()

    # 1. Contextual lexicon override
    if use_lexicon and resource.contextual_lexicon:
        for entry in resource.contextual_lexicon:
            if entry.form == form and entry.prev_word == prev_word:
                pred = entry.lemma
                return PredictionTrace(
                    id=token_id,
                    form=form,
                    prev_word=prev_word,
                    predicted_lemma=pred,
                    gold_lemma=gold_lemma,
                    correct=(pred == gold_lemma) if gold_lemma is not None else None,
                    method="contextual_lexicon",
                    applied_rules=[],
                    intermediate_forms=[form, pred],
                )

    # 2. Direct form lexicon lookup
    if use_lexicon and form in lexicon:
        pred = lexicon[form].lemma
        return PredictionTrace(
            id=token_id,
            form=form,
            prev_word=prev_word,
            predicted_lemma=pred,
            gold_lemma=gold_lemma,
            correct=(pred == gold_lemma) if gold_lemma is not None else None,
            method="lexicon",
            applied_rules=[],
            intermediate_forms=[form] if pred == form else [form, pred],
        )

    current = form
    applied_rules: list[str] = []
    intermediates = [form]
    prefix_fired = False
    suffix_fired = False

    prefix_rules = resource.active_rules("prefix")
    suffix_rules = resource.active_rules("suffix")

    # 3. Stage A: initial mutation (prefix) rule
    for rule in prefix_rules:
        cand = apply_morph_rule(
            current,
            rule,
            prev_word=prev_word,
            lexicon=lexicon,
            known_lemmas=known_lemmas,
            attested_vocab=attested_vocab,
            min_corpus_freq=min_corpus_freq,
        )
        if cand is not None:
            current = cand
            prefix_fired = True
            applied_rules.append(rule.id)
            intermediates.append(current)
            break

    # Post-mutation lexicon check (resolves composed forms like mbliana -> bliana -> bliain)
    if prefix_fired and use_lexicon and current in lexicon:
        pred = lexicon[current].lemma
        if pred != current:
            intermediates.append(pred)
        return PredictionTrace(
            id=token_id,
            form=form,
            prev_word=prev_word,
            predicted_lemma=pred,
            gold_lemma=gold_lemma,
            correct=(pred == gold_lemma) if gold_lemma is not None else None,
            method="prefix_then_lexicon",
            applied_rules=applied_rules,
            intermediate_forms=intermediates,
        )

    # 4. Stage B: suffix/stem inflection rule (protect already-known base lemmas)
    if current not in known_lemmas:
        for rule in suffix_rules:
            cand = apply_morph_rule(
                current,
                rule,
                prev_word=prev_word,
                lexicon=lexicon,
                known_lemmas=known_lemmas,
                attested_vocab=attested_vocab,
                min_corpus_freq=min_corpus_freq,
            )
            if cand is not None:
                current = cand
                suffix_fired = True
                applied_rules.append(rule.id)
                intermediates.append(current)
                break

    if prefix_fired and suffix_fired:
        method = "prefix_and_suffix"
    elif prefix_fired:
        method = "prefix_rule"
    elif suffix_fired:
        method = "suffix_rule"
    else:
        method = "identity"

    return PredictionTrace(
        id=token_id,
        form=form,
        prev_word=prev_word,
        predicted_lemma=current,
        gold_lemma=gold_lemma,
        correct=(current == gold_lemma) if gold_lemma is not None else None,
        method=method,
        applied_rules=applied_rules,
        intermediate_forms=intermediates,
    )


def validate_candidate_rule(
    candidate: MorphRule,
    existing_rules: list[MorphRule],
    seed_nouns: list[PublicNounExample],
    *,
    attested_vocab: Mapping[str, int] | None = None,
    corpus_sample_limit: int = 200,
    min_corpus_freq: int = 1,
) -> tuple[bool, str, RuleValidation]:
    """Deterministically validate a candidate MorphRule on seed + unlabelled raw corpus.

    Evaluates incremental seed impact WITH EMPTY LEXICON (`use_lexicon=False`) so rules must
    genuinely generalize rather than being masked by memorized seed lookup.
    Also measures unlabelled corpus attestation rate to catch over-generalizations (e.g. `g -> ''`).
    """
    if not _regex_valid(candidate.right_context_regex) or not _regex_valid(candidate.left_context_regex):
        return False, "Invalid regular expression in context constraint.", RuleValidation()

    if candidate.old == candidate.new:
        return False, "No-op rule (old == new).", RuleValidation()

    before_res = ResourceSnapshot(name="before", rules=list(existing_rules))
    after_res = ResourceSnapshot(
        name="after",
        rules=list(existing_rules) + [candidate.model_copy(update={"status": "accepted"})],
    )

    wins: list[PublicNounExample] = []
    losses: list[PublicNounExample] = []

    for ex in seed_nouns:
        before_pred = lemmatize_with_resource(
            ex.form,
            ex.prev_word,
            before_res,
            attested_vocab=attested_vocab,
            use_lexicon=False,
            min_corpus_freq=min_corpus_freq,
        ).predicted_lemma
        after_pred = lemmatize_with_resource(
            ex.form,
            ex.prev_word,
            after_res,
            attested_vocab=attested_vocab,
            use_lexicon=False,
            min_corpus_freq=min_corpus_freq,
        ).predicted_lemma

        if before_pred != after_pred:
            if after_pred == ex.lemma:
                wins.append(ex)
            elif before_pred == ex.lemma:
                losses.append(ex)

    # Check raw unlabelled corpus attestation (ignoring rule.require_corpus_attestation during probe
    # so we measure raw precision of the affix pattern itself!)
    checked = 0
    hits = 0
    samples: list[tuple[str, str, bool]] = []
    if attested_vocab:
        probe_rule = candidate.model_copy(update={"require_corpus_attestation": False, "prev_words": []})
        # Check most frequent matching raw surface forms in the unlabelled corpus
        for raw_word, _freq in Counter(attested_vocab).most_common():
            if checked >= corpus_sample_limit:
                break
            transformed = apply_morph_rule(raw_word, probe_rule)
            if transformed is None:
                continue
            checked += 1
            hit = attested_vocab.get(transformed, 0) >= min_corpus_freq
            if hit:
                hits += 1
            if len(samples) < 12:
                samples.append((raw_word, transformed, hit))

    att_rate = (hits / checked) if checked > 0 else 0.0
    val = RuleValidation(
        seed_corrected=len(wins),
        seed_broken=len(losses),
        distinct_lemmas_fixed=len({w.lemma for w in wins}),
        corpus_candidates_checked=checked,
        corpus_attested_hits=hits,
        corpus_attestation_rate=round(att_rate, 4),
        evidence_ids=[w.id for w in wins],
        counterexample_ids=[l.id for l in losses],
        sample_corpus_transformations=samples,
    )

    if val.distinct_lemmas_fixed < 2:
        return False, f"Fixes fewer than 2 distinct seed lemmas ({val.distinct_lemmas_fixed}).", val
    if val.seed_corrected <= val.seed_broken:
        return (
            False,
            f"Does not improve net seed accuracy (corrected={val.seed_corrected}, broken={val.seed_broken}).",
            val,
        )
    return True, "Valid rule with net positive seed impact.", val
