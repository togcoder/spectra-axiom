#!/usr/bin/env bash
set -euo pipefail
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
REPO_ROOT="$(cd "$SCRIPT_DIR/.." && pwd)"

if [[ -x "$REPO_ROOT/.venv/bin/python" ]]; then
  PY="$REPO_ROOT/.venv/bin/python"
else
  PY="$(command -v python3 || command -v python)"
fi

export PYTHONPATH="$REPO_ROOT/src${PYTHONPATH:+:$PYTHONPATH}"
if [[ -f "$REPO_ROOT/dist/libspectra_axiom_core.so" && -z "${SPECTRA_AXIOM_NATIVE_LIB:-}" ]]; then
  export SPECTRA_AXIOM_NATIVE_LIB="$REPO_ROOT/dist/libspectra_axiom_core.so"
fi

exec "$PY" -m spectra_axiom.cli --gui "$@"
