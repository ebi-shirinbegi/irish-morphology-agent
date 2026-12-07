# AI Agents final project

M2 TAL, Université Paris Cité. Topic 1: **Agentic ML for Low-Resource Languages: Automating Linguistic Resource Creation**.

Team: **Mohammad Ebrahim SHARIFI**, **Yawen ZHANG**, and **Muhammad Ibrar Ul HASSAN**. Submission: **31 December 2026**. Target language: **Irish**. Working focus: morphological resource induction and lemmatization.

Compute: **Local development on Mohammad Ebrahim's MacBook M4 with 24 GB unified memory**, with local notebooks for exploration and Google Colab as an optional experiment runner. Budget: free-first, with limited existing OpenAI credit available for essential experiments.

- [Project plan](docs/PROJECT_PLAN.md): scope, experimental design, architecture, responsibilities, schedule, and completion checklist.
- [Course map](docs/COURSE_MAP.md): relevant concepts from the five slide decks and how we will apply them.
- [Compute options](docs/COMPUTE_OPTIONS.md): initial provider checks and a plan for controlling costs.

The assignment PDF, course slides, and IEEE LaTeX template are available in the original course materials.

Current stage: local Irish noun pilot and development evaluation.

## Run the Irish noun pilot

Use Python 3 and Ollama with the model `qwen2.5:7b`. This pilot uses the existing 7B model on the project Mac. Start Ollama, then run these commands from the team checkout. Choose a fresh output directory for each run.

```sh
sh prepare.sh
python3 pilot.py --examples 30 --out runs/my-pilot
python3 evaluate.py runs/my-pilot
python3 demo.py runs/my-pilot/resource.json
```

Open http://127.0.0.1:8765 for the lookup interface. The same service exposes `GET /api/lemma?form=ghrian`. The lookup uses the saved resource and runs without a model server.

The pilot gives Qwen labelled examples from 160 sampled training nouns. It can inspect matching examples, propose an initial spelling change, or stop. Python checks proposals against the seed, saves accepted rules, and logs prompts, observations and token usage. Scoring uses lowercased lemma exact match. Gold noun tags select the task population. Results therefore concern noun lemmatization with a small labelled seed.

Training and development data come from [UD Irish IDT](https://universaldependencies.org/treebanks/ga_idt/index.html), by Teresa Lynn and contributors, distributed under CC BY-SA 3.0. The preparation script pins the release commit and verifies both checksums. Per-run predictions and traces stay in the local runs directory.
