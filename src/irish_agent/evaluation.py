"""Publication-grade evaluation harness with generalization strata, categories, and bootstrap CIs."""

from __future__ import annotations

from collections import defaultdict
import random
from typing import Any

from irish_agent.schemas import EvalNounExample, EvalReport, PredictionTrace, StratumMetrics


def _stratum(correct: int, total: int) -> StratumMetrics:
    return StratumMetrics(
        total=total,
        correct=correct,
        accuracy=round(correct / total, 4) if total > 0 else 0.0,
    )


def _sentence_bootstrap_ci(
    examples: list[EvalNounExample],
    correct_flags: list[bool],
    *,
    n_bootstrap: int = 1000,
    seed: int = 12345,
) -> tuple[float, float]:
    """Cluster bootstrap 95% CI resampled at the sentence level."""
    by_sent: dict[str, list[bool]] = defaultdict(list)
    for ex, ok in zip(examples, correct_flags):
        by_sent[ex.sent_id].append(ok)
    sent_clusters = list(by_sent.values())
    if not sent_clusters:
        return (0.0, 0.0)
    if len(sent_clusters) == 1:
        acc = sum(sent_clusters[0]) / len(sent_clusters[0])
        return (round(acc, 4), round(acc, 4))

    rng = random.Random(seed)
    n = len(sent_clusters)
    accs: list[float] = []
    for _ in range(n_bootstrap):
        tot = 0
        cor = 0
        for _ in range(n):
            cluster = sent_clusters[rng.randrange(n)]
            tot += len(cluster)
            cor += sum(cluster)
        accs.append(cor / tot if tot else 0.0)
    accs.sort()
    lo = accs[int(0.025 * n_bootstrap)]
    hi = accs[min(n_bootstrap - 1, int(0.975 * n_bootstrap))]
    return (round(lo, 4), round(hi, 4))


def evaluate_predictions(
    examples: list[EvalNounExample],
    predictions: list[PredictionTrace],
    *,
    seed_forms: set[str],
    seed_lemmas: set[str],
    system_name: str,
    split_name: str,
    metadata: dict[str, Any] | None = None,
    n_bootstrap: int = 1000,
) -> EvalReport:
    """Compute micro, macro, stratified, and sentence-bootstrapped metrics."""
    if len(examples) != len(predictions):
        raise ValueError(f"Length mismatch: {len(examples)} examples vs {len(predictions)} predictions")

    pred_by_id = {p.id: p for p in predictions}
    aligned_preds: list[PredictionTrace] = []
    for ex in examples:
        if ex.id not in pred_by_id:
            raise ValueError(f"Missing prediction for token id {ex.id}")
        aligned_preds.append(pred_by_id[ex.id])

    correct_flags = [p.predicted_lemma == ex.lemma for ex, p in zip(examples, aligned_preds)]
    total = len(examples)
    correct = sum(correct_flags)

    # Deduplicated (excluding train∩dev overlap sentences)
    dedup_pairs = [(ex, ok) for ex, ok in zip(examples, correct_flags) if not ex.is_duplicate_of_train]
    dedup_total = len(dedup_pairs)
    dedup_correct = sum(ok for _, ok in dedup_pairs)

    # Unique form type accuracy & lemma macro accuracy
    by_form: dict[str, list[bool]] = defaultdict(list)
    by_lemma: dict[str, list[bool]] = defaultdict(list)
    for ex, ok in zip(examples, correct_flags):
        by_form[ex.form].append(ok)
        by_lemma[ex.lemma].append(ok)

    type_acc = sum(sum(v) / len(v) for v in by_form.values()) / len(by_form) if by_form else 0.0
    lemma_macro_acc = sum(sum(v) / len(v) for v in by_lemma.values()) / len(by_lemma) if by_lemma else 0.0

    # Generalization strata
    gen_buckets: dict[str, list[bool]] = defaultdict(list)
    for ex, ok in zip(examples, correct_flags):
        if ex.form in seed_forms:
            gen_buckets["seen_form"].append(ok)
        else:
            gen_buckets["all_unseen_forms"].append(ok)
            if ex.lemma in seed_lemmas:
                gen_buckets["unseen_form_seen_lemma"].append(ok)
            else:
                gen_buckets["unseen_lemma"].append(ok)

    by_gen = {
        k: _stratum(sum(gen_buckets[k]), len(gen_buckets[k]))
        for k in ("seen_form", "all_unseen_forms", "unseen_form_seen_lemma", "unseen_lemma")
        if k in gen_buckets
    }

    # Diagnostic morphological categories
    cat_buckets: dict[str, list[bool]] = defaultdict(list)
    for ex, ok in zip(examples, correct_flags):
        cat_buckets[ex.category].append(ok)
    by_cat = {
        k: _stratum(sum(v), len(v))
        for k, v in sorted(cat_buckets.items(), key=lambda kv: -len(kv[1]))
    }

    # Method attribution
    method_buckets: dict[str, list[bool]] = defaultdict(list)
    for p, ok in zip(aligned_preds, correct_flags):
        method_buckets[p.method].append(ok)
    by_method = {
        k: _stratum(sum(v), len(v))
        for k, v in sorted(method_buckets.items(), key=lambda kv: -len(kv[1]))
    }

    ci_95 = _sentence_bootstrap_ci(examples, correct_flags, n_bootstrap=n_bootstrap)

    return EvalReport(
        system_name=system_name,
        split_name=split_name,
        total_tokens=total,
        correct_tokens=correct,
        token_accuracy=round(correct / total, 4) if total else 0.0,
        dedup_total_tokens=dedup_total,
        dedup_correct_tokens=dedup_correct,
        dedup_token_accuracy=round(dedup_correct / dedup_total, 4) if dedup_total else 0.0,
        unique_form_type_accuracy=round(type_acc, 4),
        lemma_macro_accuracy=round(lemma_macro_acc, 4),
        bootstrap_ci_95=ci_95,
        by_generalization=by_gen,
        by_category=by_cat,
        by_method=by_method,
        metadata=metadata or {},
    )


