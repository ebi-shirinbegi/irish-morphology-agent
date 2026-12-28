"""frozen one-shot evaluation on held-out ud irish idt test split."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
import random
import shutil
from urllib.request import urlretrieve

from irish_agent.baselines import run_direct_llm_predictions, run_resource_predictions
from irish_agent.data import (
    DATA_DIR,
    REPO_ROOT,
    DatasetBundle,
    _extract_nouns,
    parse_conllu_sentences,
)
from irish_agent.evaluation import (
    evaluate_predictions,
    format_comparison_markdown,
    paired_sentence_bootstrap,
)
from irish_agent.providers import OllamaProvider, OpenAIProvider
from irish_agent.schemas import EvalReport, PredictionTrace, ResourceSnapshot

RELEASE_COMMIT = "a0f9f5aca253e793be73af2daf566fe3ff4e4aa8"
TEST_URL = (
    f"https://raw.githubusercontent.com/UniversalDependencies/UD_Irish-IDT/{RELEASE_COMMIT}/"
    "ga_idt-ud-test.conllu"
)


def _save_json(path: Path, obj: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(obj, "model_dump"):
        data = obj.model_dump()
    elif isinstance(obj, list) and obj and hasattr(obj[0], "model_dump"):
        data = [x.model_dump() for x in obj]
    else:
        data = obj
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2), encoding="utf-8")


def _load_resource(path: Path) -> ResourceSnapshot:
    return ResourceSnapshot.model_validate_json(path.read_text(encoding="utf-8"))


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, default=REPO_ROOT / "runs" / "final_test_v1")
    parser.add_argument("--openai-model", type=str, default="gpt-5.4")
    parser.add_argument("--openai-budget-usd", type=float, default=0.45)
    parser.add_argument("--openai-reasoning-effort", type=str, default="none")
    parser.add_argument("--ollama-model", type=str, default="qwen3:8b")
    parser.add_argument("--skip-llms", action="store_true")
    parser.add_argument("--baselines-dir", type=Path, default=REPO_ROOT / "runs" / "baselines_v1")
    parser.add_argument(
        "--update-examples",
        action="store_true",
        help="overwrite the committed snapshot in examples/final_test_v1 (off by default)",
    )
    args = parser.parse_args()

    out_dir: Path = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = REPO_ROOT / "runs" / ".llm_cache"

    # load permitted induction data strictly to get seed/train sets for duplicate detection
    bundle = DatasetBundle()

    # download held-out test split once if not present yet
    test_path = DATA_DIR / "ga_idt-ud-test.conllu"
    if not test_path.exists():
        print(f"Downloading pinned held-out test file to {test_path}...", flush=True)
        tmp_path = DATA_DIR / "ga_idt-ud-test.conllu.tmp"
        urlretrieve(TEST_URL, tmp_path)
        tmp_path.replace(test_path)

    test_sha256 = hashlib.sha256(test_path.read_bytes()).hexdigest()
    test_sents = parse_conllu_sentences(test_path)

    # detect any verbatim sentence duplicates against training sentences
    train_texts = {ex.sentence.strip().lower() for ex in bundle.seed_nouns} | {
        s["text"].strip().lower() for s in bundle.unlabelled_sentences
    }
    test_dup_ids = sorted(
        s["sent_id"] for s in test_sents if s["text"].strip().lower() in train_texts
    )
    test_dup_set = set(test_dup_ids)

    test_nouns = _extract_nouns(
        test_sents, include_eval_fields=True, duplicate_sent_ids=test_dup_set
    )

    # sample fixed common test slice (42 non-duplicate sentences, seed=2026)
    clean_test_sents = [s for s in test_sents if s["sent_id"] not in test_dup_set]
    slice_sents = random.Random(2026).sample(clean_test_sents, 42)
    test_common_slice = _extract_nouns(
        slice_sents, include_eval_fields=True, duplicate_sent_ids=test_dup_set
    )

    test_manifest = {
        "dataset_name": "UD_Irish-IDT",
        "release_commit": RELEASE_COMMIT,
        "test_sha256": test_sha256,
        "test_sentences": len(test_sents),
        "test_noun_bearing_sentences": len({r.sent_id for r in test_nouns}),
        "test_noun_tokens": len(test_nouns),
        "test_duplicate_train_sent_ids": test_dup_ids,
        "test_common_slice_sentences_sampled": 42,
        "test_common_slice_noun_tokens": len(test_common_slice),
        "test_common_slice_seed": 2026,
    }
    _save_json(out_dir / "test_manifest.json", test_manifest)
    print("Test manifest:", json.dumps(test_manifest, indent=2), flush=True)

    # load frozen resources (zero retraining or tuning on test)
    runs = REPO_ROOT / "runs"
    base_res_dir = args.baselines_dir / "resources"
    agent_path = runs / "agent_qwen3_graph_full" / "resource.json"
    if not agent_path.exists():
        # a fresh clone has no runs/, so use the committed snapshot of the same resource
        agent_path = REPO_ROOT / "examples" / "agent_qwen3" / "resource.json"
    vocab = bundle.unlabelled_vocab
    candidates: list[tuple[str, Path, dict | None]] = [
        ("identity", base_res_dir / "identity.json", None),
        ("seed_lookup", base_res_dir / "seed_lookup.json", None),
        ("naive_prefix_miner", base_res_dir / "naive_prefix_miner.json", None),
        ("conditioned_prefix_miner", base_res_dir / "conditioned_prefix_miner.json", vocab),
        ("conditioned_corpus_miner", base_res_dir / "conditioned_corpus_miner.json", vocab),
        ("agent_qwen3_8b_full", agent_path, vocab),
        ("agent_always_accept", runs / "agent_always_accept" / "resource.json", vocab),
        ("agent_qwen3_8b_no_corpus", runs / "agent_qwen3_no_corpus" / "resource.json", vocab),
        ("agent_qwen3_8b_no_validation", runs / "agent_qwen3_no_validation" / "resource.json", vocab),
        ("agent_qwen3_8b_no_persistence", runs / "agent_qwen3_no_persistence" / "resource.json", vocab),
    ]
    if not base_res_dir.exists():
        parser.error(f"{base_res_dir} not found. Run scripts/run_baselines.py first.")
    frozen_systems: list[tuple[str, ResourceSnapshot, dict | None]] = []
    for name, path, attested in candidates:
        if path.exists():
            frozen_systems.append((name, _load_resource(path), attested))
        else:
            print(f"Skipping {name}: {path} not found (see README, Reproduce Experiments).", flush=True)

    full_reports: list[EvalReport] = []
    slice_reports: list[EvalReport] = []
    full_preds_map: dict[str, list[PredictionTrace]] = {}
    slice_preds_map: dict[str, list[PredictionTrace]] = {}

    for name, resource, vocab in frozen_systems:
        for split_name, split_examples, rep_list, pred_map in [
            ("test_full", test_nouns, full_reports, full_preds_map),
            ("test_common_slice", test_common_slice, slice_reports, slice_preds_map),
        ]:
            preds = run_resource_predictions(split_examples, resource, attested_vocab=vocab)
            rep = evaluate_predictions(
                split_examples,
                preds,
                seed_forms=bundle.seed_forms,
                seed_lemmas=bundle.seed_lemmas,
                system_name=name,
                split_name=split_name,
                metadata={"num_active_rules": len(resource.active_rules())},
            )
            rep_list.append(rep)
            pred_map[name] = preds
            _save_json(out_dir / "predictions" / f"{name}_{split_name}.json", preds)
            _save_json(out_dir / "reports" / f"{name}_{split_name}.json", rep)

    # run direct llm baselines on test_common_slice
    if not args.skip_llms:
        qwen_provider = OllamaProvider(model=args.ollama_model, think=False, cache_dir=cache_dir)
        qwen_name = f"direct_{args.ollama_model.replace(':', '_')}_zero_shot"
        print(f"Running {qwen_name} on test_common_slice (n={len(test_common_slice)})...", flush=True)
        q_preds, q_traces = run_direct_llm_predictions(
            test_common_slice, qwen_provider, few_shot_examples=None, method_label="direct_llm_zero_shot"
        )
        q_rep = evaluate_predictions(
            test_common_slice,
            q_preds,
            seed_forms=bundle.seed_forms,
            seed_lemmas=bundle.seed_lemmas,
            system_name=qwen_name,
            split_name="test_common_slice",
            metadata={
                "model": args.ollama_model,
                "total_latency_seconds": round(sum(t.latency_seconds or 0.0 for t in q_traces), 2),
                "total_input_tokens": sum(t.input_tokens or 0 for t in q_traces),
                "total_output_tokens": sum(t.output_tokens or 0 for t in q_traces),
                "cache_hits": sum(1 for t in q_traces if t.cache_hit),
            },
        )
        slice_reports.append(q_rep)
        slice_preds_map[qwen_name] = q_preds
        _save_json(out_dir / "predictions" / f"{qwen_name}_test_common_slice.json", q_preds)
        _save_json(out_dir / "traces" / f"{qwen_name}_test_common_slice.json", q_traces)
        _save_json(out_dir / "reports" / f"{qwen_name}_test_common_slice.json", q_rep)

        gpt_provider = OpenAIProvider(
            model=args.openai_model,
            max_budget_usd=args.openai_budget_usd,
            reasoning_effort=args.openai_reasoning_effort,
            cache_dir=cache_dir,
        )
        gpt_name = f"direct_{args.openai_model}_zero_shot"
        print(f"Running {gpt_name} on test_common_slice (n={len(test_common_slice)})...", flush=True)
        g_preds, g_traces = run_direct_llm_predictions(
            test_common_slice, gpt_provider, few_shot_examples=None, method_label="direct_llm_zero_shot"
        )
        g_rep = evaluate_predictions(
            test_common_slice,
            g_preds,
            seed_forms=bundle.seed_forms,
            seed_lemmas=bundle.seed_lemmas,
            system_name=gpt_name,
            split_name="test_common_slice",
            metadata={
                "model": args.openai_model,
                "reasoning_effort": args.openai_reasoning_effort,
                "total_cost_usd": round(sum(t.estimated_cost_usd or 0.0 for t in g_traces), 6),
                "total_input_tokens": sum(t.input_tokens or 0 for t in g_traces),
                "total_output_tokens": sum(t.output_tokens or 0 for t in g_traces),
                "cache_hits": sum(1 for t in g_traces if t.cache_hit),
            },
        )
        slice_reports.append(g_rep)
        slice_preds_map[gpt_name] = g_preds
        _save_json(out_dir / "predictions" / f"{gpt_name}_test_common_slice.json", g_preds)
        _save_json(out_dir / "traces" / f"{gpt_name}_test_common_slice.json", g_traces)
        _save_json(out_dir / "reports" / f"{gpt_name}_test_common_slice.json", g_rep)

    # paired bootstrap comparisons on test_full and test_common_slice
    paired: dict[str, dict] = {}
    for base in ["seed_lookup", "naive_prefix_miner", "conditioned_prefix_miner", "conditioned_corpus_miner", "agent_always_accept"]:
        if base not in full_preds_map:
            continue
        paired[f"agent_vs_{base}_test_full"] = paired_sentence_bootstrap(
            test_nouns, full_preds_map[base], full_preds_map["agent_qwen3_8b_full"]
        )
    for cmp_name in list(slice_preds_map.keys()):
        if cmp_name.startswith("direct_"):
            paired[f"agent_vs_{cmp_name}_test_slice"] = paired_sentence_bootstrap(
                test_common_slice, slice_preds_map[cmp_name], slice_preds_map["agent_qwen3_8b_full"]
            )
    _save_json(out_dir / "paired_comparisons.json", paired)

    summary_md = (
        "# Final Held-Out Test Evaluation Summary\n\n"
        f"## Full Test Split (n = {len(test_nouns)} nouns)\n\n"
        + format_comparison_markdown(full_reports)
        + f"\n\n## Common Test Slice (n = {len(test_common_slice)} nouns)\n\n"
        + format_comparison_markdown(slice_reports)
        + "\n"
    )
    (out_dir / "summary.md").write_text(summary_md, encoding="utf-8")

    # copy compact metrics snapshot into examples/final_test_v1 only on request
    if args.update_examples:
        ex_dir = REPO_ROOT / "examples" / "final_test_v1"
        (ex_dir / "reports").mkdir(parents=True, exist_ok=True)
        for fname in ("summary.md", "test_manifest.json", "paired_comparisons.json"):
            shutil.copy2(out_dir / fname, ex_dir / fname)
        for rfile in (out_dir / "reports").glob("*.json"):
            shutil.copy2(rfile, ex_dir / "reports" / rfile.name)

    print("\n" + summary_md)


if __name__ == "__main__":
    main()
