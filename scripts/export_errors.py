"""export 50 stratified dev error examples for qualitative linguistic review."""

from __future__ import annotations

import argparse
from collections import defaultdict
import json
from pathlib import Path

from irish_agent.baselines import run_resource_predictions
from irish_agent.data import REPO_ROOT, DatasetBundle
from irish_agent.schemas import EvalNounExample, PredictionTrace, ResourceSnapshot


def _diagnose(ex: EvalNounExample, pred: PredictionTrace) -> str:
    # short rule-based linguistic explanation for each error type
    cat = ex.category
    if cat == "suffix_inflection":
        return f"unseen suffix or palatalization ({ex.form} -> {ex.lemma})"
    if cat == "mutation_plus_inflection":
        return f"mutation solved or missed alongside suffix change (got {pred.predicted_lemma}, need {ex.lemma})"
    if cat == "identity":
        if pred.applied_rules:
            return f"false positive rule {pred.applied_rules[0]} fired on uninflected base form"
        return "base form mispredicted"
    if cat == "stem_or_irregular":
        return f"stem-internal vowel or suppletive alternation ({ex.form} -> {ex.lemma})"
    if cat == "typo_foreign_abbr":
        return f"dataset typo, foreign word, or abbreviation ({ex.feats})"
    if cat.startswith("prefix_"):
        return f"missed {cat.replace('prefix_', '')} after '{ex.prev_word}'"
    return f"other mismatch ({ex.form} -> {ex.lemma})"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--predictions",
        type=Path,
        default=REPO_ROOT / "runs" / "agent_qwen3_graph_full" / "predictions" / "agent_qwen3_8b_full_dev_full.json",
    )
    parser.add_argument("--n", type=int, default=50)
    parser.add_argument(
        "--out-dir",
        type=Path,
        default=REPO_ROOT / "runs" / "error_review",
        help="kept apart from docs/ERROR_REVIEW.md, which holds manual dictionary notes",
    )
    args = parser.parse_args()

    bundle = DatasetBundle()
    ex_by_id = {ex.id: ex for ex in bundle.dev_nouns}
    if args.predictions.exists():
        source = args.predictions
        preds = [PredictionTrace.model_validate(x) for x in json.loads(source.read_text(encoding="utf-8"))]
    else:
        # a fresh clone has no runs/, so recompute predictions from the committed resource
        source = REPO_ROOT / "examples" / "agent_qwen3" / "resource.json"
        resource = ResourceSnapshot.model_validate_json(source.read_text(encoding="utf-8"))
        preds = run_resource_predictions(bundle.dev_nouns, resource, attested_vocab=bundle.unlabelled_vocab)
    source = source.resolve()
    source_label = source.relative_to(REPO_ROOT) if source.is_relative_to(REPO_ROOT) else source

    by_cat: dict[str, list[tuple[EvalNounExample, PredictionTrace]]] = defaultdict(list)
    for p in preds:
        if p.correct:
            continue
        ex = ex_by_id[p.id]
        by_cat[ex.category].append((ex, p))

    # round-robin stratified sample so every error category is represented
    selected: list[tuple[EvalNounExample, PredictionTrace]] = []
    seen_forms: set[str] = set()
    cat_order = [
        "suffix_inflection",
        "mutation_plus_inflection",
        "identity",
        "stem_or_irregular",
        "prefix_lenition",
        "prefix_eclipsis",
        "prefix_t_prothesis",
        "prefix_h_prothesis",
        "prefix_other",
        "typo_foreign_abbr",
    ]
    idx = 0
    while len(selected) < args.n:
        added_any = False
        for cat in cat_order:
            items = by_cat.get(cat, [])
            while idx < len(items):
                ex, p = items[idx]
                if ex.form not in seen_forms or len(selected) >= args.n - 10:
                    selected.append((ex, p))
                    seen_forms.add(ex.form)
                    added_any = True
                    break
                items.pop(idx)
            if len(selected) >= args.n:
                break
        if not added_any:
            break
        idx += 1

    rows = []
    for ex, p in selected:
        rows.append(
            {
                "id": ex.id,
                "form": ex.form,
                "prev_word": ex.prev_word,
                "predicted": p.predicted_lemma,
                "gold_lemma": ex.lemma,
                "category": ex.category,
                "method": p.method,
                "applied_rules": p.applied_rules,
                "diagnosis": _diagnose(ex, p),
                "sentence": ex.sentence,
            }
        )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    out_json = args.out_dir / "error_review_50.json"
    out_json.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")

    lines = [
        "# Qualitative Error Review (50 Stratified Dev Errors)",
        "",
        f"Source predictions: `{source_label}` (total dev errors: {sum(len(v) for v in by_cat.values())} / {len(preds)}).",
        "",
        "| # | Prev | Form | Predicted | Gold | Category | Method | Diagnosis |",
        "| ---: | --- | --- | --- | --- | --- | --- | --- |",
    ]
    for i, r in enumerate(rows, 1):
        lines.append(
            f"| {i} | `{r['prev_word']}` | `{r['form']}` | `{r['predicted']}` | `{r['gold_lemma']}` | "
            f"{r['category']} | {r['method']} | {r['diagnosis']} |"
        )
    out_md = args.out_dir / "ERROR_REVIEW.md"
    out_md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"Exported {len(rows)} stratified errors to {out_json} and {out_md}")


if __name__ == "__main__":
    main()