def paired_sentence_bootstrap(
    examples: list[EvalNounExample],
    preds_a: list[PredictionTrace],
    preds_b: list[PredictionTrace],
    *,
    n_bootstrap: int = 1000,
    seed: int = 12345,
) -> dict[str, Any]:
    """Paired sentence-level bootstrap comparing system B minus system A."""
    map_a = {p.id: p.predicted_lemma for p in preds_a}
    map_b = {p.id: p.predicted_lemma for p in preds_b}

    by_sent: dict[str, list[tuple[bool, bool]]] = defaultdict(list)
    b_fixes_a = 0
    b_breaks_a = 0
    for ex in examples:
        ok_a = map_a[ex.id] == ex.lemma
        ok_b = map_b[ex.id] == ex.lemma
        by_sent[ex.sent_id].append((ok_a, ok_b))
        if ok_b and not ok_a:
            b_fixes_a += 1
        elif ok_a and not ok_b:
            b_breaks_a += 1

    clusters = list(by_sent.values())
    n = len(clusters)
    tot_all = sum(len(c) for c in clusters)
    acc_a = sum(a for c in clusters for a, _ in c) / tot_all if tot_all else 0.0
    acc_b = sum(b for c in clusters for _, b in c) / tot_all if tot_all else 0.0
    obs_delta = acc_b - acc_a

    rng = random.Random(seed)
    deltas: list[float] = []
    for _ in range(n_bootstrap):
        tot = 0
        ca = 0
        cb = 0
        for _ in range(n):
            c = clusters[rng.randrange(n)]
            tot += len(c)
            for a, b in c:
                ca += a
                cb += b
        deltas.append((cb - ca) / tot if tot else 0.0)
    deltas.sort()
    lo = deltas[int(0.025 * n_bootstrap)]
    hi = deltas[min(n_bootstrap - 1, int(0.975 * n_bootstrap))]
    # Two-sided sign proportion
    neg = sum(1 for d in deltas if d <= 0.0) / n_bootstrap
    pos = sum(1 for d in deltas if d >= 0.0) / n_bootstrap
    p_two_sided = min(1.0, 2.0 * min(neg, pos))

    return {
        "acc_a": round(acc_a, 4),
        "acc_b": round(acc_b, 4),
        "delta": round(obs_delta, 4),
        "delta_ci_95": [round(lo, 4), round(hi, 4)],
        "p_value_bootstrap": round(p_two_sided, 4),
        "b_fixes_a": b_fixes_a,
        "b_breaks_a": b_breaks_a,
    }


def format_comparison_markdown(reports: list[EvalReport]) -> str:
    """Format a list of EvalReports into a clean Markdown comparison table."""
    lines = [
        "| System | Split | Token Acc (95% CI) | Dedup Acc | Lemma Macro | Unseen Forms | Unseen Lemmas |",
        "| --- | --- | --- | --- | --- | --- | --- |",
    ]
    for r in reports:
        uf = r.by_generalization.get("all_unseen_forms")
        ul = r.by_generalization.get("unseen_lemma")
        uf_str = f"{100*uf.accuracy:.1f}% ({uf.correct}/{uf.total})" if uf else "-"
        ul_str = f"{100*ul.accuracy:.1f}% ({ul.correct}/{ul.total})" if ul else "-"
        ci_str = f"[{100*r.bootstrap_ci_95[0]:.1f}, {100*r.bootstrap_ci_95[1]:.1f}]"
        lines.append(
            f"| {r.system_name} | {r.split_name} | "
            f"**{100*r.token_accuracy:.1f}%** ({r.correct_tokens}/{r.total_tokens}) {ci_str} | "
            f"{100*r.dedup_token_accuracy:.1f}% | "
            f"{100*r.lemma_macro_accuracy:.1f}% | "
            f"{uf_str} | {ul_str} |"
        )
    return "\n".join(lines)
