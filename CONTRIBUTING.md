# Team workflow and folder map

Each team member works on their own git branch and opens a pull request into `main`.
Do not commit raw data files (`data/`), local model runs (`runs/`), virtualenvs (`.venv/`), or API keys (`.env`).
Do not download or inspect `ga_idt-ud-test.conllu` until the final frozen evaluation.

## Folder ownership

- **Ebrahim** (implementation, experiments, evaluation, API/MCP/UI):
  - `src/irish_agent/`, `configs/`, `scripts/`, `tests/`, `docs/EXPERIMENTS.md`
- **Yawen** (dataset overview, preparation notebook, error review):
  - `docs/DATASET_OVERVIEW.md` (target: 9 Dec)
  - `notebooks/` for the preparation notebook and 10 explained examples (target: 12 Dec)
  - `docs/ERROR_REVIEW.md` using the exported error table and template (target: 24 Dec)
- **Ibrar** (related work, LaTeX skeleton, independent setup check):
  - `docs/RELATED_WORK.md` for paper shortlist, comparison table, and draft (targets: 10 and 14 Dec)
  - `paper/` for the IEEE LaTeX skeleton and paper sources (target: 17 Dec)
  - Independent setup verification from `README.md` (target: 28 Dec)

## Quick git commands

```sh
git checkout -b your-name/task-name
git add <your-files>
git commit -m "Short clear summary"
git push -u origin your-name/task-name
```
