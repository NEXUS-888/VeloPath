#!/usr/bin/env bash
set -e

echo "========================================================"
echo "               VeloPath AI Launcher (Unix)"
echo "========================================================"
echo ""

if ! command -v python3 &> /dev/null; then
    echo "[ERROR] python3 could not be found!"
    exit 1
fi

if [ ! -d "venv" ]; then
    echo "[*] Creating virtual environment (venv)..."
    python3 -m venv --system-site-packages venv || python3 -m venv venv
fi

source venv/bin/activate

python3 velopath/launcher.py "$@"  # installs missing packages, finds the models, picks GPU or CPU
