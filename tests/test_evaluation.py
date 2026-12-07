"""Tests for evaluation metrics, generalization strata, and paired sentence bootstrap."""

from __future__ import annotations

import pytest

from irish_agent.evaluation import evaluate_predictions, paired_sentence_bootstrap
from irish_agent.schemas import EvalNounExample, PredictionTrace


def _eval_ex(sid: str, tid: int, form: str, lemma: str, cat: str, dup: bool = False) -> EvalNounExample:
    return EvalNounExample(
        id=f"{sid}/{tid}",
        sent_id=sid,
        tok_id=tid,
        form=form,
        raw_form=form,
        lemma=lemma,
        raw_lemma=lemma,
        prev_word="an",
        next_word=".",
        sentence=f"an {form}.",
        category=cat,
        is_duplicate_of_train=dup,
    )


def _pred(ex: EvalNounExample, pred: str, method: str = "rule") -> PredictionTrace:
    return PredictionTrace(
        id=ex.id,
        form=ex.form,
        prev_word=ex.prev_word,
        predicted_lemma=pred,
        gold_lemma=ex.lemma,
        correct=(pred == ex.lemma),
        method=method,
    )


def test_evaluate_predictions_metrics_and_strata():
    examples = [
        _eval_ex("s1", 1, "fear", "fear", "identity", dup=False),
        _eval_ex("s1", 2, "fhear", "fear", "prefix_lenition", dup=False),
        _eval_ex("s2", 1, "gcéile", "céile", "prefix_eclipsis", dup=False),
        _eval_ex("s3", 1, "mbliana", "bliain", "mutation_plus_inflection", dup=True),
    ]
    preds = [
        _pred(examples[0], "fear", "lexicon"),
        _pred(examples[1], "fear", "prefix_rule"),
        _pred(examples[2], "céile", "prefix_rule"),
        _pred(examples[3], "bliana", "prefix_rule"),  # wrong
    ]
    report = evaluate_predictions(
        examples,
        preds,
        seed_forms={"fear"},
        seed_lemmas={"fear", "bliain"},
        system_name="sys_test",
        split_name="unit",
        n_bootstrap=200,
    )
    assert report.total_tokens == 4
    assert report.correct_tokens == 3
    assert report.token_accuracy == 0.75
    assert report.dedup_total_tokens == 3
    assert report.dedup_correct_tokens == 3
    assert report.dedup_token_accuracy == 1.0
    assert report.by_generalization["seen_form"].accuracy == 1.0
    assert report.by_generalization["unseen_form_seen_lemma"].correct == 1
    assert report.by_generalization["unseen_form_seen_lemma"].total == 2
    assert report.by_generalization["unseen_lemma"].accuracy == 1.0


def test_paired_bootstrap_detects_improvement():
    examples = [
        _eval_ex(f"s{i}", 1, f"fhear{i}", f"fear{i}", "prefix_lenition") for i in range(20)
    ]
    preds_a = [_pred(ex, ex.form, "identity") for ex in examples]
    preds_b = [_pred(ex, ex.lemma, "prefix_rule") for ex in examples]

    res = paired_sentence_bootstrap(examples, preds_a, preds_b, n_bootstrap=300)
    assert res["delta"] == 1.0
    assert res["b_fixes_a"] == 20
    assert res["b_breaks_a"] == 0
    assert res["p_value_bootstrap"] == 0.0


def test_evaluate_predictions_rejects_mismatched_ids():
    ex = _eval_ex("s1", 1, "fear", "fear", "identity")
    bad_pred = PredictionTrace(id="wrong/99", form="fear", prev_word="an", predicted_lemma="fear", method="id")
    with pytest.raises(ValueError, match="Missing prediction"):
        evaluate_predictions([ex], [bad_pred], seed_forms=set(), seed_lemmas=set(), system_name="x", split_name="y")
