#!/usr/bin/env bash
# SciLit - one command to install and start the demo (Linux / macOS):  bash scripts/demo.sh
set -e
cd "$(dirname "$0")/.."
[ -d .venv ] || python3 -m venv .venv
.venv/bin/python -m pip install --quiet -e ".[dev]"
.venv/bin/python -m scilit.evaluation.frozen check
[ -f data/index/structure/bm25.pkl ] || { echo "No index in data/: build the corpus first (README)."; exit 1; }
.venv/bin/python -m uvicorn scilit.api.main:app --port 8000
