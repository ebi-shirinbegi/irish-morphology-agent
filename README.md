# Irish Morphology Agent

M2 TAL final project, Université Paris Cité (deadline: 31 December 2026).
Topic 1: Agentic ML for Low-Resource Languages (Automating Linguistic Resource Creation).
Team: Mohammad Ebrahim SHARIFI, Yawen ZHANG, and Muhammad Ibrar Ul HASSAN.

This project builds a persistent, inspectable Irish noun morphological resource (lexicon plus conditioned prefix and suffix rules) using a local 8B LLM agent (`qwen3:8b`) with deterministic validation and raw unlabelled corpus fieldwork.

## Quick setup

Requires Python 3.11+ and `sh prepare.sh` to fetch pinned UD Irish IDT `train` and `dev` splits (CC BY-SA 3.0). The held-out `test` split is intentionally not downloaded during development.

```sh
sh prepare.sh
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
.venv/bin/python -c "import site; from pathlib import Path; (Path(site.getsitepackages()[0])/'irish_agent.pth').write_text(str(Path('src').resolve())+'\n')"
.venv/bin/pytest -q
```

## Run the web workbench and tool API (offline replay ready)

Works without Ollama by loading the saved agent snapshot from `examples/agent_qwen3/` (and any local runs in `runs/`):

```sh
.venv/bin/uvicorn irish_agent.api_server:app --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765` to test Irish noun lemmatization with rule derivations, inspect accepted and rejected rules, read evaluation tables, and replay recorded agent traces.

You can also call the JSON API directly:

```sh
curl "http://127.0.0.1:8765/api/lemmatize?form=gcimí&prev_word=na&run_id=examples/agent_qwen3"
```

## Run the MCP tool server

The same shared fieldwork tools are exposed over Model Context Protocol (MCP):

```sh
.venv/bin/python -m irish_agent.mcp_server --run-dir runs/mcp_session
```

## Reproduce baselines and agent runs

Start local Ollama with `qwen3:8b` (and optionally `qwen2.5:7b`):

```sh
# 1. Generate dataset manifest (50-sentence seed + 3,949 raw unlabelled sentences)
.venv/bin/python scripts/audit_data.py

# 2. Run deterministic baselines (and optional local Qwen zero-shot baselines)
.venv/bin/python scripts/run_baselines.py --out runs/baselines_v1 --ollama-models qwen2.5:7b qwen3:8b

# 3. Run the 3-stage qwen3:8b fieldwork agent (or ablations: no_corpus_track, no_validation, no_persistence)
.venv/bin/python scripts/run_agent.py --out runs/agent_qwen3_graph_full --model qwen3:8b --mode full --max-steps 20
```

## Documentation

- [Project plan](docs/PROJECT_PLAN.md)
- [Course map](docs/COURSE_MAP.md)
- [Compute options](docs/COMPUTE_OPTIONS.md)
- [Data audit and split protocol](docs/DATA_AUDIT.md)
- [Experiment log and ablation results](docs/EXPERIMENTS.md)
- [Team workflow and folder map](CONTRIBUTING.md)

The earlier first pilot (`pilot.py`, `evaluate.py`, `demo.py`, `examples/pilot/`) is preserved intact for reference.
