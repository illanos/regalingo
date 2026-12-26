#!/usr/bin/env bash
# Arranca Regalingo. La primera vez instala uv (si falta), Python y las dependencias.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$PATH"

if ! command -v uv >/dev/null 2>&1; then
  echo "Instalando uv (se encarga de Python; solo la primera vez, sin sudo)..."
  if command -v curl >/dev/null 2>&1; then
    curl -LsSf https://astral.sh/uv/install.sh | sh
  elif command -v wget >/dev/null 2>&1; then
    wget -qO- https://astral.sh/uv/install.sh | sh
  else
    echo "Falta curl. Instálalo con: sudo apt install curl"
    exit 1
  fi
fi

exec uv run --no-dev python -m app "$@"
