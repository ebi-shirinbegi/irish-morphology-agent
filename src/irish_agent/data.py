"""UD Irish IDT data loader, morphological categorizer, and strict split isolation."""

from __future__ import annotations

from collections import Counter
import hashlib
import json
from pathlib import Path
import random
from typing import Any
import unicodedata

from irish_agent.schemas import (
    EvalNounExample,
    PublicNounExample,
    SplitManifest,
    UnlabelledNounQuery,
)

REPO_ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = REPO_ROOT / "data"
CONFIG_PATH = REPO_ROOT / "configs" / "protocol_v1.json"


def normalize_text(text: str) -> str:
    return unicodedata.normalize("NFC", text)


def normalize_token(text: str) -> str:
    return unicodedata.normalize("NFC", text).lower()


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_protocol(path: Path = CONFIG_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def parse_conllu_sentences(path: Path) -> list[dict]:
    """Parse a CoNLL-U file into sentences, ignoring MWT ranges and empty nodes."""
    sentences: list[dict] = []
    sent_id = ""
    text = ""
    tokens: list[dict] = []

    def flush() -> None:
        if tokens:
            sentences.append({"sent_id": sent_id, "text": normalize_text(text), "tokens": list(tokens)})
            tokens.clear()

    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            flush()
            sent_id = ""
            text = ""
        elif line.startswith("# sent_id = "):
            sent_id = line[12:].strip()
        elif line.startswith("# text = "):
            text = line[9:].strip()
        elif not line.startswith("#"):
            fields = line.split("\t")
            if len(fields) < 10 or not fields[0].isdigit():
                continue
            tokens.append(
                {
                    "tok_id": int(fields[0]),
                    "raw_form": normalize_text(fields[1]),
                    "form": normalize_token(fields[1]),
                    "raw_lemma": normalize_text(fields[2]),
                    "lemma": normalize_token(fields[2]),
                    "upos": fields[3],
                    "xpos": fields[4],
                    "feats": fields[5],
                    "head": fields[6],
                    "deprel": fields[7],
                }
            )
    flush()
    return sentences


def classify_noun_change(form: str, lemma: str, feats: str) -> str:
    """Assign a mutually exclusive diagnostic category (evaluator-only, uses UD FEATS)."""
    if form == lemma:
        return "identity"
    if any(tag in feats for tag in ("Typo=Yes", "Foreign=Yes", "Abbr=Yes")):
        return "typo_foreign_abbr"

    # Longest common suffix -> check pure initial mutation
    i = 0
    while i < len(form) and i < len(lemma) and form[-(i + 1)] == lemma[-(i + 1)]:
        i += 1
    p_old = form[: len(form) - i]
    p_new = lemma[: len(lemma) - i]
    pure_prefix = i >= 2 and len(p_old) <= 3 and len(p_new) <= 2 and p_old != p_new

    # Longest common prefix -> check pure suffix/stem-end inflection
    j = 0
    while j < len(form) and j < len(lemma) and form[j] == lemma[j]:
        j += 1
    s_old = form[j:]
    s_new = lemma[j:]
    pure_suffix = j >= 2 and len(s_old) <= 6 and len(s_new) <= 5 and s_old != s_new

    has_mut_feat = any(k in feats for k in ("Form=Len", "Form=Ecl", "Form=HPref", "Form=Emp"))

    if pure_prefix and not pure_suffix:
        if "Form=Len" in feats:
            return "prefix_lenition"
        if "Form=Ecl" in feats:
            return "prefix_eclipsis"
        if "Form=HPref" in feats:
            return "prefix_h_prothesis"
        if form.startswith(("t-", "ts")):
            return "prefix_t_prothesis"
        return "prefix_other"

    if pure_suffix and not pure_prefix:
        return "suffix_inflection"

    if has_mut_feat or form.startswith(
        ("t-", "ts", "n-", "bhf", "bh", "ch", "dh", "fh", "gh", "mh", "ph", "sh", "th", "mb", "gc", "nd", "ng", "bp", "dt")
    ):
        # Verify the start actually differs before labeling as mutation + inflection
        if form[:2] != lemma[:2]:
            return "mutation_plus_inflection"

    return "stem_or_irregular"


def _extract_nouns(
    sentences: list[dict],
    *,
    include_eval_fields: bool,
    duplicate_sent_ids: set[str] | None = None,
) -> list[PublicNounExample] | list[EvalNounExample]:
    dup_ids = duplicate_sent_ids or set()
    rows: list = []
    for sent in sentences:
        toks = sent["tokens"]
        for idx, tok in enumerate(toks):
            if tok["upos"] != "NOUN" or tok["raw_lemma"] == "_":
                continue
            prev_word = toks[idx - 1]["form"] if idx > 0 else "<BOS>"
            next_word = toks[idx + 1]["form"] if idx + 1 < len(toks) else "<EOS>"
            common = dict(
                id=f"{sent['sent_id']}/{tok['tok_id']}",
                sent_id=sent["sent_id"],
                tok_id=tok["tok_id"],
                form=tok["form"],
                raw_form=tok["raw_form"],
                lemma=tok["lemma"],
                prev_word=prev_word,
                next_word=next_word,
                sentence=sent["text"],
            )
            if include_eval_fields:
                rows.append(
                    EvalNounExample(
                        **common,
                        raw_lemma=tok["raw_lemma"],
                        feats=tok["feats"],
                        deprel=tok["deprel"],
                        category=classify_noun_change(tok["form"], tok["lemma"], tok["feats"]),
                        is_duplicate_of_train=sent["sent_id"] in dup_ids,
                    )
                )
            else:
                rows.append(PublicNounExample(**common))
    return rows


def to_unlabelled_query(example: PublicNounExample | EvalNounExample) -> UnlabelledNounQuery:
    """Strip gold lemma and evaluator-only metadata before inference."""
    return UnlabelledNounQuery(
        id=example.id,
        sent_id=example.sent_id,
        tok_id=example.tok_id,
        form=example.form,
        raw_form=example.raw_form,
        prev_word=example.prev_word,
        next_word=example.next_word,
        sentence=example.sentence,
    )


class DatasetBundle:
    """Holds strictly isolated permitted induction data and hidden development evaluation data.

    - `seed_nouns`: ONLY labelled examples exposed to the induction agent / rule miners (NO UD FEATS).
    - `unlabelled_sentences` & `unlabelled_vocab`: plain raw surface text from non-seed train sentences
      (NO lemmas, NO POS tags, NO UD FEATS, NO dev duplicates).
    - `dev_nouns` & `dev_common_slice`: hidden evaluation sets used ONLY by the evaluator.
    - Test split is NEVER loaded here.
    """

    def __init__(self, data_dir: Path = DATA_DIR, protocol: dict | None = None):
        self.data_dir = Path(data_dir)
        self.protocol = protocol or load_protocol()

        train_path = self.data_dir / "ga_idt-ud-train.conllu"
        dev_path = self.data_dir / "ga_idt-ud-dev.conllu"
        test_path = self.data_dir / "ga_idt-ud-test.conllu"

        if not train_path.exists() or not dev_path.exists():
            raise FileNotFoundError(
                f"Missing UD Irish IDT train/dev files in {self.data_dir}. Run `sh prepare.sh` first."
            )

        self.train_sha256 = sha256_file(train_path)
        self.dev_sha256 = sha256_file(dev_path)
        self.test_downloaded = test_path.exists()

        train_sents = parse_conllu_sentences(train_path)
        dev_sents = parse_conllu_sentences(dev_path)

        # Detect exact sentence text duplicates between official UD train and dev
        dev_text_set = {s["text"].strip().lower() for s in dev_sents}
        train_text_set = {s["text"].strip().lower() for s in train_sents}
        self.train_dup_sent_ids = {
            s["sent_id"] for s in train_sents if s["text"].strip().lower() in dev_text_set
        }
        self.dev_dup_sent_ids = sorted(
            s["sent_id"] for s in dev_sents if s["text"].strip().lower() in train_text_set
        )

        # Optionally exclude the 3 exact train∩dev duplicate sentences from ALL induction data
        if self.protocol.get("exclude_dev_duplicates_from_train", True):
            clean_train_sents = [s for s in train_sents if s["sent_id"] not in self.train_dup_sent_ids]
        else:
            clean_train_sents = list(train_sents)

        # Deterministic sentence-level sampling for labelled low-resource seed
        seed_n = int(self.protocol["seed_sentences"])
        seed_rng = random.Random(int(self.protocol["seed_random_seed"]))
        seed_indices = set(seed_rng.sample(range(len(clean_train_sents)), seed_n))

        seed_sents = [s for idx, s in enumerate(clean_train_sents) if idx in seed_indices]
        seed_text_set = {s["text"].strip().lower() for s in seed_sents}
        unlabelled_train_sents = [
            s
            for idx, s in enumerate(clean_train_sents)
            if idx not in seed_indices and s["text"].strip().lower() not in seed_text_set
        ]

        # 1. Permitted labelled seed (NO UD FEATS / DEPREL exposed)
        self.seed_nouns: list[PublicNounExample] = _extract_nouns(seed_sents, include_eval_fields=False)

        # 2. Permitted unlabelled raw Irish corpus (raw surface text only, zero annotations)
        self.unlabelled_sentences: list[dict[str, Any]] = [
            {
                "sent_id": s["sent_id"],
                "text": s["text"],
                "tokens": [t["form"] for t in s["tokens"]],
            }
            for s in unlabelled_train_sents
        ]
        self.unlabelled_vocab: Counter[str] = Counter()
        self.unlabelled_bigrams: Counter[tuple[str, str]] = Counter()
        for s in self.unlabelled_sentences:
            toks = s["tokens"]
            self.unlabelled_vocab.update(toks)
            for i, tok in enumerate(toks):
                prev = toks[i - 1] if i > 0 else "<BOS>"
                self.unlabelled_bigrams[(prev, tok)] += 1

        # 3. Evaluator-only dev split
        dev_dup_set = set(self.dev_dup_sent_ids)
        self.dev_nouns: list[EvalNounExample] = _extract_nouns(
            dev_sents, include_eval_fields=True, duplicate_sent_ids=dev_dup_set
        )

        # 4. Pre-declared fixed sentence-level common slice of dev (for paired Qwen vs GPT-5 comparison)
        clean_dev_sents = [s for s in dev_sents if s["sent_id"] not in dev_dup_set]
        slice_n = int(self.protocol["dev_common_slice_sentences"])
        slice_rng = random.Random(int(self.protocol["dev_common_slice_seed"]))
        slice_sents = slice_rng.sample(clean_dev_sents, slice_n)
        self.dev_common_slice: list[EvalNounExample] = _extract_nouns(
            slice_sents, include_eval_fields=True, duplicate_sent_ids=dev_dup_set
        )

        # Also keep raw seed form/lemma sets for generalization strata in evaluator
        self.seed_forms: set[str] = {r.form for r in self.seed_nouns}
        self.seed_lemmas: set[str] = {r.lemma for r in self.seed_nouns}

    def build_manifest(self) -> SplitManifest:
        return SplitManifest(
            dataset_name=self.protocol["dataset_name"],
            release_commit=self.protocol["release_commit"],
            license=self.protocol["license"],
            normalization=self.protocol["normalization"],
            train_sha256=self.train_sha256,
            dev_sha256=self.dev_sha256,
            test_downloaded=self.test_downloaded,
            seed_sentences=int(self.protocol["seed_sentences"]),
            seed_random_seed=int(self.protocol["seed_random_seed"]),
            seed_noun_tokens=len(self.seed_nouns),
            seed_unique_forms=len(self.seed_forms),
            seed_unique_lemmas=len(self.seed_lemmas),
            unlabelled_sentences=len(self.unlabelled_sentences),
            unlabelled_unique_tokens=len(self.unlabelled_vocab),
            dev_sentences=len({r.sent_id for r in self.dev_nouns}),
            dev_noun_tokens=len(self.dev_nouns),
            dev_duplicate_train_sent_ids=self.dev_dup_sent_ids,
            dev_common_slice_size=len(self.dev_common_slice),
            dev_common_slice_seed=int(self.protocol["dev_common_slice_seed"]),
            dev_common_slice_ids=[r.id for r in self.dev_common_slice],
        )
