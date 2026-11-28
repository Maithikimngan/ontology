#!/bin/zsh
# Chạy Ontology Studio ở http://127.0.0.1:8030 (chỉ trên máy này).
cd "${0:A:h}/.." || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
exec .venv/bin/uvicorn studio.app:app --host 127.0.0.1 --port "${ONTO_PORT:-8030}"
