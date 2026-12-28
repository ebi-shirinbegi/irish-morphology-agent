# Irish Morphology Agent

A local 8B language model (`qwen3:8b`) reaches only **60.7%** accuracy when prompted directly on Irish noun lemmatization under a 50-sentence labelled budget. Instead of calling the model word by word at test time, this agent inspects residual errors, probes 3,949 raw unlabelled Irish sentences, checks candidate edits with a dual-track validator, and compiles a deterministic **31-rule JSON resource** that runs offline in under 0.1 s at `$0` runtime cost.

On the frozen held-out [UD Irish IDT](https://universaldependencies.org/treebanks/ga_idt/index.html) test split (`n = 2,603` nouns, zero test tuning), the compiled agent reaches **82.6%** accuracy (`97.6%` lenition, `98.1%` eclipsis, `100.0%` `t-`prothesis) and **84.5%** on a paired 219-token test slice, beating direct `qwen3:8b` by **+23.7 points** (`p < 0.001`). A no-LLM control (`agent_always_accept`) that runs the exact same pipeline and validator without `qwen3:8b` reaches **82.5%** (`p = 0.78`), showing the gain comes from candidate mining, corpus checks, and validation rather than the 8B model's own accept/reject choices.

## Results at a Glance

![Held-out test comparison across baselines, local 8B agent, ablations, and gpt-5.4](docs/figures/fig_test_comparison.png)

| Method | Test Full (`n = 2,603`) | Common Slice (`n = 219`) | Unseen Lemmas (Full) | Cost / Inference Speed |
| --- | ---: | ---: | ---: | --- |
| `identity` (copy lowercase) | 51.4% | 51.6% | 53.0% | Offline, <0.1 s |
| `seed_lookup` (50 sents) | 57.7% | 58.0% | 53.0% | Offline, <0.1 s |
| `direct_qwen3:8b` (0-shot) | - | 60.7% | - | `$0.00`, 179.9s (219 tok) |
| `naive_prefix_miner` | 69.5% | 70.3% | 65.6% | Offline, <0.1 s |
| `conditioned_prefix_miner` | 73.1% | 74.4% | 70.1% | Offline, <0.1 s |
| `conditioned_corpus_miner` | 79.7% | 82.2% | 77.6% | Offline, <0.1 s |
| `agent_always_accept` (no LLM control) | 82.5% | - | 80.5% | Offline, <0.1 s |
| **`agent_qwen3:8b` (3-stage, 31 rules)** | **82.6%** | **84.5%** | **80.2%** | **`$0.00`, <0.1 s offline** |
| `direct_gpt-5.4` (0-shot) | - | 94.1% | - | `$0.1232` (219 tok) |

- **+23.7 points over direct `qwen3:8b`** on the paired 219-token test slice (`84.5%` vs `60.7%`, 1,000-resample sentence bootstrap `p < 0.001`) using the exact same 8B model.
- **+2.9 points over the strongest deterministic miner** (`conditioned_corpus_miner`, `82.6%` vs `79.7%`, `p < 0.001`) and **+9.8 points** over ablating Track B raw-corpus probing (`72.8%`).
- **No-LLM control matches the 8B agent**: accepting every mined candidate without `qwen3:8b` keeps the same 31 rewrites and scores `82.5%` on test (`p = 0.78` vs `82.6%`), so candidate mining, corpus checks, and the validator drive the gain over all five deterministic baselines.
- **Strong on prefixes, clear ceiling on stems**: the 31 rules solve `97.6%` of lenition, `98.1%` of eclipsis, `100.0%` of `t-`/`ts-`prothesis, and `100.0%` (`68/68`) of `prefix_then_lexicon` forms, while `conditioned_corpus_miner` stays slightly ahead on pure suffix inflections (`49.0%` vs `46.3%`) and irregular stem vowels (`2.7%`) explain the remaining gap below `gpt-5.4`.

![Held-out test accuracy broken down by Irish morphological category](docs/figures/fig_categories.png)

## How It Works

![System architecture linking the 3-stage agent, FastAPI/MCP tool server, dual-track validator, and offline lemmatizer](docs/figures/fig_architecture.png)

1. **Strict low-resource split**: only 50 labelled sentences (367 nouns, gold UD `FEATS` hidden) and 3,949 raw lowercase unlabelled sentences (12,680 surface types, zero overlap with dev) are visible during induction.
2. **Stateful 3-stage fieldwork loop**: `qwen3:8b` runs sequentially through Seed Prefix Induction (Stage 1), Unsupervised Corpus Scan (Stage 2, recovering six rare mutations like `t-`, `n-`, vowel-guarded `h`, `ph`, `dt`, `sh`), and Corpus-Checked Suffixes (Stage 3).
3. **Dual-track validation & offline inference**: `propose_rule` checks net seed fixes plus raw-corpus surface attestation before saving `resource.json` (`31` active rules, `6` rejected hypotheses). Test-time lemmatization then runs a deterministic cascade (`lexicon -> prefix -> lexicon -> suffix`) with full audit evidence IDs.

## Why Loop Engineering Matters for 8B Models

![Development accuracy across seven loop engineering iterations from 55.8% to 78.5%](docs/figures/fig_iterations.png)

Standard open-ended ReAct loops stalled on `qwen3:8b`: `v1` saved 0 rules across 8 steps (`55.8%`), `v2` copied literal prompt hints onto unrelated prefixes (`58.6%`), and `v3`/`v4` got stuck repeating rejected rules or long chat histories (`67.3%` to `70.2%`). Switching to a one-turn compressed state brief, boolean `vowel_only` schema flags instead of raw regexes, and single-retry validation error feedback dropped invalid calls to zero and lifted dev accuracy to **78.5%** (`31` active rules, `6` caught rejections).

## Quickstart

Requires Python 3.11+. One command creates `.venv`, fetches pinned UD Irish IDT `train` and `dev` splits with checksum checks, runs all 23 tests, and starts the offline web workbench at `http://127.0.0.1:8765`:

```sh
sh run.sh
```

Or run in Docker:

```sh
docker build -t irish-morphology-agent .
docker run -p 8765:8765 irish-morphology-agent
```

## Web Workbench, REST API, and MCP Server

The local workbench loads `examples/agent_qwen3/` offline without Ollama so you can test interactive Irish lemmatization, filter the 31 active and 6 rejected rules, inspect bootstrap reports, and replay execution traces:

```sh
.venv/bin/uvicorn irish_agent.api_server:app --host 127.0.0.1 --port 8765
curl "http://127.0.0.1:8765/api/lemmatize?form=gcimí&prev_word=na&run_id=examples/agent_qwen3"
```

Start the MCP tool server over `stdio`:

```sh
.venv/bin/python -m irish_agent.mcp_server --run-dir runs/mcp_session
```

## Reproduce Experiments

These commands run offline from a fresh clone (after `sh run.sh` has created `.venv` and fetched the data), without Ollama or an API key:

```sh
.venv/bin/python scripts/audit_data.py
.venv/bin/python scripts/run_baselines.py
.venv/bin/python scripts/run_agent.py --provider always_accept --out runs/agent_always_accept
.venv/bin/python scripts/run_final_test.py --skip-llms
.venv/bin/python scripts/export_errors.py
```

Results go to `runs/`. `run_final_test.py` uses the committed `examples/agent_qwen3/resource.json` when there is no local agent run, skips systems that have not been run, and changes `examples/final_test_v1/` only with `--update-examples`.

Local `qwen3:8b` runs use Ollama at `$0` API cost. Put an optional OpenAI key in `.env` (see `.env.example`) only if running the `gpt-5.4` comparison:

```sh
.venv/bin/python scripts/run_baselines.py --ollama-models qwen3:8b --few-shot
.venv/bin/python scripts/run_agent.py --out runs/agent_qwen3_graph_full --mode full --max-steps 20
.venv/bin/python scripts/run_agent.py --out runs/agent_qwen3_no_corpus --mode no_corpus_track --max-steps 20
.venv/bin/python scripts/run_agent.py --out runs/agent_qwen3_no_validation --mode no_validation --max-steps 20
.venv/bin/python scripts/run_agent.py --out runs/agent_qwen3_no_persistence --mode no_persistence --max-steps 20
.venv/bin/python scripts/run_agent.py --out runs/agent_via_api --via-api http://127.0.0.1:8765
```

Figures need matplotlib and overwrite `docs/figures/`:

```sh
.venv/bin/pip install "matplotlib>=3.8,<4.0"
.venv/bin/python scripts/generate_figures.py
```

## Repository Layout

```text
configs/       pinned low-resource protocol (protocol_v1.json)
docs/          DATA_AUDIT.md, EXPERIMENTS.md, ERROR_REVIEW.md, RELATED_WORK.md, and figures/
examples/      offline agent replay snapshot, 50 error cases, held-out test reports, no-LLM control
notebooks/     01_irish_ud_exploration.ipynb
scripts/       audit, baselines, agent runner, final test, error export, figure plotter
src/           irish_agent package (agent, tools, store, morphology, providers, FastAPI, MCP)
tests/         23 unit and integration tests (split isolation, rules, tools, servers)
```

## Credits

Data comes from [UD Irish IDT](https://universaldependencies.org/treebanks/ga_idt/index.html) by Teresa Lynn and Jennifer Foster (CC BY-SA 3.0).  
Authors: Mohammad Ebrahim Sharifi, Yawen Zhang, and Muhammad Ibrar Ul Hassan (M2 Computational Linguistics, Université Paris Cité).
