# Experiment Log: Irish Morphology Agent

All numbers below come directly from saved JSON outputs under `runs/` (and the compact replay snapshot in `examples/agent_qwen3/`). The held-out test split (`ga_idt-ud-test.conllu`) has not been downloaded or used.

## Setup and Protocol

- **Dataset**: UD Irish IDT release commit `a0f9f5aca253e793be73af2daf566fe3ff4e4aa8` (CC BY-SA 3.0).
- **Split protocol (`configs/protocol_v1.json`)**:
  - Labelled seed: 50 sentences (367 noun tokens, 319 unique forms, 276 unique lemmas). Gold UD `FEATS` and `DEPREL` are hidden from all induction tools.
  - Raw unlabelled corpus: 3,949 training sentences stripped of all annotations (12,680 raw surface word types). Zero sentence overlap with seed or dev.
  - Full dev split: 2,640 noun tokens across 429 noun-bearing sentences (83.3% unseen forms, 70.8% unseen lemmas). We also report deduplicated accuracy excluding the 3 verbatim train/dev duplicate sentences.
  - Pre-declared common dev slice: 42 sampled non-duplicate dev sentences (205 noun tokens across 37 noun-bearing sentences), locked before running any LLM so local Qwen, GPT-5, baselines, and agents are evaluated on the exact same sentences.
- **Hardware**: MacBook M4, 24 GB unified memory (17.8 GiB Metal VRAM via Ollama 0.40.12). Paid API spend so far: $0.00.

## 1. Full Dev Comparison (`n = 2,640` nouns)

| System | Token Acc (95% CI) | Dedup Acc | Lemma Macro | Unseen Forms (`n=2,200`) | Unseen Lemmas (`n=1,870`) | Active Rules |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `identity` | **50.6%** (1336/2640) [48.5, 52.8] | 50.7% | 50.0% | 47.3% | 50.2% | 0 |
| `seed_lookup` | **55.8%** (1472/2640) [53.5, 57.8] | 55.8% | 52.0% | 47.3% | 50.2% | 0 |
| `naive_prefix_miner` | **68.1%** (1799/2640) [66.3, 69.9] | 68.1% | 63.8% | 62.1% | 63.4% | 8 |
| `conditioned_prefix_miner` | **71.7%** (1894/2640) [69.9, 73.6] | 71.8% | 68.7% | 66.5% | 67.7% | 14 |
| `conditioned_corpus_miner` | **75.3%** (1989/2640) [73.5, 77.1] | 75.4% | 73.2% | 70.8% | 71.7% | 26 |
| `agent_qwen3:8b` (3-stage full) | **78.5%** (2072/2640) [76.6, 80.2] | 78.5% | 76.3% | 74.6% | 75.1% | 31 |

Paired sentence-level bootstrap comparisons for `agent_qwen3:8b` (3-stage full) on `dev_full`:
- vs `seed_lookup`: **+22.7 pts**, 95% CI `[+20.6, +24.9]`, `p < 0.001` (657 fixes, 57 breaks).
- vs `naive_prefix_miner`: **+10.3 pts**, 95% CI `[+8.9, +11.8]`, `p < 0.001` (320 fixes, 47 breaks).
- vs `conditioned_prefix_miner`: **+6.7 pts**, 95% CI `[+5.5, +8.0]`, `p < 0.001` (222 fixes, 44 breaks).
- vs `conditioned_corpus_miner`: **+3.1 pts**, 95% CI `[+2.4, +3.9]`, `p < 0.001` (96 fixes, 13 breaks).

## 2. Pre-Declared Common Dev Slice (`n = 205` nouns)

| System | Token Acc (95% CI) | Lemma Macro | Unseen Forms (`n=175`) | Unseen Lemmas (`n=146`) | Inference Cost / Speed |
| --- | --- | ---: | ---: | ---: | --- |
| `identity` | **47.8%** (98/205) [40.4, 56.6] | 47.9% | 42.9% | 45.9% | Offline, <0.01s |
| `seed_lookup` | **51.2%** (105/205) [43.4, 60.0] | 50.6% | 42.9% | 45.9% | Offline, <0.01s |
| `direct_qwen2.5:7b` (0-shot) | **54.1%** (111/205) [48.5, 61.0] | 54.4% | 51.4% | 51.4% | 199.6s (0.97s/tok) |
| `direct_qwen3:8b` (0-shot) | **61.0%** (125/205) [53.0, 69.4] | 62.0% | 58.3% | 58.9% | 252.6s (1.23s/tok) |
| `naive_prefix_miner` | **65.8%** (135/205) [59.0, 73.1] | 64.2% | 60.0% | 64.4% | Offline, <0.01s |
| `conditioned_prefix_miner` | **69.8%** (143/205) [63.6, 76.5] | 68.7% | 64.6% | 68.5% | Offline, <0.01s |
| `conditioned_corpus_miner` | **73.7%** (151/205) [67.9, 79.8] | 73.5% | 69.1% | 71.9% | Offline, <0.01s |
| `agent_qwen3:8b` (3-stage full) | **75.6%** (155/205) [70.3, 81.4] | 75.5% | 71.4% | 73.3% | Offline, <0.01s (after 348s induction) |
| `direct_gpt-5` (0-shot) | *Pending OpenAI budget confirmation* | - | - | - | - |

Using the exact same 8B model (`qwen3:8b`), compiling a persistent rule resource beats direct zero-shot prediction by **+14.6 percentage points** (75.6% vs 61.0%) while running offline in milliseconds per token.

