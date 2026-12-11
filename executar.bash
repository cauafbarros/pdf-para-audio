#!/usr/bin/env bash
set -euo pipefail

# Diretório raiz do projeto (onde este arquivo .bash está localizado)
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"

PDF_DIR="$SCRIPT_DIR/pdf"
AUDIO_DIR="$SCRIPT_DIR/pdf-audio"
VENV_DIR="$SCRIPT_DIR/.venv"
REQ_FILE="$SCRIPT_DIR/requirements.txt"

# Garante que as pastas de entrada e saída existam
mkdir -p "$PDF_DIR" "$AUDIO_DIR"

# Detecta o executável Python dentro do .venv (Windows Git Bash ou Linux/WSL)
find_venv_python() {
    if [[ -x "$VENV_DIR/Scripts/python.exe" ]]; then
        echo "$VENV_DIR/Scripts/python.exe"
    elif [[ -x "$VENV_DIR/bin/python" ]]; then
        echo "$VENV_DIR/bin/python"
    else
        return 1
    fi
}

PYTHON_BIN=""
if ! PYTHON_BIN="$(find_venv_python)"; then
    echo "[setup] Ambiente virtual (.venv) não encontrado. Criando agora..."
    if command -v python3 >/dev/null 2>&1; then
        python3 -m venv "$VENV_DIR"
    elif command -v python >/dev/null 2>&1; then
        python -m venv "$VENV_DIR"
    else
        echo "[erro] Python não encontrado no PATH. Instale Python 3.10+ e tente novamente." >&2
        exit 1
    fi

    PYTHON_BIN="$(find_venv_python)"
    echo "[setup] Instalando dependências de requirements.txt..."
    "$PYTHON_BIN" -m pip install -r "$REQ_FILE"
fi

# Verifica se as dependências principais estão instaladas no .venv
if ! "$PYTHON_BIN" -c "import pymupdf, edge_tts, imageio_ffmpeg, mutagen, rich" >/dev/null 2>&1; then
    echo "[setup] Dependências ausentes no .venv. Instalando de requirements.txt..."
    "$PYTHON_BIN" -m pip install -r "$REQ_FILE"
fi

# Executa o script que lê a pasta 'pdf' e salva os .mp3 em 'pdf-audio'
TARGET_SCRIPT="$SCRIPT_DIR/processar_pasta.py"
if [[ "$PYTHON_BIN" == *.exe ]] && command -v wslpath >/dev/null 2>&1; then
    TARGET_SCRIPT="$(wslpath -w "$TARGET_SCRIPT")"
fi

exec "$PYTHON_BIN" "$TARGET_SCRIPT" "$@"
