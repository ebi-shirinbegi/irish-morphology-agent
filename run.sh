#!/bin/sh
set -eu
cd "$(dirname "$0")"

# create virtual env and install dependencies if missing
if [ ! -d ".venv" ]; then
  python3 -m venv .venv
fi
.venv/bin/pip install -q -r requirements.txt
.venv/bin/python -c "import site; from pathlib import Path; (Path(site.getsitepackages()[0]) / 'irish_agent.pth').write_text(str(Path('src').resolve()) + '\n')"

# download pinned ud irish idt train and dev files if missing
if [ ! -f "data/ga_idt-ud-train.conllu" ] || [ ! -f "data/ga_idt-ud-dev.conllu" ]; then
  sh prepare.sh
fi

# run tests and start the offline-ready web workbench
.venv/bin/pytest -q
echo "Starting Irish Morphology Agent workbench at http://127.0.0.1:8765"
exec .venv/bin/uvicorn irish_agent.api_server:app --host 127.0.0.1 --port 8765
