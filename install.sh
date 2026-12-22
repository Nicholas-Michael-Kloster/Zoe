#!/usr/bin/env bash
set -euo pipefail

# Zoe v1.0.0 one-command installer (Linux / macOS / WSL)
# Usage:
#   ./install.sh
#   curl -fsSL https://raw.githubusercontent.com/Nicholas-Michael-Kloster/Zoe/main/install.sh | bash

REPO_URL="https://github.com/Nicholas-Michael-Kloster/Zoe.git"
PYTHON_BIN="${PYTHON:-python3}"

if ! command -v "$PYTHON_BIN" >/dev/null 2>&1; then
  echo "Error: python3 (>= 3.10) is required." >&2
  exit 1
fi

"$PYTHON_BIN" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' || {
  echo "Error: Python 3.10 or newer is required." >&2
  exit 1
}

SCRIPT_DIR=""
if [ -n "${BASH_SOURCE[0]:-}" ] && [ -f "${BASH_SOURCE[0]}" ]; then
  SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
fi

if [ -n "$SCRIPT_DIR" ] && [ -f "$SCRIPT_DIR/pyproject.toml" ] && [ -d "$SCRIPT_DIR/zoe_cli" ]; then
  echo "Installing Zoe from local checkout: $SCRIPT_DIR"
  "$PYTHON_BIN" -m pip install -e "$SCRIPT_DIR"
  if [ -f "$SCRIPT_DIR/guiai-lab/pyproject.toml" ]; then
    echo "Installing optional GEM workbench engine (guiai-lab)..."
    "$PYTHON_BIN" -m pip install -e "$SCRIPT_DIR/guiai-lab" --no-deps || true
  fi
else
  echo "Installing Zoe from $REPO_URL..."
  "$PYTHON_BIN" -m pip install "git+${REPO_URL}"
fi

echo ""
echo "Zoe is installed. Try:"
echo "  zoe --version"
echo "  zoe check"
echo "  zoe gate --preset tail100k"
echo "  zoe start"
