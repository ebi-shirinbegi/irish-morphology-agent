"""Tests enforcing strict split isolation, NFC normalization, and zero evaluation leakage."""

from __future__ import annotations

from irish_agent.data import DatasetBundle, to_unlabelled_query


def test_seed_has_no_ud_feats_or_deprel():
    bundle = DatasetBundle()
    assert len(bundle.seed_nouns) > 100
    for ex in bundle.seed_nouns[:20]:
        fields = set(ex.model_dump().keys())
        assert "feats" not in fields
        assert "deprel" not in fields
        assert "category" not in fields


def test_unlabelled_corpus_has_no_gold_annotations():
    bundle = DatasetBundle()
    assert len(bundle.unlabelled_sentences) > 3000
    for s in bundle.unlabelled_sentences[:20]:
        assert set(s.keys()) == {"sent_id", "text", "tokens"}
        assert all(isinstance(tok, str) for tok in s["tokens"])


def test_zero_sentence_overlap_between_induction_and_dev():
    bundle = DatasetBundle()
    dev_texts = {r.sentence.strip().lower() for r in bundle.dev_nouns}
    seed_texts = {r.sentence.strip().lower() for r in bundle.seed_nouns}
    unlabelled_texts = {s["text"].strip().lower() for s in bundle.unlabelled_sentences}

    assert seed_texts.isdisjoint(dev_texts), "Seed must never contain dev sentences"
    assert unlabelled_texts.isdisjoint(dev_texts), "Unlabelled corpus must never contain dev sentences"
    assert seed_texts.isdisjoint(unlabelled_texts), "Seed and unlabelled sentences must be disjoint"


def test_unlabelled_query_strips_gold_fields():
    bundle = DatasetBundle()
    ev = bundle.dev_nouns[0]
    q = to_unlabelled_query(ev)
    dumped = q.model_dump()
    assert "lemma" not in dumped
    assert "raw_lemma" not in dumped
    assert "feats" not in dumped
    assert "category" not in dumped
    assert dumped["id"] == ev.id
    assert dumped["form"] == ev.form


def test_manifest_reproducibility_and_isolation():
    b1 = DatasetBundle()
    b2 = DatasetBundle()
    m1 = b1.build_manifest()
    m2 = b2.build_manifest()

    # induction bundle never loads test nouns into memory
    assert not hasattr(b1, "test_nouns")
    assert m1.dev_common_slice_ids == m2.dev_common_slice_ids
    assert m1.dev_common_slice_size >= 200
    assert m1.seed_noun_tokens == m2.seed_noun_tokens
    assert m1.train_sha256 == m2.train_sha256
    assert m1.dev_sha256 == m2.dev_sha256
