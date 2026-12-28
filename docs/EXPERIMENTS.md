# Experiment Log: Irish Morphology Agent

All numbers below come directly from saved JSON outputs under `runs/` (with compact metric snapshots saved in `examples/`). Total paid OpenAI API spend across the entire project (5-token pilot, 205-token dev slice, and 219-token held-out test slice) is **$0.2438**.

## Setup and Protocol

- **Dataset**: UD Irish IDT release commit `a0f9f5aca253e793be73af2daf566fe3ff4e4aa8` (CC BY-SA 3.0).
- **Split protocol (`configs/protocol_v1.json`)**:
  - Labelled seed: 50 sentences (367 noun tokens, 319 unique forms, 276 unique lemmas). Gold UD `FEATS` and `DEPREL` are hidden from all induction tools.
  - Raw unlabelled corpus: 3,949 training sentences stripped of all annotations (12,680 raw surface word types). Zero sentence overlap with seed or dev.
  - Full dev split: 2,640 noun tokens across 429 noun-bearing sentences (83.3% unseen forms, 70.8% unseen lemmas). Three verbatim train/dev duplicate sentences are flagged for deduplicated reporting.
  - Pre-declared common dev slice: 42 sampled non-duplicate dev sentences (205 noun tokens across 37 noun-bearing sentences), locked before running any LLM.
  - Held-out test split (`ga_idt-ud-test.conllu`): kept untouched until all baselines, prompts, and agent rules were frozen, then evaluated once (`n = 2,603` nouns across 415 noun-bearing sentences; 3 verbatim train/test duplicate sentences flagged; fixed 42-sentence common test slice = 219 nouns).
- **Model notes**:
  - **Local small model**: `qwen3:8b` (5.2 GB, Metal ggml runner on MacBook M4 24 GB) with `think=False`. We also installed `qwen3.5:9b` (7.6 GB), but Ollama 0.40.12 crashed on Apple Silicon MLX with `mlx runner exited unexpectedly: signal: broken pipe` even with `qwen3:8b` unloaded, so `qwen3.5:9b` could not be benchmarked locally.
  - **Frontier model**: The assignment names `gpt-5`. Because OpenAI returned 404 (`The model gpt-5 has been deprecated`) on our account, we evaluated the active flagship **`gpt-5.4`** with `reasoning_effort="none"` (`$0.1206` on dev slice, `$0.1232` on test slice).

## 1. Development Results (`dev_full`, `n = 2,640` and `dev_common_slice`, `n = 205`)

### Full Dev Split (`n = 2,640` nouns)

| System | Token Acc (95% CI) | Dedup Acc | Lemma Macro | Unseen Forms (`n=2,200`) | Unseen Lemmas (`n=1,870`) | Active Rules |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| `identity` | **50.6%** (1336/2640) [48.5, 52.8] | 50.7% | 50.0% | 47.3% | 50.2% | 0 |
| `seed_lookup` | **55.8%** (1472/2640) [53.5, 57.8] | 55.8% | 52.0% | 47.3% | 50.2% | 0 |
| `naive_prefix_miner` | **68.1%** (1799/2640) [66.3, 69.9] | 68.1% | 63.8% | 62.1% | 63.4% | 8 |
| `conditioned_prefix_miner` | **71.7%** (1894/2640) [69.9, 73.6] | 71.8% | 68.7% | 66.5% | 67.7% | 14 |
| `conditioned_corpus_miner` | **75.3%** (1989/2640) [73.5, 77.1] | 75.4% | 73.2% | 70.8% | 71.7% | 26 |
| `agent_qwen3:8b` (3-stage full) | **78.5%** (2072/2640) [76.6, 80.2] | 78.5% | 76.3% | 74.6% | 75.1% | 31 |

### Common Dev Slice (`n = 205` nouns)

