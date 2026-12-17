# Irish Morphology Agent

An agentic NLP system that induces, validates, and persists an inspectable Irish noun morphology resource (lexicon plus conditioned prefix and suffix rules) from a tiny 50-sentence labelled seed and 3,949 raw unlabelled sentences. Built with a local 8B model (`qwen3:8b`), deterministic validation, FastAPI and MCP tools, and an offline web workbench.

## Held-out test results (`UD Irish IDT`, zero tuning on test)

| Method | Full Test (`n=2,603`) | Common Slice (`n=219`) | Unseen Lemmas (Full) | Cost / Runtime |
| --- | ---: | ---: | ---: | --- |
| `identity` (copy input) | 51.4% | 51.6% | 53.0% | Offline, <0.01s |
| `seed_lookup` (50 sents) | 57.7% | 58.0% | 53.0% | Offline, <0.01s |
| `direct_qwen3:8b` (0-shot) | - | 60.7% | - | $0.00, 179.9s |
| `naive_prefix_miner` | 69.5% | 70.3% | 65.6% | Offline, <0.01s |
| `conditioned_prefix_miner` | 73.1% | 74.4% | 70.1% | Offline, <0.01s |
| `conditioned_corpus_miner` | 79.7% | 82.2% | 77.6% | Offline, <0.01s |
| **`agent_qwen3:8b` (3-stage, 31 rules)** | **82.6%** | **84.5%** | **80.2%** | **$0.00, offline** |
| `direct_gpt-5.4` (0-shot) | - | 94.1% | - | $0.1232 |

- **+23.7 pts over direct `qwen3:8b`** on the paired 219-token test slice (`84.5%` vs `60.7%`, sentence bootstrap `p < 0.001`) using the exact same 8B model.
- **+2.9 pts over the strongest deterministic miner** on full held-out test (`82.6%` vs `79.7%`, `p < 0.001`).
- Solves **97.6%** of lenition, **98.1%** of eclipsis, **100.0%** of `t-`/`ts`-prothesis, **82.4%** of `h`-prothesis, and **100.0%** (68/68) of composed `prefix_then_lexicon` forms with zero seed regressions.

## Architecture

```mermaid
flowchart LR
    A["Permitted Data (50 labelled sents + 3,949 raw sents)"] --> B["Fieldwork Toolkit (FastAPI + MCP)"]
    B --> C["3-Stage Local Agent (qwen3:8b)"]
    C --> D["Dual-Track Validator (Seed + Corpus Attestation)"]
    D --> E["Versioned Resource Store (resource.json + trace.jsonl)"]
    E --> F["Offline Composable Lemmatizer & Web Workbench"]
```

## Quickstart

Requires Python 3.11+. One command sets up `.venv`, fetches pinned UD Irish IDT `train` and `dev` splits, runs all tests, and starts the offline-ready web workbench at `http://127.0.0.1:8765`:

```sh
sh run.sh
```

Or run with Docker:

```sh
docker build -t irish-morphology-agent .
docker run -p 8765:8765 irish-morphology-agent
```

## Web workbench, REST API, and MCP server

The web interface loads saved snapshots (`examples/agent_qwen3/` works offline without Ollama) so you can test Irish noun lemmatization, inspect rule evidence, view dev/test tables, and replay recorded agent traces:

```sh
.venv/bin/uvicorn irish_agent.api_server:app --host 127.0.0.1 --port 8765
curl "http://127.0.0.1:8765/api/lemmatize?form=gcimí&prev_word=na&run_id=examples/agent_qwen3"
```

Start the MCP server over `stdio`:

```sh
.venv/bin/python -m irish_agent.mcp_server --run-dir runs/mcp_session
```

## Reproduce experiments

Local `qwen3:8b` runs use Ollama at zero API cost. Put an optional OpenAI key in `.env` (see `.env.example`) only if running the `gpt-5.4` comparison.

```sh
.venv/bin/python scripts/audit_data.py
.venv/bin/python scripts/run_baselines.py --out runs/baselines_v2 --ollama-models qwen3:8b --few-shot
.venv/bin/python scripts/run_agent.py --out runs/agent_qwen3_graph_full --model qwen3:8b --mode full --max-steps 20
.venv/bin/python scripts/run_agent.py --out runs/agent_via_api --model qwen3:8b --via-api http://127.0.0.1:8765
.venv/bin/python scripts/run_final_test.py --out runs/final_test_v1 --skip-llms
.venv/bin/python scripts/export_errors.py
```

## Repository layout

```text
configs/       pinned split protocol (protocol_v1.json)
docs/          DATA_AUDIT.md, EXPERIMENTS.md, ERROR_REVIEW.md
examples/      offline agent replay snapshot, error sample, final test reports
notebooks/     01_irish_ud_exploration.ipynb
paper/         IEEE conference paper (paper.tex, references.bib, paper.pdf, figures/)
report/        group technical report (group_report.docx)
scripts/       data audit, baselines, agent runner, final test, error export, report builders
src/           irish_agent package (agent, tools, store, morphology, providers, FastAPI, MCP)
tests/         22 unit and integration tests (split isolation, rules, tools, servers)
```

## Credits

Data comes from [UD Irish IDT](https://universaldependencies.org/treebanks/ga_idt/index.html) by Teresa Lynn and contributors (CC BY-SA 3.0).
Authors: Mohammad Ebrahim SHARIFI, Yawen ZHANG, and Muhammad Ibrar Ul HASSAN (M2 Computational Linguistics (CL), Université Paris Cité).
