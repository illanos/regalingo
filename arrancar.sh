#!/usr/bin/env bash
# Arranca Regalingo. La primera vez descarga Python y las dependencias.
set -euo pipefail
cd "$(dirname "$0")"
export PATH="$HOME/.local/bin:$PATH"

if ! command -v uv >/dev/null 2>&1; then
  echo "Falta uv. Instálalo con:"
  echo "  curl -LsSf https://astral.sh/uv/install.sh | sh"
  exit 1
fi

exec uv run python -m app "$@"