| System | Token Acc (95% CI) | Lemma Macro | Unseen Forms (`n=175`) | Unseen Lemmas (`n=146`) | Cost / Runtime |
| --- | --- | ---: | ---: | ---: | --- |
| `identity` | **47.8%** (98/205) [40.4, 56.6] | 47.9% | 42.9% | 45.9% | Offline, <0.01s |
| `seed_lookup` | **51.2%** (105/205) [43.4, 60.0] | 50.6% | 42.9% | 45.9% | Offline, <0.01s |
| `direct_qwen2.5:7b` (0-shot) | **54.1%** (111/205) [48.5, 61.0] | 54.4% | 51.4% | 51.4% | $0.00, 199.6s |
| `direct_qwen3:8b` (0-shot) | **61.0%** (125/205) [53.0, 69.4] | 62.0% | 58.3% | 58.9% | $0.00, 252.6s |
| `direct_qwen3:8b` (8-shot) | **61.0%** (125/205) [53.7, 68.9] | 61.0% | 57.1% | 56.9% | $0.00, 227.4s |
| `naive_prefix_miner` | **65.8%** (135/205) [59.0, 73.1] | 64.2% | 60.0% | 64.4% | Offline, <0.01s |
| `conditioned_prefix_miner` | **69.8%** (143/205) [63.6, 76.5] | 68.7% | 64.6% | 68.5% | Offline, <0.01s |
| `conditioned_corpus_miner` | **73.7%** (151/205) [67.9, 79.8] | 73.5% | 69.1% | 71.9% | Offline, <0.01s |
| `agent_qwen3:8b` (3-stage full) | **75.6%** (155/205) [70.3, 81.4] | 75.5% | 71.4% | 73.3% | $0.00, offline after 348s induction |
| `direct_gpt-5.4` (0-shot) | **93.7%** (192/205) [90.7, 96.8] | 93.2% | 92.6% | 91.1% | $0.1206 (5 pilot + 200) |

Adding 8 seed few-shot examples did not improve direct `qwen3:8b` (61.0% -> 61.0%), whereas compiling a persistent rule resource with the same `qwen3:8b` model jumped to **75.6%** (+14.6 pts) on the slice and **78.5%** on full dev.

## 2. Final Frozen Held-Out Test Results (`ga_idt-ud-test.conllu`)

All resources below were frozen from dev with zero tuning on test. Artifacts: `examples/final_test_v1/` and `runs/final_test_v1/`.

### Full Test Split (`n = 2,603` nouns; 83.1% unseen forms, 70.5% unseen lemmas)

| System | Token Acc (95% CI) | Dedup Acc | Lemma Macro | Unseen Forms (`n=2,163`) | Unseen Lemmas (`n=1,836`) |
| --- | --- | ---: | ---: | ---: | ---: |
| `identity` | **51.4%** (1339/2603) [48.8, 54.1] | 51.4% | 51.6% | 49.5% | 53.0% |
| `seed_lookup` | **57.7%** (1501/2603) [55.5, 59.9] | 57.6% | 53.4% | 49.5% | 53.0% |
| `naive_prefix_miner` | **69.5%** (1808/2603) [67.1, 71.9] | 69.4% | 65.2% | 63.7% | 65.6% |
| `conditioned_prefix_miner` | **73.1%** (1903/2603) [70.7, 75.6] | 73.1% | 70.1% | 68.1% | 70.1% |
| `conditioned_corpus_miner` | **79.7%** (2075/2603) [77.8, 81.6] | 79.7% | 76.9% | 76.0% | 77.6% |
| **`agent_qwen3:8b` (full)** | **82.6%** (2150/2603) [80.7, 84.4] | **82.6%** | **80.0%** | **79.5%** | **80.2%** |
| `agent_qwen3:8b` (`no_corpus_track`) | **72.8%** (1895/2603) [70.5, 75.1] | 72.8% | 69.5% | 67.7% | 69.7% |
| `agent_qwen3:8b` (`no_validation`) | **82.5%** (2147/2603) [80.6, 84.3] | 82.5% | 79.9% | 79.4% | 80.1% |
| `agent_qwen3:8b` (`no_persistence`) | **82.8%** (2156/2603) [81.0, 84.6] | 82.8% | 80.4% | 79.8% | 80.6% |

