"""Integration tests for deterministic baselines on UD Irish IDT dev."""

from __future__ import annotations

from irish_agent.baselines import (
    build_conditioned_miner_resource,
    build_identity_resource,
    build_naive_prefix_miner_resource,
    build_seed_lookup_resource,
    run_resource_predictions,
)
from irish_agent.data import DatasetBundle
from irish_agent.evaluation import evaluate_predictions


def test_deterministic_baselines_progression_on_dev():
    bundle = DatasetBundle()

    res_id = build_identity_resource()
    res_seed = build_seed_lookup_resource(bundle.seed_nouns)
    res_naive = build_naive_prefix_miner_resource(bundle.seed_nouns)
    res_cond_pref = build_conditioned_miner_resource(
        bundle.seed_nouns,
        attested_vocab=bundle.unlabelled_vocab,
        include_suffixes=False,
        use_corpus_attestation=True,
    )
    res_cond_full = build_conditioned_miner_resource(
        bundle.seed_nouns,
        attested_vocab=bundle.unlabelled_vocab,
        include_suffixes=True,
        use_corpus_attestation=True,
    )

    scores = {}
    for res, vocab in [
        (res_id, None),
        (res_seed, None),
        (res_naive, None),
        (res_cond_pref, bundle.unlabelled_vocab),
        (res_cond_full, bundle.unlabelled_vocab),
    ]:
        preds = run_resource_predictions(bundle.dev_nouns, res, attested_vocab=vocab)
        rep = evaluate_predictions(
            bundle.dev_nouns,
            preds,
            seed_forms=bundle.seed_forms,
            seed_lemmas=bundle.seed_lemmas,
            system_name=res.name,
            split_name="dev_full",
            n_bootstrap=100,
        )
        scores[res.name] = rep

    # Strict monotonic improvement across the deterministic baseline ladder
    assert scores["identity"].token_accuracy < scores["seed_lookup"].token_accuracy
    assert scores["seed_lookup"].token_accuracy < scores["naive_prefix_miner"].token_accuracy
    assert scores["naive_prefix_miner"].token_accuracy < scores["conditioned_prefix_miner"].token_accuracy
    assert scores["conditioned_prefix_miner"].token_accuracy < scores["conditioned_corpus_miner"].token_accuracy

    # Conditioned prefix miner fixes naive over-generalization on identity base forms
    assert (
        scores["conditioned_prefix_miner"].by_category["identity"].accuracy
        > scores["naive_prefix_miner"].by_category["identity"].accuracy
    )
