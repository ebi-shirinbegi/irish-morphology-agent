# UD Irish IDT Data Audit & Evaluation Protocol (v1)

Audited on 7 December 2026 on pinned release `a0f9f5aca253e793be73af2daf566fe3ff4e4aa8` of [UD Irish IDT](https://universaldependencies.org/treebanks/ga_idt/index.html) (Teresa Lynn et al., CC BY-SA 3.0).

## 1. File Integrity & Hygiene

| Split | File | SHA-256 (prefix) | Sentences | Tokens | `NOUN` Tokens | Missing Lemmas | MWTs / Empty | Non-NFC |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Train | `data/ga_idt-ud-train.conllu` | `4d3bc888ae5c...` | 4,005 | 95,881 | 28,399 | 0 | 0 / 0 | 0 |
| Dev | `data/ga_idt-ud-dev.conllu` | `82909526e809...` | 451 (429 with ≥1 NOUN) | 10,000 | 2,640 | 0 | 0 / 0 | 0 |
| Test | `data/ga_idt-ud-test.conllu` | *Locked / Not downloaded* | - | - | - | - | - | - |

- **Unicode normalization**: 100% of tokens in `train` and `dev` are already NFC. All forms and lemmas are normalized via NFC + lowercasing (`normalize_token`), preserving `raw_form` and `sentence` for contextual LLM prompts.
- **Exact split overlap discovered**: Three sentences in official UD `dev` appear verbatim in `train`:
  - `dev=649` == `train=1949` (*"Cuirfidh gach imreoir fáilte..."*)
  - `dev=774` == `train=1047` (*"Is beag planda a fhásann i dteocht faoi bhun 4C."*)
  - `dev=874` == `train=1222` (*"Ba chóir go gcuirfí ar chumas an pháiste..."*)
  - Additionally, 3 sentences sampled into the labelled seed had verbatim duplicates elsewhere inside `train`.
- **Mitigation**: All 3 train∩dev duplicate sentences are excluded from both the labelled seed and the unlabelled raw corpus; intra-train seed duplicates are excluded from the unlabelled corpus. The evaluator reports **both** full official UD `dev` (`n = 2,640`) and deduplicated `dev` (`n = 2,609` excluding those 3 sentences). Verified automatically by `tests/test_data_isolation.py`.

## 2. Simulated Low-Resource Fieldwork Protocol (`configs/protocol_v1.json`)

Using all 28,399 training nouns gives 74.8% form overlap with `dev` (simple lookup alone achieves 83.5%), which measures memorization rather than low-resource morphological induction. Following the project brief (pp. 2–3), we hide the full treebank annotations and expose ONLY:

1. **Labelled seed (`seed_sentences = 50`, `seed = 42`)**: 50 complete sentences yielding **367 labelled noun tokens** (319 unique forms, 276 unique lemmas), with `form`, `lemma`, `prev_word`, `next_word`, and `sentence`. **Gold UD `FEATS`, `XPOS`, and `DEPREL` are strictly hidden from all induction tools and agents.**
2. **Unlabelled raw Irish corpus**: The remaining **3,949 training sentences** stripped of all CoNLL-U annotations (plain raw lowercased surface tokens only; 12,680 unique raw surface types). Importantly, **79.8% (2,107 / 2,640)** of `dev` gold noun lemmas appear as raw surface tokens in `train`, making unlabelled corpus attestation a linguistically authentic, leakage-free verification signal for fieldwork hypotheses.
3. **Full dev evaluation (`n = 2,640` nouns)**: Hidden from all induction tools; gold `FEATS` are read *only* by the post-hoc evaluator for diagnostic error categorization.
4. **Pre-declared common dev slice (`42` sampled non-duplicate dev sentences, `seed = 2026` → `205` noun tokens across 37 noun-bearing sentences)**: Locked *before* running any LLM, so local Qwen models, GPT-5, deterministic baselines, and agentic systems are compared on the exact same paired sentence clusters.

### Generalization Strata under the 50-Sentence Seed

| Split | Total Nouns | Seen Form | Unseen Form, Seen Lemma | Unseen Lemma |
| --- | ---: | ---: | ---: | ---: |
| `dev_full` | 2,640 | 440 (16.7%) | 330 (12.5%) | 1,870 (70.8%) |
| `dev_common_slice` | 205 | 30 (14.6%) | 29 (14.1%) | 146 (71.2%) |

Over **83%** of `dev` tokens are unseen surface forms and **>70%** are completely unseen lemmas, so this split tests real rule generalization instead of memorization.

## 3. Linguistic & Morphological Breakdown of `dev` Nouns

| Diagnostic Category | `dev_full` (n=2,640) | `dev_common_slice` (n=205) | Representative Examples |
| --- | ---: | ---: | --- |
| `identity` (uninflected base) | 1,336 (50.6%) | 98 (47.8%) | `leanbh → leanbh`, `cur → cur` |
| `prefix_lenition` (séimhiú only) | 459 (17.4%) | 31 (15.1%) | `ghaelscoil → gaelscoil`, `thaobh → taobh` |
| `suffix_inflection` (plural/genitive/slenderization) | 413 (15.6%) | 33 (16.1%) | `dúshláin → dúshlán`, `preátaí → preáta`, `foirne → foireann` |
| `mutation_plus_inflection` (composed!) | 153 (5.8%) | 13 (6.3%) | `phoill → poll`, `mbliana → bliain`, `huimhreacha → uimhir`, `gcimí → cime` |
| `prefix_eclipsis` (urú only) | 134 (5.1%) | 13 (6.3%) | `dtaca → taca`, `gcuid → cuid`, `bpopghrúpa → popghrúpa` |
| `stem_or_irregular` | 55 (2.1%) | 6 (2.9%) | `fir → fear`, `poist → post`, `áir → ár` |
| `prefix_t_prothesis` | 30 (1.1%) | 3 (1.5%) | `t-ainm → ainm`, `tseachtain → seachtain` |
| `typo_foreign_abbr` | 26 (1.0%) | 4 (2.0%) | `amhranaí → amhránaí`, `Co. → contae`, `Hill → hill` |
| `prefix_other` | 22 (0.8%) | 3 (1.5%) | `daoine → duine` (suppletive) |
| `prefix_h_prothesis` | 12 (0.5%) | 1 (0.5%) | `hoíche → oíche`, `haois → aois` |

### Key Linguistic Observations Driving System Design

1. **Prefix-only ceiling**: Pure prefix rules cannot exceed ~75% accuracy on unseen forms because **21.4%** of `dev` nouns involve suffix/stem inflection (15.6%) or **simultaneous initial mutation + suffix inflection** (5.8%). A composable two-stage pipeline (`initial mutation → lexicon check → suffix/stem rule`) is necessary.
2. **Right-context conditioning**: Naive suffix stripping (pilot `evaluate.py`) turns eclipsis pairs (`gcéile → céile`, `bhfód → fód`) into over-generalized deletions (`g → ""`, `bh → ""`), corrupting unmutated `g-` words (`geata → eata`) and lenited `bh-` words (`bhaint → aint`). Rules must preserve right context (`gc → c`, `bhf → f` prioritized above `bh → b`, `h` before `[aeiouáéíóú]`).
3. **Sentential trigger and disambiguation cues**: Preceding words strongly predict mutation type, such as `i`/`na`/`an` before eclipsis, `a`/`an`/`ar`/`do`/`de` before lenition, `na`/`le`/`sna` before `h`-prothesis, `an`/`sa`/`den` before `t-`/`ts`-prothesis, and `go dtí` (`lemma = dtí`, compound preposition) vs `i dtí` / `an tí` (`lemma = teach`).
4. **Hard annotation ceiling (~1.0%–3.1%)**: 26 `dev` tokens have `Typo=Yes`, `Foreign=Yes`, or `Abbr=Yes` (e.g., `Co. → contae`, `Dr. → dochtúir`, missing fadas like `amhranaí → amhránaí`), and 55 are irregular/stem-internal alternations.
