"""Shared fieldwork tool layer backing both the FastAPI service and MCP server.

Strictly accesses ONLY permitted induction data (`seed_nouns` and `unlabelled_vocab` /
`unlabelled_sentences`). Never reads dev or test labels.
"""

from __future__ import annotations

from collections import Counter
import re
from typing import Any, Literal

from irish_agent.data import DatasetBundle
from irish_agent.morphology import (
    apply_morph_rule,
    build_seed_lexicon,
    lemmatize_with_resource,
    validate_candidate_rule,
)
from irish_agent.schemas import MorphRule, ResourceSnapshot, RuleValidation
from irish_agent.store import ResourceStore


class FieldworkToolkit:
    """Stateful, leakage-free morphological fieldwork tools over permitted data."""

    def __init__(
        self,
        bundle: DatasetBundle,
        store: ResourceStore,
        *,
        allow_corpus_track: bool = True,
        enable_linguistic_validation: bool = True,
        enable_persistence: bool = True,
    ):
        # Store ONLY permitted induction data; never keep references to dev_nouns!
        self._seed_nouns = list(bundle.seed_nouns)
        self._unlabelled_vocab: Counter[str] = Counter(bundle.unlabelled_vocab)
        self._unlabelled_bigrams: Counter[tuple[str, str]] = Counter(bundle.unlabelled_bigrams)
        self._unlabelled_sentences = list(bundle.unlabelled_sentences)
        self.store = store
        self.allow_corpus_track = allow_corpus_track
        self.enable_linguistic_validation = enable_linguistic_validation
        self.enable_persistence = enable_persistence

        # Initialize seed lexicon in store if empty
        if not self.store.resource.lexicon:
            lex, ctx_lex = build_seed_lexicon(self._seed_nouns)
            self.store.resource = self.store.resource.model_copy(
                update={"lexicon": lex, "contextual_lexicon": ctx_lex}
            )
            self.store._persist_snapshot()

        # Precompute sorted vocab by descending frequency for fast corpus probes
        self._vocab_by_freq = self._unlabelled_vocab.most_common()

    @property
    def resource(self) -> ResourceSnapshot:
        return self.store.resource

    # ------------------------------------------------------------------
    # Tool 1: get_seed_summary
    # ------------------------------------------------------------------
    def get_seed_summary(self) -> dict[str, Any]:
        """Summarize seed coverage, residual rule-only errors, and active/rejected rule counts."""
        res = self.resource
        total = len(self._seed_nouns)
        rule_only_correct = 0
        residual_count = 0
        prefix_err_heads: Counter[str] = Counter()
        suffix_err_tails: Counter[str] = Counter()

        for ex in self._seed_nouns:
            pred = lemmatize_with_resource(
                ex.form,
                ex.prev_word,
                res,
                attested_vocab=self._unlabelled_vocab,
                use_lexicon=False,
            ).predicted_lemma
            if pred == ex.lemma:
                rule_only_correct += 1
            else:
                residual_count += 1
                if ex.form[:2] != ex.lemma[:2] and len(ex.form) >= 2:
                    prefix_err_heads[ex.form[:2]] += 1
                if ex.form[-2:] != ex.lemma[-2:] and len(ex.form) >= 2:
                    suffix_err_tails[ex.form[-2:]] += 1

        return {
            "resource_version": res.version,
            "seed_noun_tokens": total,
            "rule_only_seed_correct": rule_only_correct,
            "rule_only_seed_accuracy": round(rule_only_correct / total, 4) if total else 0.0,
            "residual_error_count": residual_count,
            "active_rules_count": len(res.active_rules()),
            "rejected_rules_count": len(res.rejected_rules),
            "unlabelled_corpus_sentences": len(self._unlabelled_sentences),
            "unlabelled_vocab_types": len(self._unlabelled_vocab),
            "top_unexplained_prefix_starts": prefix_err_heads.most_common(12),
            "top_unexplained_suffix_endings": suffix_err_tails.most_common(12),
        }

    # ------------------------------------------------------------------
    # Tool 2: inspect_residual_errors
    # ------------------------------------------------------------------
    def inspect_residual_errors(
        self,
        *,
        pattern: str | None = None,
        side: Literal["prefix", "suffix", "any"] = "any",
        offset: int = 0,
        limit: int = 25,
    ) -> dict[str, Any]:
        """Return ONLY seed examples not yet solved by the current active rules (empty lexicon)."""
        res = self.resource
        limit = max(1, min(limit, 50))
        residuals: list[dict[str, Any]] = []

        for ex in self._seed_nouns:
            pred_trace = lemmatize_with_resource(
                ex.form,
                ex.prev_word,
                res,
                attested_vocab=self._unlabelled_vocab,
                use_lexicon=False,
            )
            if pred_trace.predicted_lemma == ex.lemma:
                continue
            if pattern:
                if side == "prefix" and not ex.form.startswith(pattern):
                    continue
                if side == "suffix" and not ex.form.endswith(pattern):
                    continue
                if side == "any" and pattern not in ex.form:
                    continue
            residuals.append(
                {
                    "id": ex.id,
                    "form": ex.form,
                    "lemma": ex.lemma,
                    "prev_word": ex.prev_word,
                    "current_rule_pred": pred_trace.predicted_lemma,
                    "applied_rules": pred_trace.applied_rules,
                }
            )

        page = residuals[offset : offset + limit]
        return {
            "total_matching_residuals": len(residuals),
            "offset": offset,
            "returned": len(page),
            "examples": page,
        }

    # ------------------------------------------------------------------
    # Tool 3: search_unlabelled_corpus
    # ------------------------------------------------------------------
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
        """Probe raw unlabelled Irish text for affix patterns & corpus attestation rates."""
        if not pattern:
            return {"error": "pattern must be non-empty"}
        limit = max(1, min(limit, 40))

        # Validate optional regex safely
        if right_context_regex:
            try:
                re.compile(right_context_regex)
            except re.error as exc:
                return {"error": f"Invalid right_context_regex: {exc}"}

        matches: list[dict[str, Any]] = []
        checked = 0
        attested_hits = 0

        if prev_word:
            # Search bigrams (prev_word, word) in raw unlabelled corpus
            candidates = [
                (w, freq)
                for (pw, w), freq in self._unlabelled_bigrams.most_common()
                if pw == prev_word.lower()
            ]
        else:
            candidates = self._vocab_by_freq

        for word, freq in candidates:
            if side == "prefix":
                if not word.startswith(pattern):
                    continue
                rem = word[len(pattern) :]
                if len(rem) < min_stem_len:
                    continue
                if right_context_regex and not re.match(right_context_regex, rem):
                    continue
                transformed = (replacement + rem) if replacement is not None else None
            else:
                if not word.endswith(pattern):
                    continue
                stem = word[: -len(pattern)]
                if len(stem) < min_stem_len:
                    continue
                transformed = (stem + replacement) if replacement is not None else None

            checked += 1
            attested_freq = (
                self._unlabelled_vocab.get(transformed, 0) if transformed is not None else None
            )
            if attested_freq is not None and attested_freq > 0:
                attested_hits += 1

            if len(matches) < limit:
                entry: dict[str, Any] = {"form": word, "corpus_freq": freq}
                if transformed is not None:
                    entry["transformed"] = transformed
                    entry["transformed_corpus_freq"] = attested_freq
                    entry["attested"] = bool(attested_freq and attested_freq > 0)
                matches.append(entry)
            if checked >= 300:
                break

        result: dict[str, Any] = {
            "pattern": pattern,
            "side": side,
            "prev_word": prev_word,
            "checked_types": checked,
            "samples": matches,
        }
        if replacement is not None:
            result["replacement"] = replacement
            result["attested_hits"] = attested_hits
            result["attestation_rate"] = round(attested_hits / checked, 4) if checked > 0 else 0.0
        return result

    # ------------------------------------------------------------------
    # Tool 4: inspect_resource
    # ------------------------------------------------------------------
    def inspect_resource(self, *, include_rejected: bool = True) -> dict[str, Any]:
        """Inspect active rules, optionally rejected rules, and lexicon statistics."""
        res = self.resource
        active = [
            {
                "id": r.id,
                "kind": r.kind,
                "old": r.old,
                "new": r.new,
                "right_context_regex": r.right_context_regex,
                "left_context_regex": r.left_context_regex,
                "prev_words": r.prev_words,
                "min_stem_len": r.min_stem_len,
                "require_corpus_attestation": r.require_corpus_attestation,
                "priority": r.priority,
                "seed_corrected": r.validation.seed_corrected,
                "seed_broken": r.validation.seed_broken,
                "corpus_attestation_rate": r.validation.corpus_attestation_rate,
                "rationale": r.rationale,
            }
            for r in res.active_rules()
        ]
        out: dict[str, Any] = {
            "version": res.version,
            "lexicon_size": len(res.lexicon),
            "contextual_lexicon_size": len(res.contextual_lexicon),
            "active_rules": active,
        }
        if include_rejected:
            out["rejected_rules"] = [
                {
                    "id": r.id,
                    "kind": r.kind,
                    "old": r.old,
                    "new": r.new,
                    "seed_corrected": r.validation.seed_corrected,
                    "seed_broken": r.validation.seed_broken,
                    "corpus_attestation_rate": r.validation.corpus_attestation_rate,
                    "rationale": r.rationale,
                }
                for r in res.rejected_rules[-25:]
            ]
        return out

    # ------------------------------------------------------------------
    # Tool 5: validate_rule (dry run)
    # ------------------------------------------------------------------
    def _evaluate_candidate(
        self,
        candidate: MorphRule,
        *,
        supersede_id: str | None = None,
    ) -> tuple[bool, str, RuleValidation, list[dict[str, Any]], list[dict[str, Any]]]:
        existing = [
            r
            for r in self.resource.active_rules()
            if not (supersede_id and r.id == supersede_id)
        ]

        # Check duplicate active rule signature (also block redundant narrower copies of an active (kind, old, new))
        for r in existing:
            if r.kind == candidate.kind and r.old == candidate.old and r.new == candidate.new:
                return False, f"Duplicate of existing active rule '{r.id}'.", RuleValidation(), [], []

        ok_seed, msg_seed, val = validate_candidate_rule(
            candidate,
            existing,
            self._seed_nouns,
            attested_vocab=self._unlabelled_vocab,
        )

        # Gather human-readable evidence & counterexample snippets for agent reasoning
        seed_by_id = {ex.id: ex for ex in self._seed_nouns}
        win_samples = [
            {
                "id": eid,
                "form": seed_by_id[eid].form,
                "lemma": seed_by_id[eid].lemma,
                "prev_word": seed_by_id[eid].prev_word,
            }
            for eid in val.evidence_ids[:8]
            if eid in seed_by_id
        ]
        loss_samples = [
            {
                "id": eid,
                "form": seed_by_id[eid].form,
                "lemma": seed_by_id[eid].lemma,
                "prev_word": seed_by_id[eid].prev_word,
            }
            for eid in val.counterexample_ids[:8]
            if eid in seed_by_id
        ]

        if not self.enable_linguistic_validation:
            # Ablation mode: schema-only validation (still rejects invalid regex or no-op)
            if candidate.old == candidate.new:
                return False, "No-op rule.", val, win_samples, loss_samples
            return True, "Accepted under schema-only ablation (linguistic validator disabled).", val, win_samples, loss_samples

        # Track A: Seed-verified rule (precision >= 80% + over-generalization guard via unlabelled corpus!)
        if ok_seed:
            total_impact = val.seed_corrected + val.seed_broken
            precision = (val.seed_corrected / total_impact) if total_impact > 0 else 0.0
            if precision < 0.80:
                return (
                    False,
                    (
                        f"Rejected for low seed precision ({precision:.1%}: {val.seed_corrected} corrected, "
                        f"{val.seed_broken} broken). Refine with right/left context, prev_words, "
                        "or require_corpus_attestation=true."
                    ),
                    val,
                    win_samples,
                    loss_samples,
                )
            if (
                not candidate.require_corpus_attestation
                and val.corpus_candidates_checked >= 15
                and val.corpus_attestation_rate < 0.25
            ):
                return (
                    False,
                    (
                        f"Rejected for low unlabelled corpus attestation ({val.corpus_attestation_rate:.2f} "
                        f"across {val.corpus_candidates_checked} forms). Add right/left context, prev_words, "
                        "or set require_corpus_attestation=true."
                    ),
                    val,
                    win_samples,
                    loss_samples,
                )
            return True, "Accepted via Track A (seed-verified + corpus check).", val, win_samples, loss_samples

        # Track B: Unlabelled-corpus-verified rare rule (0 seed regressions, high corpus attestation!)
        if self.allow_corpus_track and val.seed_broken == 0:
            if candidate.kind == "prefix":
                # Also compute context-aware corpus probe if prev_words or right_context_regex is specified
                hits, checked, rate = self._context_corpus_probe(candidate)
                val = val.model_copy(
                    update={
                        "corpus_candidates_checked": checked,
                        "corpus_attested_hits": hits,
                        "corpus_attestation_rate": round(rate, 4),
                    }
                )
                if hits >= 8 and rate >= 0.45:
                    return (
                        True,
                        (
                            f"Accepted via Track B (corpus-verified rare prefix rule: "
                            f"{hits}/{checked} attested = {rate:.2f}, 0 seed regressions)."
                        ),
                        val,
                        win_samples,
                        loss_samples,
                    )
            elif candidate.kind == "suffix" and candidate.require_corpus_attestation:
                if val.seed_corrected >= 1 and val.corpus_attested_hits >= 15 and val.corpus_attestation_rate >= 0.35:
                    return (
                        True,
                        (
                            f"Accepted via Track B (corpus-guarded suffix rule: "
                            f"{val.corpus_attested_hits}/{val.corpus_candidates_checked} attested, 0 seed regressions)."
                        ),
                        val,
                        win_samples,
                        loss_samples,
                    )

        return False, msg_seed, val, win_samples, loss_samples

    def _context_corpus_probe(self, rule: MorphRule) -> tuple[int, int, float]:
        """Measure attestation rate honoring right_context_regex and prev_words on raw corpus."""
        probe = rule.model_copy(update={"require_corpus_attestation": False})
        checked = 0
        hits = 0
        if rule.prev_words:
            pw_set = {w.lower() for w in rule.prev_words}
            seen_words: set[str] = set()
            for (pw, word), _freq in self._unlabelled_bigrams.most_common():
                if pw not in pw_set or word in seen_words:
                    continue
                out = apply_morph_rule(word, probe, prev_word=pw)
                if out is None:
                    continue
                seen_words.add(word)
                checked += 1
                if self._unlabelled_vocab.get(out, 0) >= 1:
                    hits += 1
                if checked >= 200:
                    break
        else:
            for word, _freq in self._vocab_by_freq:
                out = apply_morph_rule(word, probe)
                if out is None:
                    continue
                checked += 1
                if self._unlabelled_vocab.get(out, 0) >= 1:
                    hits += 1
                if checked >= 200:
                    break
        rate = (hits / checked) if checked > 0 else 0.0
        return hits, checked, rate

    def validate_rule(
        self,
        *,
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
    ) -> dict[str, Any]:
        """Dry-run validation of a proposed rule against seed and raw unlabelled corpus."""
        cand = MorphRule(
            id=f"cand_{kind}_{old}_{new or 'empty'}",
            kind=kind,
            old=old.lower(),
            new=new.lower(),
            right_context_regex=right_context_regex,
            left_context_regex=left_context_regex,
            prev_words=[w.lower() for w in (prev_words or [])],
            min_stem_len=min_stem_len,
            require_corpus_attestation=require_corpus_attestation,
            priority=priority,
        )
        accepted, reason, val, wins, losses = self._evaluate_candidate(cand, supersede_id=supersede_id)
        return {
            "would_accept": accepted,
            "reason": reason,
            "seed_corrected": val.seed_corrected,
            "seed_broken": val.seed_broken,
            "distinct_lemmas_fixed": val.distinct_lemmas_fixed,
            "corpus_candidates_checked": val.corpus_candidates_checked,
            "corpus_attested_hits": val.corpus_attested_hits,
            "corpus_attestation_rate": val.corpus_attestation_rate,
            "win_samples": wins,
            "loss_samples": losses,
            "corpus_samples": [
                {"form": f, "transformed": t, "attested": ok}
                for f, t, ok in val.sample_corpus_transformations[:10]
            ],
        }

    # ------------------------------------------------------------------
    # Tool 6: save_or_revise_rule
    # ------------------------------------------------------------------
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
        """Validate and persist a candidate rule (recording both accepted and rejected hypotheses)."""
        next_idx = len(self.resource.rules) + len(self.resource.rejected_rules) + 1
        safe_old = re.sub(r"[^a-zA-ZáéíóúÁÉÍÓÚ0-9_-]", "", old.lower()) or "x"
        safe_new = re.sub(r"[^a-zA-ZáéíóúÁÉÍÓÚ0-9_-]", "", new.lower()) or "empty"
        rule_id = f"r{next_idx:03d}_{kind[:4]}_{safe_old}_{safe_new}"

        cand = MorphRule(
            id=rule_id,
            kind=kind,
            old=old.lower(),
            new=new.lower(),
            right_context_regex=right_context_regex,
            left_context_regex=left_context_regex,
            prev_words=[w.lower() for w in (prev_words or [])],
            min_stem_len=min_stem_len,
            require_corpus_attestation=require_corpus_attestation,
            priority=priority,
            rationale=rationale,
            produced_by=produced_by or {},
        )
        accepted, reason, val, wins, losses = self._evaluate_candidate(cand, supersede_id=supersede_id)
        cand = cand.model_copy(update={"validation": val})

        if self.enable_persistence:
            if accepted:
                self.store.add_accepted_rule(cand, supersede_id=supersede_id)
            else:
                self.store.add_rejected_rule(
                    cand.model_copy(update={"rationale": f"{rationale} [Rejected: {reason}]".strip()})
                )

        return {
            "accepted": accepted,
            "rule_id": rule_id,
            "reason": reason,
            "resource_version": self.resource.version,
            "seed_corrected": val.seed_corrected,
            "seed_broken": val.seed_broken,
            "distinct_lemmas_fixed": val.distinct_lemmas_fixed,
            "corpus_attestation_rate": val.corpus_attestation_rate,
            "win_samples": wins,
            "loss_samples": losses,
        }

    # ------------------------------------------------------------------
    # Tool 7: supersede_rule
    # ------------------------------------------------------------------
    def supersede_rule(self, *, rule_id: str, reason: str = "") -> dict[str, Any]:
        """Deactivate/supersede an existing rule if it causes regressions."""
        ok, res = self.store.supersede_rule(rule_id, reason=reason)
        return {
            "superseded": ok,
            "rule_id": rule_id,
            "resource_version": res.version,
        }

    # ------------------------------------------------------------------
    # Tool 8: mine_residual_patterns (helper pattern-mining tool over seed residuals)
    # ------------------------------------------------------------------
    def mine_residual_patterns(
        self,
        *,
        kind: Literal["prefix", "suffix"] = "prefix",
        top_k: int = 12,
        use_active_rules: bool = True,
    ) -> dict[str, Any]:
        """Group still-unexplained seed pairs by candidate prefix or suffix edits."""
        res = self.resource if use_active_rules else ResourceSnapshot(name="empty")
        seen_pairs = (
            {
                (r.old, r.new)
                for r in (list(res.active_rules(kind)) + [x for x in res.rejected_rules if x.kind == kind])
            }
            if use_active_rules
            else set()
        )
        counts: Counter[tuple[str, str]] = Counter()
        samples: dict[tuple[str, str], list[str]] = {}

        for ex in self._seed_nouns:
            pred = lemmatize_with_resource(
                ex.form,
                ex.prev_word,
                res,
                attested_vocab=self._unlabelled_vocab,
                use_lexicon=False,
            ).predicted_lemma
            if pred == ex.lemma:
                continue

            if kind == "prefix":
                i = 0
                while i < len(ex.form) and i < len(ex.lemma) and ex.form[-(i + 1)] == ex.lemma[-(i + 1)]:
                    i += 1
                if i < 2:
                    continue
                old = ex.form[: len(ex.form) - i]
                new = ex.lemma[: len(ex.lemma) - i]
                if not old or old == new or max(len(old), len(new)) > 4:
                    continue
                # Preserve 1 right-context char for pure deletions (e.g. g+c -> c)
                if new == "" and i >= 3 and not old.endswith("-") and len(old) <= 3:
                    rc = ex.lemma[0]
                    key = (old + rc, rc)
                else:
                    key = (old, new)
            else:
                j = 0
                while j < len(ex.form) and j < len(ex.lemma) and ex.form[j] == ex.lemma[j]:
                    j += 1
                if j < 2:
                    continue
                old = ex.form[j:]
                new = ex.lemma[j:]
                if not old or old == new or len(old) > 6 or len(new) > 4:
                    continue
                key = (old, new)

            counts[key] += 1
            samples.setdefault(key, [])
            if len(samples[key]) < 4:
                samples[key].append(f"{ex.prev_word} {ex.form}->{ex.lemma}")

        patterns = [
            {"old": old, "new": new, "residual_count": cnt, "examples": samples[(old, new)]}
            for (old, new), cnt in counts.most_common()
            if (old, new) not in seen_pairs
        ][: max(1, min(top_k, 25))]
        return {"kind": kind, "candidate_patterns": patterns}

    def mine_unlabelled_prefix_candidates(self, *, top_k: int = 8) -> list[dict[str, Any]]:
        """Unsupervised distributional scan on raw unlabelled text for rare prefix mutations."""
        seen = {
            (r.old, r.new)
            for r in (list(self.resource.active_rules("prefix")) + [x for x in self.resource.rejected_rules if x.kind == "prefix"])
        }
        hits: Counter[tuple[str, str]] = Counter()
        totals: Counter[tuple[str, str]] = Counter()
        examples: dict[tuple[str, str], list[str]] = {}
        vowels = set("aeiouáéíóú")

        for w, freq in self._vocab_by_freq:
            if freq < 2 or len(w) < 5 or not w[0].isalpha():
                continue
            cands: list[tuple[str, str]] = []
            if w[1] == "-":
                cands.append((w[:2], ""))
            elif w[0] == "h" and w[1] in vowels:
                cands.append(("h", ""))
            else:
                cands.append((w[:2], w[0]))
                cands.append((w[:2], w[1]))

            for old, new in cands:
                if (old, new) in seen:
                    continue
                rem = w[len(old) :]
                if len(rem) < 3:
                    continue
                target = new + rem
                totals[(old, new)] += 1
                if self._unlabelled_vocab.get(target, 0) >= 3:
                    hits[(old, new)] += 1
                    examples.setdefault((old, new), [])
                    if len(examples[(old, new)]) < 3:
                        examples[(old, new)].append(f"{w}->{target}")

        ranked = []
        for (old, new), h in hits.items():
            t = totals[(old, new)]
            rate = h / t
            if h >= 6 and rate >= 0.40:
                ranked.append(
                    {
                        "old": old,
                        "new": new,
                        "attestation_rate": round(rate, 2),
                        "attested_pairs": h,
                        "checked": t,
                        "examples": examples[(old, new)],
                    }
                )
        ranked.sort(key=lambda x: (-x["attestation_rate"], -x["attested_pairs"]))
        return ranked[:top_k]
