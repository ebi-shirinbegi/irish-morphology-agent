# Irish Morphology Agent

M2 TAL final project, Université Paris Cité (deadline: 31 December 2026).
Topic 1: Agentic ML for Low-Resource Languages (Automating Linguistic Resource Creation).
Team: Mohammad Ebrahim SHARIFI, Yawen ZHANG, and Muhammad Ibrar Ul HASSAN.

This project builds a persistent, inspectable Irish noun morphological resource (lexicon plus conditioned prefix and suffix rules) using a local 8B LLM agent (`qwen3:8b`) with deterministic validation and raw unlabelled corpus fieldwork.

## One-command setup and run

Requires Python 3.11+. Run `sh run.sh` to create `.venv`, install dependencies, download pinned UD Irish IDT data (CC BY-SA 3.0), run the test suite, and start the offline-ready web workbench at `http://127.0.0.1:8765`:

```sh
sh run.sh
```

Or run with Docker:

```sh
docker build -t irish-morphology-agent .
docker run -p 8765:8765 irish-morphology-agent
```

## Web workbench, JSON API, and MCP server

The web interface loads saved runs (`examples/agent_qwen3/` works offline without Ollama) and lets you test Irish noun lemmatization with rule derivations, inspect accepted and rejected rules, view evaluation tables, and replay recorded agent traces:

```sh
.venv/bin/uvicorn irish_agent.api_server:app --host 127.0.0.1 --port 8765
```

Example JSON lookup:

```sh
curl "http://127.0.0.1:8765/api/lemmatize?form=gcimí&prev_word=na&run_id=examples/agent_qwen3"
```

The same fieldwork tools are also served over Model Context Protocol (MCP):

```sh
.venv/bin/python -m irish_agent.mcp_server --run-dir runs/mcp_session
```

## Reproduce experiments

Put an optional OpenAI API key in `.env` (see `.env.example`) only if running the `gpt-5.4` comparison. Local `qwen3:8b` runs use Ollama for $0.

```sh
# 1. Generate dataset manifest (50-sentence seed + 3,949 raw unlabelled sentences)
.venv/bin/python scripts/audit_data.py

# 2. Run deterministic and LLM baselines on dev
.venv/bin/python scripts/run_baselines.py --out runs/baselines_v2 --ollama-models qwen3:8b --few-shot

# 3. Run the 3-stage qwen3:8b fieldwork agent (or pass --via-api http://127.0.0.1:8765)
.venv/bin/python scripts/run_agent.py --out runs/agent_qwen3_graph_full --model qwen3:8b --mode full --max-steps 20

# 4. Run frozen one-shot evaluation on held-out UD test
.venv/bin/python scripts/run_final_test.py --out runs/final_test_v1 --skip-llms

# 5. Export 50 stratified dev error examples
.venv/bin/python scripts/export_errors.py
```

## Documentation and notebooks

- [Project plan](docs/PROJECT_PLAN.md)
- [Course map](docs/COURSE_MAP.md)
- [Compute options](docs/COMPUTE_OPTIONS.md)
- [Data audit and split protocol](docs/DATA_AUDIT.md)
- [Experiment log (dev and held-out test)](docs/EXPERIMENTS.md)
- [Qualitative error review (50 dev examples)](docs/ERROR_REVIEW.md)
- [Exploration notebook](notebooks/01_irish_ud_exploration.ipynb)
- [Team workflow and folder map](CONTRIBUTING.md)

The earlier first pilot (`pilot.py`, `evaluate.py`, `demo.py`, `examples/pilot/`) is preserved for reference.
