#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python3.11 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python 11_scripts/16_check_environment.py
echo "Environment ready. Run: .venv/bin/python run_all.py"