Paired sentence-level bootstrap on `test_full` (`n = 2,603`):
- `agent_qwen3:8b` vs `seed_lookup`: **+24.9 pts**, 95% CI `[+23.1, +26.9]`, `p < 0.001` (694 fixes, 45 breaks).
- `agent_qwen3:8b` vs `naive_prefix_miner`: **+13.1 pts**, 95% CI `[+11.6, +14.7]`, `p < 0.001` (375 fixes, 33 breaks).
- `agent_qwen3:8b` vs `conditioned_prefix_miner`: **+9.5 pts**, 95% CI `[+8.1, +10.9]`, `p < 0.001` (277 fixes, 30 breaks).
- `agent_qwen3:8b` vs `conditioned_corpus_miner`: **+2.9 pts**, 95% CI `[+2.1, +3.7]`, `p < 0.001` (91 fixes, 16 breaks).

### Common Test Slice (`n = 219` nouns across 42 non-duplicate test sentences)

| System | Token Acc (95% CI) | Lemma Macro | Unseen Forms (`n=179`) | Unseen Lemmas (`n=163`) | Cost / Runtime |
| --- | --- | ---: | ---: | ---: | --- |
| `identity` | **51.6%** (113/219) [44.2, 58.5] | 53.3% | 48.6% | 51.5% | Offline, <0.01s |
| `seed_lookup` | **58.0%** (127/219) [52.0, 64.0] | 57.7% | 48.6% | 51.5% | Offline, <0.01s |
| `direct_qwen3:8b` (0-shot) | **60.7%** (133/219) [51.8, 67.9] | 60.7% | 58.1% | 59.5% | $0.00, 179.9s |
| `naive_prefix_miner` | **70.3%** (154/219) [64.1, 76.3] | 68.4% | 63.7% | 66.3% | Offline, <0.01s |
| `conditioned_prefix_miner` | **74.4%** (163/219) [68.5, 79.9] | 74.0% | 68.7% | 71.2% | Offline, <0.01s |
| `conditioned_corpus_miner` | **82.2%** (180/219) [75.9, 87.5] | 82.1% | 78.2% | 81.0% | Offline, <0.01s |
| `agent_qwen3:8b` (full) | **84.5%** (185/219) [79.8, 88.9] | 84.2% | 81.0% | 82.2% | $0.00, offline |
| `direct_gpt-5.4` (0-shot) | **94.1%** (206/219) [91.3, 97.1] | 93.2% | 93.3% | 93.2% | $0.1232 (33.3k in, 2.7k out) |

Paired sentence-level bootstrap on `test_common_slice`:
- `agent_qwen3:8b` vs `direct_qwen3:8b`: **+23.7 pts**, 95% CI `[+17.8, +31.7]`, `p < 0.001` (62 fixes, 10 breaks).
- `agent_qwen3:8b` vs `direct_gpt-5.4`: **-9.6 pts**, 95% CI `[-14.8, -4.9]`, `p < 0.001` (agent fixes 9 tokens where GPT-5.4 errs, GPT-5.4 solves 30 unseen suffix/irregular tokens).

## 3. Agent Design Iterations (Loop Engineering Log on Dev)

| Iteration | Architecture Change | Steps | Active / Rejected | Dev Full Acc | Slice Acc | Key Trace Lesson |
| --- | --- | ---: | ---: | ---: | ---: | --- |
| `v1` (`agent_qwen3_full`) | Open-ended loop, 8 tools, 10 optional params, separate validate/save | 8 | 0 / 0 | 55.8% | 51.2% | 8B model filled random `prev_words` and `new=""`, never called save |
| `v2` (`agent_qwen3_v2`) | 5 tools, atomic `propose_rule`, literal `"th"->"t"` prompt example | 18 | 2 / 12 | 58.6% | 55.1% | Literal example caused model to copy `"new": "t"` onto unrelated prefixes |
| `v3` (`agent_qwen3_v3`) | Removed literal example, JSON ReAct (`thought` first), added `mine_patterns` | 29 | 8 / 5 | 67.3% | 66.8% | Beat direct Qwen3 (+5.8 pts), but repeated rejected `dao->du` because candidates were unfiltered |
| `v4` (`agent_qwen3_v4`) | Filtered rejected rules out of `mine_patterns`, surfaced candidates in brief | 26 | 12 / 14 | 70.2% | 69.3% | Beat `naive_prefix_miner` (+2.0 pts, p<0.001), but 6-turn history caused duplicate ping-pong |
| `v5` (`agent_qwen3_v5`) | Compact state brief, 1-turn history window, 3-phase status field | 25 | 16 / 7 | 71.7% | 69.8% | 2.4x faster; matched `conditioned_prefix_miner`, stopped early before suffixes |
| `v6` (`agent_qwen3_v6`) | Stronger duplicate guard + unsupervised raw-corpus prefix scan | 26 | 14 / 12 | 71.2% | 69.3% | Raw regex string leaked onto consonant rules (`gh`, `ts`) |
| **Final (`agent_qwen3_graph_full`)** | **3-stage stateful graph agent + constrained `vowel_only` boolean + 1-retry self-correction** | **38** | **31 / 6** | **78.5%** | **75.6%** | **Zero invalid calls, 0 seed regressions, beat every baseline (`p < 0.001`)** |

