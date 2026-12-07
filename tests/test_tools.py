"""Tests for ResourceStore persistence and FieldworkToolkit dual-track validation."""

from __future__ import annotations

from pathlib import Path

from irish_agent.data import DatasetBundle
from irish_agent.store import ResourceStore
from irish_agent.tools import FieldworkToolkit


def test_toolkit_holds_no_dev_reference_and_filters_residuals(tmp_path: Path):
    bundle = DatasetBundle()
    store = ResourceStore(tmp_path / "run_01")
    tk = FieldworkToolkit(bundle, store)

    assert not hasattr(tk, "dev_nouns")
    assert not hasattr(tk, "_dev_nouns")

    summary_before = tk.get_seed_summary()
    ch_before = tk.inspect_residual_errors(pattern="ch", side="prefix")
    assert ch_before["total_matching_residuals"] >= 15

    # Save ch -> c
    res = tk.save_or_revise_rule(
        kind="prefix",
        old="ch",
        new="c",
        rationale="Irish lenition of initial c.",
        priority=70,
    )
    assert res["accepted"] is True
    assert res["seed_corrected"] >= 15
    assert res["seed_broken"] == 0
    assert store.list_versions() == [1, 2]

    # Residual ch errors must drop sharply after acceptance
    ch_after = tk.inspect_residual_errors(pattern="ch", side="prefix")
    assert ch_after["total_matching_residuals"] < ch_before["total_matching_residuals"]
    summary_after = tk.get_seed_summary()
    assert summary_after["residual_error_count"] < summary_before["residual_error_count"]


def test_toolkit_corpus_probe_distinguishes_overgeneralized_g_from_gc(tmp_path: Path):
    bundle = DatasetBundle()
    store = ResourceStore(tmp_path / "run_02")
    tk = FieldworkToolkit(bundle, store)

    probe_g = tk.search_unlabelled_corpus(pattern="g", side="prefix", replacement="")
    probe_gc = tk.search_unlabelled_corpus(pattern="gc", side="prefix", replacement="c")
    assert probe_gc["attestation_rate"] > probe_g["attestation_rate"] + 0.15

    # g -> "" must be rejected by validator
    bad = tk.save_or_revise_rule(kind="prefix", old="g", new="", rationale="naive deletion")
    assert bad["accepted"] is False
    assert len(store.resource.rejected_rules) == 1

    # gc -> c must be accepted
    good = tk.save_or_revise_rule(kind="prefix", old="gc", new="c", rationale="eclipsis of c", priority=80)
    assert good["accepted"] is True
    assert good["seed_broken"] == 0


def test_toolkit_track_b_accepts_rare_corpus_verified_mutations(tmp_path: Path):
    bundle = DatasetBundle()
    store = ResourceStore(tmp_path / "run_03")
    tk = FieldworkToolkit(bundle, store)

    # t- prothesis after 'an' / 'sa' / 'den' (rare in 50-sent seed, strongly attested in unlabelled corpus!)
    t_res = tk.save_or_revise_rule(
        kind="prefix",
        old="t-",
        new="",
        right_context_regex=r"^[aeiouáéíóú]",
        prev_words=["an", "sa", "den", "don", "faoin", "ón"],
        priority=90,
        rationale="t-prothesis before masculine vowel-initial nouns after article.",
    )
    assert t_res["accepted"] is True
    assert t_res["seed_broken"] == 0

    # h-prothesis before vowel after 'na' / 'le' / 'sna'
    h_res = tk.save_or_revise_rule(
        kind="prefix",
        old="h",
        new="",
        right_context_regex=r"^[aeiouáéíóú]",
        prev_words=["na", "le", "sna", "a", "dá"],
        require_corpus_attestation=True,
        priority=85,
        rationale="h-prothesis before vowel-initial nouns after na/le/sna.",
    )
    assert h_res["accepted"] is True
    assert h_res["seed_broken"] == 0

    # dt -> t eclipsis (rare in 50-sent seed, high attestation in unlabelled corpus!)
    dt_res = tk.save_or_revise_rule(
        kind="prefix",
        old="dt",
        new="t",
        priority=80,
        rationale="Eclipsis of initial t.",
    )
    assert dt_res["accepted"] is True
    assert dt_res["seed_broken"] == 0


def test_toolkit_supersede_rule_updates_version(tmp_path: Path):
    bundle = DatasetBundle()
    store = ResourceStore(tmp_path / "run_04")
    tk = FieldworkToolkit(bundle, store)

    r1 = tk.save_or_revise_rule(kind="prefix", old="ch", new="c")
    assert r1["accepted"] is True
    rid = r1["rule_id"]

    sup = tk.supersede_rule(rule_id=rid, reason="Replaced by refined rule")
    assert sup["superseded"] is True
    assert len(store.resource.active_rules()) == 0
