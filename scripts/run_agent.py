"""Run the stateful Irish Morphology Fieldwork Agent (or an ablation) and evaluate the frozen resource."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from irish_agent.agent import AgentConfig, MorphologyFieldworkAgent
from irish_agent.baselines import run_resource_predictions
from irish_agent.data import REPO_ROOT, DatasetBundle
from irish_agent.evaluation import (
    evaluate_predictions,
    format_comparison_markdown,
    paired_sentence_bootstrap,
)
from irish_agent.http_client import HttpFieldworkClient
from irish_agent.providers import AlwaysAcceptProvider, OllamaProvider, OpenAIProvider
from irish_agent.schemas import PredictionTrace, ResourceSnapshot
from irish_agent.store import ResourceStore
from irish_agent.tools import FieldworkToolkit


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
    parser.add_argument("--out", type=Path, required=True, help="Output run directory (must be fresh or resumable)")
    parser.add_argument(
        "--provider",
        choices=["ollama", "openai", "always_accept"],
        default="ollama",
        help="always_accept is a no-LLM control that proposes every candidate unchanged",
    )
    parser.add_argument("--model", type=str, default="qwen3:8b")
    parser.add_argument("--think", action="store_true", help="Enable Qwen3 thinking mode")
    parser.add_argument(
        "--mode",
        choices=["full", "no_corpus_track", "no_validation", "no_persistence"],
        default="full",
        help="Experimental condition / ablation mode",
    )
    parser.add_argument("--max-steps", type=int, default=45)
    parser.add_argument("--stagnation-limit", type=int, default=8)
    parser.add_argument("--openai-budget-usd", type=float, default=1.0)
    parser.add_argument(
        "--via-api",
        type=str,
        default=None,
        help="optional fastapi base url (e.g. http://127.0.0.1:8765) for remote tool calls",
    )
    parser.add_argument(
        "--compare-baseline-dir",
        type=Path,
        default=REPO_ROOT / "runs" / "baselines_v1",
        help="Optional baseline run directory for paired bootstrap comparisons",
    )
    args = parser.parse_args()
    if args.provider == "always_accept":
        args.model = AlwaysAcceptProvider.model

    out_dir: Path = args.out
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_dir = REPO_ROOT / "runs" / ".llm_cache"

    bundle = DatasetBundle()
    store = ResourceStore(
        out_dir,
        initial_resource=ResourceSnapshot(
            name=f"agent_{args.model.replace(':', '_')}_{args.mode}",
            description=f"Iterative fieldwork agent ({args.model}, mode={args.mode}).",
        ),
    )

    allow_corpus_track = args.mode != "no_corpus_track"
    enable_validation = args.mode != "no_validation"
    enable_persistence = args.mode != "no_persistence"

    if args.via_api:
        # route all fieldwork tool calls through the running fastapi service
        toolkit = HttpFieldworkClient(args.via_api)
    else:
        toolkit = FieldworkToolkit(
            bundle,
            store,
            allow_corpus_track=allow_corpus_track,
            enable_linguistic_validation=enable_validation,
            enable_persistence=True,
        )

    if args.provider == "ollama":
        provider = OllamaProvider(
            model=args.model,
            think=args.think,
            num_ctx=4096,
            num_predict=256,
            cache_dir=cache_dir,
        )
    elif args.provider == "always_accept":
        provider = AlwaysAcceptProvider()
    else:
        provider = OpenAIProvider(
            model=args.model,
            max_budget_usd=args.openai_budget_usd,
            cache_dir=cache_dir,
        )

    cfg = AgentConfig(
        max_candidates_per_stage=args.max_steps,
        allow_corpus_search=allow_corpus_track,
        use_persistence=enable_persistence,
    )
    agent = MorphologyFieldworkAgent(
        provider,
        toolkit,
        store,
        cfg,
        run_id=out_dir.name,
    )
    print(f"Starting agent run '{out_dir.name}' (model={args.model}, mode={args.mode}, max_steps={args.max_steps})...", flush=True)
    run_summary = agent.run()
    _save_json(out_dir / "run_summary.json", run_summary)

    # freeze induced resource and evaluate on both dev_full and dev_common_slice
    frozen_resource = toolkit.fetch_resource() if args.via_api else store.resource
    if args.via_api:
        _save_json(out_dir / "resource.json", frozen_resource)
    reports = []
    preds_by_split = {}
    for split_name, examples in [
        ("dev_full", bundle.dev_nouns),
        ("dev_common_slice", bundle.dev_common_slice),
    ]:
        preds = run_resource_predictions(
            examples,
            frozen_resource,
            attested_vocab=bundle.unlabelled_vocab,
        )
        rep = evaluate_predictions(
            examples,
            preds,
            seed_forms=bundle.seed_forms,
            seed_lemmas=bundle.seed_lemmas,
            system_name=frozen_resource.name,
            split_name=split_name,
            metadata={
                "run_summary": run_summary,
                "num_active_rules": len(frozen_resource.active_rules()),
                "rules": [
                    {
                        "id": r.id,
                        "kind": r.kind,
                        "old": r.old,
                        "new": r.new,
                        "right_ctx": r.right_context_regex,
                        "prev_words": r.prev_words,
                        "corpus_guard": r.require_corpus_attestation,
                        "priority": r.priority,
                        "seed_wins": r.validation.seed_corrected,
                        "seed_losses": r.validation.seed_broken,
                        "corpus_att_rate": r.validation.corpus_attestation_rate,
                    }
                    for r in frozen_resource.active_rules()
                ],
            },
        )
        reports.append(rep)
        preds_by_split[split_name] = preds
        _save_json(out_dir / "predictions" / f"{frozen_resource.name}_{split_name}.json", preds)
        _save_json(out_dir / "reports" / f"{frozen_resource.name}_{split_name}.json", rep)

    # Optional paired bootstrap vs baselines
    paired = {}
    if args.compare_baseline_dir.exists():
        for base_name in ["seed_lookup", "naive_prefix_miner", "conditioned_prefix_miner", "conditioned_corpus_miner"]:
            pfile = args.compare_baseline_dir / "predictions" / f"{base_name}_dev_full.json"
            if pfile.exists():
                base_preds = [PredictionTrace.model_validate(x) for x in json.loads(pfile.read_text(encoding="utf-8"))]
                paired[f"agent_vs_{base_name}_dev_full"] = paired_sentence_bootstrap(
                    bundle.dev_nouns,
                    base_preds,
                    preds_by_split["dev_full"],
                )
    _save_json(out_dir / "paired_comparisons.json", paired)

    print("\n=== Agent Run Summary ===")
    print(json.dumps(run_summary, ensure_ascii=False, indent=2))
    print("\n" + format_comparison_markdown(reports))


if __name__ == "__main__":
    main()
