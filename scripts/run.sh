#!/bin/bash
# Chạy Ontology Studio ở http://127.0.0.1:8030 (chỉ trên máy này).
# Dùng bash (không zsh): dịch vụ nền launchd chỉ đọc được ~/Documents qua bash.
cd "$(dirname "$0")/.." || exit 1
export PATH="$HOME/.local/bin:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
exec .venv/bin/uvicorn studio.app:app --host 127.0.0.1 --port "${ONTO_PORT:-8030}"