## 3. Agent Design Iterations (Loop Engineering Log)

All iterations ran locally with `qwen3:8b` (`think=False`) on the exact same 50-sentence seed:

| Iteration | Architecture Change | Steps | Active / Rejected | Dev Full Acc | Slice Acc | Key Trace Lesson |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `v1` (`agent_qwen3_full`) | Open-ended loop, 8 tools, 10 optional params, separate validate/save | 8 | 0 / 0 | 55.8% | 51.2% | 8B model filled random `prev_words` and `new=""`, never called save |
| `v2` (`agent_qwen3_v2`) | 5 tools, atomic `propose_rule`, literal `"th"->"t"` prompt example | 18 | 2 / 12 | 58.6% | 55.1% | Literal example caused model to copy `"new": "t"` onto unrelated prefixes |
| `v3` (`agent_qwen3_v3`) | Removed literal example, JSON ReAct (`thought` first), added `mine_patterns` | 29 | 8 / 5 | 67.3% | 66.8% | Beat direct Qwen3 (+5.8 pts), but repeated rejected `dao->du` because candidates were unfiltered |
| `v4` (`agent_qwen3_v4`) | Filtered rejected rules out of `mine_patterns`, surfaced candidates in brief | 26 | 12 / 14 | 70.2% | 69.3% | Beat `naive_prefix_miner` (+2.0 pts, p<0.001), but 6-turn history caused duplicate ping-pong |
| `v5` (`agent_qwen3_v5`) | Compact state brief, 1-turn history window, 3-phase status field | 25 | 16 / 7 | 71.7% | 69.8% | 2.4x faster; matched `conditioned_prefix_miner`, stopped early before suffixes |
| `v6` (`agent_qwen3_v6`) | Stronger duplicate guard + unsupervised raw-corpus prefix scan | 26 | 14 / 12 | 71.2% | 69.3% | Raw regex string leaked onto consonant rules (`gh`, `ts`) |
| **Final (`agent_qwen3_graph_full`)** | **3-stage stateful graph agent + constrained `vowel_only` boolean + 1-retry self-correction** | **38** | **31 / 6** | **78.5%** | **75.6%** | **Zero invalid calls, 0 seed regressions, beat every baseline (`p < 0.001`)** |

## 4. Controlled Ablations on the 3-Stage `qwen3:8b` Agent (`dev_full`, `n = 2,640`)

| Condition | Active / Rejected | Dev Full Acc (95% CI) | Unseen Lemmas | Observation |
| --- | ---: | --- | ---: | --- |
| `full` (`agent_qwen3_graph_full`) | 31 / 6 | **78.5%** (2072/2640) [76.6, 80.2] | 75.1% | Full system: all 9 lenitions, 7 eclipses, `t-`/`ts`/`n-`/`h`, 11 guarded suffixes |
| `no_corpus_track` (`agent_qwen3_no_corpus`) | 12 / 18 | **71.7%** (1894/2640) [70.0, 73.6] | 68.1% | **-6.8 pts drop**: loses rare unlabelled prefixes and all corpus-guarded suffixes |
| `no_validation` (`agent_qwen3_no_validation`) | 34 / 0 | **78.5%** (2071/2640) [76.6, 80.2] | 75.0% | Lets 3 noisy rules slip in (`dao->du`, `ithe->th`, `thaí->""`), hurting precision |
| `no_persistence` (`agent_qwen3_no_persistence`) | 31 / 6 | **79.0%** (2085/2640) [77.1, 80.7] | 75.7% | Within the structured 3-stage graph, hiding `active_rules` only changed one flag on `ph->p` (`require_corpus_attestation=False` vs `True`, +13 unseen `ph` tokens). By contrast, in open-ended ReAct (`v3` vs `v4`), persistence of rejected rules was essential to prevent repetition loops. |

## 5. Morphological Category Breakdown (`dev_full`, `n = 2,640`)

| Diagnostic Category | Count | `naive_prefix_miner` | `conditioned_corpus_miner` | `agent_qwen3:8b` (full) |
| --- | ---: | ---: | ---: | ---: |
| `identity` | 1,336 | 95.0% | 95.4% | 95.2% |
| `prefix_lenition` | 459 | 84.5% | 87.6% | **95.6%** |
| `prefix_eclipsis` | 134 | 54.5% | 81.3% | **96.3%** |
| `prefix_t_prothesis` | 30 | 10.0% | 40.0% | **96.7%** |
| `prefix_h_prothesis` | 12 | 100.0% | 16.7% | **83.3%** |
| `suffix_inflection` | 413 | 4.8% | **34.4%** | 32.5% |
| `mutation_plus_inflection` | 153 | 11.1% | 20.3% | **27.5%** |
| `stem_or_irregular` | 55 | 9.1% | 9.1% | 9.1% |
| `typo_foreign_abbr` | 26 | 0.0% | 0.0% | 0.0% |

Direct `qwen3:8b` zero-shot on the 205-token common slice failed heavily on `prefix_lenition` (32.3%, leaving `ar dhaonra -> dhaonra`, `an bhearna -> bhearna`), dropped fadas (`i gcás -> cas`), and edited base words (`mr. -> mac`). The agent's compiled resource solves over **95%** of lenition, eclipsis, and t-prothesis, **83.3%** of h-prothesis, and **100%** (61/61) of composed `prefix_then_lexicon` forms.
