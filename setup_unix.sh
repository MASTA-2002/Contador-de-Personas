#!/usr/bin/env bash
# Preparar entorno en macOS y Linux. Ejecutar: bash setup_unix.sh
set -euo pipefail
cd "$(dirname "$0")"

PYTHON=""
for candidate in python3.12 python3.11 python3.10 python3; do
    if command -v "$candidate" >/dev/null 2>&1; then
        PYTHON="$candidate"
        break
    fi
done

if [[ -z "$PYTHON" ]]; then
    echo "No se encontró Python 3. Instala Python 3.10-3.12 y vuelve a ejecutar este script."
    exit 1
fi

echo "Usando $($PYTHON --version)"
if ! "$PYTHON" -c "import venv, ensurepip" >/dev/null 2>&1; then
    echo "Falta el módulo venv/ensurepip. En Debian/Ubuntu: sudo apt install python3-venv"
    exit 1
fi
if [[ ! -d .venv ]]; then
    "$PYTHON" -m venv .venv
fi
VENV_PYTHON=".venv/bin/python"
"$VENV_PYTHON" -m pip install --upgrade pip
"$VENV_PYTHON" -m pip install -r requirements.txt

if [[ ! -f config.json ]]; then
    cp config.example.json config.json
    chmod 600 config.json
    echo "Se creó config.json a partir de config.example.json. Edítalo antes de iniciar."
fi
echo
echo "Instalación completada. Ejecuta: bash iniciar_unix.sh"
