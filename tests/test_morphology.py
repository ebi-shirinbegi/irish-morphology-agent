"""Tests for conditioned morphological rules, composition, corpus guards, and validation."""

from __future__ import annotations

from irish_agent.morphology import (
    lemmatize_with_resource,
    validate_candidate_rule,
)
from irish_agent.schemas import (
    LexiconEntry,
    MorphRule,
    PublicNounExample,
    ResourceSnapshot,
)


def _ex(idx: int, form: str, lemma: str, prev_word: str = "an") -> PublicNounExample:
    return PublicNounExample(
        id=f"s1/{idx}",
        sent_id="s1",
        tok_id=idx,
        form=form,
        raw_form=form,
        lemma=lemma,
        prev_word=prev_word,
        next_word=".",
        sentence=f"{prev_word} {form}.",
    )


def test_priority_disambiguates_eclipsis_bhf_over_lenition_bh():
    res = ResourceSnapshot(
        name="test",
        rules=[
            MorphRule(id="r_bh", kind="prefix", old="bh", new="b", priority=50),
            MorphRule(id="r_bhf", kind="prefix", old="bhf", new="f", priority=80),
        ],
    )
    p1 = lemmatize_with_resource("bhfód", "i", res)
    p2 = lemmatize_with_resource("bhaint", "a", res)
    assert p1.predicted_lemma == "fód"
    assert p1.applied_rules == ["r_bhf"]
    assert p2.predicted_lemma == "baint"
    assert p2.applied_rules == ["r_bh"]


def test_right_context_and_prev_word_guard_h_prothesis():
    rule_h = MorphRule(
        id="r_h_vowel",
        kind="prefix",
        old="h",
        new="",
        right_context_regex=r"^[aeiouáéíóú]",
        prev_words=["na", "le", "sna"],
        require_corpus_attestation=True,
    )
    res = ResourceSnapshot(name="test", rules=[rule_h])
    vocab = {"aois": 15, "oíche": 30, "hill": 2}

    # Fires on attested h-prothesis after 'na'
    ok = lemmatize_with_resource("haois", "na", res, attested_vocab=vocab)
    assert ok.predicted_lemma == "aois"
    assert ok.method == "prefix_rule"

    # Does NOT fire on English loanword 'hill' (unattested 'ill' and wrong prev_word)
    no_loan = lemmatize_with_resource("hill", "an", res, attested_vocab=vocab)
    assert no_loan.predicted_lemma == "hill"
    assert no_loan.method == "identity"

    # Does NOT fire when prev_word is not a trigger
    no_ctx = lemmatize_with_resource("haois", "ar", res, attested_vocab=vocab)
    assert no_ctx.predicted_lemma == "haois"


def test_composable_prefix_then_lexicon_and_prefix_plus_suffix():
    res = ResourceSnapshot(
        name="test",
        lexicon={
            "bliana": LexiconEntry(form="bliana", lemma="bliain"),
        },
        rules=[
            MorphRule(id="r_mb", kind="prefix", old="mb", new="b", priority=80),
            MorphRule(id="r_gc", kind="prefix", old="gc", new="c", priority=80),
            MorphRule(
                id="r_i_e",
                kind="suffix",
                old="í",
                new="e",
                min_stem_len=3,
                require_corpus_attestation=True,
                priority=40,
            ),
        ],
    )
    vocab = {"cime": 12, "cimí": 4}

    # Prefix -> lexicon lookup
    p_lex = lemmatize_with_resource("mbliana", "i", res, attested_vocab=vocab)
    assert p_lex.predicted_lemma == "bliain"
    assert p_lex.method == "prefix_then_lexicon"
    assert p_lex.applied_rules == ["r_mb"]

    # Prefix -> suffix composition
    p_comp = lemmatize_with_resource("gcimí", "na", res, attested_vocab=vocab)
    assert p_comp.predicted_lemma == "cime"
    assert p_comp.method == "prefix_and_suffix"
    assert p_comp.applied_rules == ["r_gc", "r_i_e"]


def test_contextual_lexicon_overrides_default_and_rules():
    res = ResourceSnapshot(
        name="test",
        lexicon={"dtí": LexiconEntry(form="dtí", lemma="teach")},
        contextual_lexicon=[LexiconEntry(form="dtí", lemma="dtí", prev_word="go")],
        rules=[MorphRule(id="r_dt", kind="prefix", old="dt", new="t")],
    )
    assert lemmatize_with_resource("dtí", "go", res).predicted_lemma == "dtí"
    assert lemmatize_with_resource("dtí", "i", res).predicted_lemma == "teach"
    assert lemmatize_with_resource("dtreo", "i", res).predicted_lemma == "treo"


def test_validator_catches_overgeneralized_g_rule_and_accepts_gc():
    seed = [
        _ex(1, "gcéile", "céile", "i"),
        _ex(2, "gcomhar", "comhar", "i"),
        _ex(3, "geata", "geata", "an"),
        _ex(4, "gol", "gol", "an"),
        _ex(5, "gairdín", "gairdín", "an"),
    ]
    vocab = {"céile": 20, "comhar": 15, "gcéile": 5, "geata": 10, "gol": 8, "gairdín": 9}

    bad = MorphRule(id="bad_g", kind="prefix", old="g", new="")
    ok_bad, _msg_bad, val_bad = validate_candidate_rule(bad, [], seed, attested_vocab=vocab)
    assert ok_bad is False
    assert val_bad.seed_broken == 3

    good = MorphRule(id="good_gc", kind="prefix", old="gc", new="c")
    ok_good, _msg_good, val_good = validate_candidate_rule(good, [], seed, attested_vocab=vocab)
    assert ok_good is True
    assert val_good.seed_corrected == 2
    assert val_good.seed_broken == 0
    assert val_good.distinct_lemmas_fixed == 2
    assert val_good.corpus_attestation_rate == 1.0