### No-LLM Control (`always_accept`)

This control was added after the held-out test had been evaluated, and nothing was tuned on it. It runs the same three stages, tools and validator, but replaces `qwen3:8b` with a provider that proposes every mined candidate unchanged. Rule flags fall back to the agent's defaults, and a rejected candidate is never revised.

| System | Dev Full | Test Full (95% CI) | Active Rules |
| --- | ---: | --- | ---: |
| `conditioned_corpus_miner` | 75.3% | 79.7% (2075/2603) [77.8, 81.6] | 26 |
| `agent_always_accept` (no LLM) | 79.1% | 82.5% (2148/2603) [80.7, 84.3] | 31 |
| `agent_qwen3:8b` (full) | 78.5% | 82.6% (2150/2603) [80.7, 84.4] | 31 |

- Both runs keep the same 31 rewrites. They differ only in flags (priority, minimum stem length, vowel guard, corpus guard) on 7 rules.
- Paired sentence bootstrap on test, `agent_qwen3:8b` vs `agent_always_accept`: +0.1 pts, 95% CI `[-0.2, +0.4]`, `p = 0.78` (10 fixes, 8 breaks).
- In the saved `qwen3:8b` trace, the model rejected one candidate (`ir -> r`) and proposed all the others.

In this pipeline the gain over `conditioned_corpus_miner` therefore comes from candidate mining, the corpus scan and the validator. We found no measurable contribution from the model's accept/reject decisions. Artifacts: `examples/always_accept_control/`.

## 4. Morphological Category Breakdown on Held-Out Test (`test_full`, `n = 2,603`)

| Diagnostic Category | Count | `naive_prefix_miner` | `conditioned_corpus_miner` | `agent_qwen3:8b` (full) |
| --- | ---: | ---: | ---: | ---: |
| `identity` | 1,339 | 95.2% | 96.0% | 95.9% |
| `prefix_lenition` | 411 | 86.1% | 90.0% | **97.6%** |
| `prefix_eclipsis` | 160 | 55.6% | 86.9% | **98.1%** |
| `prefix_t_prothesis` | 22 | 4.5% | 27.3% | **100.0%** |
| `prefix_h_prothesis` | 17 | **100.0%** | 17.6% | 82.4% |
| `suffix_inflection` | 441 | 9.5% | **49.0%** | 46.3% |
| `mutation_plus_inflection` | 143 | 16.1% | 34.3% | **43.4%** |
| `stem_or_irregular` | 37 | 2.7% | 2.7% | 2.7% |
| `typo_foreign_abbr` | 19 | **5.3%** | 0.0% | 0.0% |

On held-out test, the compiled 31-rule resource solves **97.6%** of lenition, **98.1%** of eclipsis, **100.0%** of `t-`/`ts`-prothesis, **82.4%** of `h`-prothesis, **100.0%** (68/68) of `prefix_then_lexicon` composed forms, and **78.7%** (37/47) of `prefix_and_suffix` composed forms. The remaining gap vs `gpt-5.4` (94.1% on the slice) comes almost entirely from unseen plural/genitive suffix inflections (46.3%) and stem-internal alternations (2.7%), as documented in the 50 stratified error cases in `docs/ERROR_REVIEW.md`.
