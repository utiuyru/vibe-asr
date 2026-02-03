#!/bin/zsh
set -euo pipefail

SCRIPT_DIR="$(cd -- "$(dirname -- "$0")" && pwd)"
cd "$SCRIPT_DIR"

export TK_SILENCE_DEPRECATION=1

if [[ ! -d ".venv" ]]; then
  python3 -m venv .venv
fi

source .venv/bin/activate
python -m pip install -i https://pypi.org/simple --upgrade pip >/dev/null
pip install -i https://pypi.org/simple -r requirements.txt
python -u run.py
