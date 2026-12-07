"""Generate immutable data/manifest.json and print dataset audit summary."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path

from irish_agent.data import DATA_DIR, DatasetBundle


def main() -> None:
    bundle = DatasetBundle()
    manifest = bundle.build_manifest()
    out_path = DATA_DIR / "manifest.json"
    out_path.write_text(manifest.model_dump_json(indent=2), encoding="utf-8")

    print(f"Wrote manifest to {out_path}")
    print(f"  Seed: {manifest.seed_sentences} sents -> {manifest.seed_noun_tokens} noun tokens "
          f"({manifest.seed_unique_forms} unique forms, {manifest.seed_unique_lemmas} unique lemmas)")
    print(f"  Unlabelled raw corpus: {manifest.unlabelled_sentences} sents -> "
          f"{manifest.unlabelled_unique_tokens} unique raw surface tokens")
    print(f"  Dev full: {manifest.dev_sentences} sents -> {manifest.dev_noun_tokens} noun tokens "
          f"(train∩dev dup sents: {manifest.dev_duplicate_train_sent_ids})")
    print(f"  Dev common slice: {len({r.sent_id for r in bundle.dev_common_slice})} sents -> "
          f"{manifest.dev_common_slice_size} noun tokens")
    print(f"  Test split downloaded: {manifest.test_downloaded}")

    for label, subset in [("dev_full", bundle.dev_nouns), ("dev_common_slice", bundle.dev_common_slice)]:
        cats = Counter(r.category for r in subset)
        seen_f = sum(1 for r in subset if r.form in bundle.seed_forms)
        unseen_f_seen_l = sum(1 for r in subset if r.form not in bundle.seed_forms and r.lemma in bundle.seed_lemmas)
        unseen_l = sum(1 for r in subset if r.form not in bundle.seed_forms and r.lemma not in bundle.seed_lemmas)
        n = len(subset)
        print(f"\n[{label}] n={n}: seen_form={seen_f} ({100*seen_f/n:.1f}%), "
              f"unseen_f_seen_l={unseen_f_seen_l} ({100*unseen_f_seen_l/n:.1f}%), "
              f"unseen_lemma={unseen_l} ({100*unseen_l/n:.1f}%)")
        for cat, cnt in cats.most_common():
            print(f"  {cat:28s}: {cnt:4d} ({100*cnt/n:5.1f}%)")


if __name__ == "__main__":
    main()
