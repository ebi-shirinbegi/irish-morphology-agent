"""Run deterministic and optional local/OpenAI LLM baselines on dev splits and save artifacts."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from irish_agent.baselines import (
    build_conditioned_miner_resource,
    build_identity_resource,
    build_naive_prefix_miner_resource,
    build_seed_lookup_resource,
    run_direct_llm_predictions,
    run_resource_predictions,
    select_few_shot_seed_examples,
)
from irish_agent.data import REPO_ROOT, DatasetBundle
from irish_agent.evaluation import (
    evaluate_predictions,
    format_comparison_markdown,
    paired_sentence_bootstrap,
)
from irish_agent.providers import OllamaProvider, OpenAIProvider
from irish_agent.schemas import EvalReport


def _save_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(obj, "model_dump"):
        data = obj.model_dump()
    elif isinstance(obj, list) and obj and hasattr(obj[0], "model_dump"):
        data = [x.model_dump() for x in obj]
    else:
        data = obj
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "runs" / "baselines_v1")
    parser.add_argument("--ollama-models", nargs="*", default=[], help="Local Ollama models for direct baseline on dev_common_slice")
    parser.add_argument("--few-shot", action="store_true", help="Also run 8-shot seed-conditioned direct LLM baseline")
    parser.add_argument("--openai-model", type=str, default=None, help="Optional OpenAI model (e.g. gpt-5-mini)")
    parser.add_argument("--openai-budget-usd", type=float, default=1.0)
    parser.add_argument("--openai-reasoning-effort", type=str, default="none")
    args = parser.parse_args()

    out_dir: Path = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = REPO_ROOT / "runs" / ".llm_cache"

    bundle = DatasetBundle()
    manifest = bundle.build_manifest()
    _save_json(out_dir / "manifest.json", manifest)

    # 1. Build deterministic resources strictly from permitted seed (+ unlabelled raw vocab)
    resources = [
        ("identity", build_identity_resource(), None),
        ("seed_lookup", build_seed_lookup_resource(bundle.seed_nouns), None),
        ("naive_prefix_miner", build_naive_prefix_miner_resource(bundle.seed_nouns), None),
        (
            "conditioned_prefix_miner",
            build_conditioned_miner_resource(
                bundle.seed_nouns,
                attested_vocab=bundle.unlabelled_vocab,
                include_suffixes=False,
                use_corpus_attestation=True,
            ),
            bundle.unlabelled_vocab,
        ),
        (
            "conditioned_corpus_miner",
            build_conditioned_miner_resource(
                bundle.seed_nouns,
                attested_vocab=bundle.unlabelled_vocab,
                include_suffixes=True,
                use_corpus_attestation=True,
            ),
            bundle.unlabelled_vocab,
        ),
    ]

    full_reports: list[EvalReport] = []
    slice_reports: list[EvalReport] = []
    full_preds_map = {}
    slice_preds_map = {}

    for name, resource, vocab in resources:
        _save_json(out_dir / "resources" / f"{name}.json", resource)
        for split_name, split_examples, target_reports, target_map in [
            ("dev_full", bundle.dev_nouns, full_reports, full_preds_map),
            ("dev_common_slice", bundle.dev_common_slice, slice_reports, slice_preds_map),
        ]:
            preds = run_resource_predictions(split_examples, resource, attested_vocab=vocab)
            report = evaluate_predictions(
                split_examples,
                preds,
                seed_forms=bundle.seed_forms,
                seed_lemmas=bundle.seed_lemmas,
                system_name=name,
                split_name=split_name,
                metadata={
                    "num_rules": len(resource.active_rules()),
                    "rules": [
                        {
                            "id": r.id,
                            "kind": r.kind,
                            "old": r.old,
                            "new": r.new,
                            "corpus_guard": r.require_corpus_attestation,
                            "seed_wins": r.validation.seed_corrected,
                            "seed_losses": r.validation.seed_broken,
                            "corpus_att_rate": r.validation.corpus_attestation_rate,
                        }
                        for r in resource.active_rules()
                    ],
                },
            )
            target_reports.append(report)
            target_map[name] = preds
            _save_json(out_dir / "predictions" / f"{name}_{split_name}.json", preds)
            _save_json(out_dir / "reports" / f"{name}_{split_name}.json", report)

    # 2. Optional direct LLM baselines on pre-declared dev_common_slice
    few_shot_seed = select_few_shot_seed_examples(bundle.seed_nouns, k=8)
    for model_name in args.ollama_models:
        provider = OllamaProvider(model=model_name, think=False, cache_dir=cache_dir)
        model_meta = provider.model_metadata()
        modes = [("zero_shot", None)] + ([("few_shot_8", few_shot_seed)] if args.few_shot else [])
        for mode_name, shots in modes:
            sys_name = f"direct_{model_name.replace(':', '_')}_{mode_name}"
            print(f"Running {sys_name} on dev_common_slice (n={len(bundle.dev_common_slice)})...", flush=True)
            preds, traces = run_direct_llm_predictions(
                bundle.dev_common_slice,
                provider,
                few_shot_examples=shots,
                method_label=f"direct_llm_{mode_name}",
            )
            total_sec = sum(t.latency_seconds or 0.0 for t in traces)
            total_in = sum(t.input_tokens or 0 for t in traces)
            total_out = sum(t.output_tokens or 0 for t in traces)
            cache_hits = sum(1 for t in traces if t.cache_hit)
            report = evaluate_predictions(
                bundle.dev_common_slice,
                preds,
                seed_forms=bundle.seed_forms,
                seed_lemmas=bundle.seed_lemmas,
                system_name=sys_name,
                split_name="dev_common_slice",
                metadata={
                    "model": model_name,
                    "model_digest": model_meta.get("digest"),
                    "mode": mode_name,
                    "total_latency_seconds": round(total_sec, 2),
                    "mean_latency_seconds": round(total_sec / max(1, len(traces)), 3),
                    "total_input_tokens": total_in,
                    "total_output_tokens": total_out,
                    "cache_hits": cache_hits,
                },
            )
            slice_reports.append(report)
            slice_preds_map[sys_name] = preds
            _save_json(out_dir / "predictions" / f"{sys_name}_dev_common_slice.json", preds)
            _save_json(out_dir / "traces" / f"{sys_name}_dev_common_slice.json", traces)
            _save_json(out_dir / "reports" / f"{sys_name}_dev_common_slice.json", report)

    if args.openai_model:
        provider = OpenAIProvider(
            model=args.openai_model,
            max_budget_usd=args.openai_budget_usd,
            reasoning_effort=args.openai_reasoning_effort,
            cache_dir=cache_dir,
        )
        sys_name = f"direct_{args.openai_model}_zero_shot"
        print(f"Running {sys_name} on dev_common_slice (n={len(bundle.dev_common_slice)})...", flush=True)
        preds, traces = run_direct_llm_predictions(
            bundle.dev_common_slice,
            provider,
            few_shot_examples=None,
            method_label="direct_llm_zero_shot",
        )
        report = evaluate_predictions(
            bundle.dev_common_slice,
            preds,
            seed_forms=bundle.seed_forms,
            seed_lemmas=bundle.seed_lemmas,
            system_name=sys_name,
            split_name="dev_common_slice",
            metadata={
                "model": args.openai_model,
                "total_cost_usd": round(sum(t.estimated_cost_usd or 0.0 for t in traces), 6),
                "total_input_tokens": sum(t.input_tokens or 0 for t in traces),
                "total_output_tokens": sum(t.output_tokens or 0 for t in traces),
            },
        )
        slice_reports.append(report)
        slice_preds_map[sys_name] = preds
        _save_json(out_dir / "predictions" / f"{sys_name}_dev_common_slice.json", preds)
        _save_json(out_dir / "traces" / f"{sys_name}_dev_common_slice.json", traces)
        _save_json(out_dir / "reports" / f"{sys_name}_dev_common_slice.json", report)

    # Paired bootstrap comparisons on dev_full
    paired = {}
    if "naive_prefix_miner" in full_preds_map and "conditioned_corpus_miner" in full_preds_map:
        paired["conditioned_corpus_vs_naive_full"] = paired_sentence_bootstrap(
            bundle.dev_nouns,
            full_preds_map["naive_prefix_miner"],
            full_preds_map["conditioned_corpus_miner"],
        )
    if "seed_lookup" in full_preds_map and "conditioned_corpus_miner" in full_preds_map:
        paired["conditioned_corpus_vs_seed_lookup_full"] = paired_sentence_bootstrap(
            bundle.dev_nouns,
            full_preds_map["seed_lookup"],
            full_preds_map["conditioned_corpus_miner"],
        )
    _save_json(out_dir / "paired_comparisons.json", paired)

    summary_md = (
        "# Baseline Evaluation Summary\n\n"
        "## Full Dev Split (n = 2,640 nouns)\n\n"
        + format_comparison_markdown(full_reports)
        + f"\n\n## Common Dev Slice (pre-declared n = {len(bundle.dev_common_slice)} nouns)\n\n"
        + format_comparison_markdown(slice_reports)
        + "\n"
    )
    (out_dir / "summary.md").write_text(summary_md, encoding="utf-8")
    print("\n" + summary_md)


if __name__ == "__main__":
    main()
