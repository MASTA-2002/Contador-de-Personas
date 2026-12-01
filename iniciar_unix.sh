#!/usr/bin/env bash
# Iniciar el sistema en macOS o Linux desde cualquier directorio.
# Los argumentos se pasan a main.py, p.ej.: bash iniciar_unix.sh --sin-ventana
set -euo pipefail
cd "$(dirname "$0")"

if [[ -x .venv/bin/python ]]; then
    exec .venv/bin/python main.py "$@"
fi
echo "[AVISO] No existe .venv; ejecuta 'bash setup_unix.sh'. Se intenta con python3." >&2
exec python3 main.py "$@"
