#!/usr/bin/env bash

set -e

PROJECT_DIR="$(cd "$(dirname "$0")" && pwd)"
cd "$PROJECT_DIR"

echo
echo "=================================================="
echo "Smart TV Performance Analyzer - Kurulum"
echo "=================================================="
echo

if [ "$(uname -s)" != "Linux" ]; then
    echo "HATA: Bu kurulum şu anda Linux içindir."
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "Python3 bulunamadı."
    exit 1
fi

python3 - <<'PY'
import sys

if sys.version_info < (3, 10):
    print("HATA: Python 3.10 veya üzeri gerekli.")
    raise SystemExit(1)

print(
    "Python:",
    ".".join(map(str, sys.version_info[:3]))
)
PY

echo
echo "Sistem bağımlılıkları kontrol ediliyor..."

missing_system=0

python3 -c "import tkinter" \
    >/dev/null 2>&1 \
    || missing_system=1

command -v script \
    >/dev/null 2>&1 \
    || missing_system=1

command -v xdg-open \
    >/dev/null 2>&1 \
    || missing_system=1

command -v picocom \
    >/dev/null 2>&1 \
    || missing_system=1

if [ "$missing_system" -eq 1 ]; then

    if command -v apt-get >/dev/null 2>&1; then

        echo
        echo "Eksik sistem paketleri kurulacak."
        echo

        sudo apt-get update

        sudo apt-get install -y \
            python3-venv \
            python3-tk \
            util-linux \
            xdg-utils \
            picocom

    else

        echo
        echo "HATA: Bazı sistem paketleri eksik."
        echo "python3-tk, python3-venv, util-linux"
        echo "ve xdg-utils paketlerini kur."
        exit 1

    fi
fi

echo
echo "Python sanal ortamı hazırlanıyor..."

if [ ! -d ".venv" ]; then
    python3 -m venv .venv
fi

.venv/bin/python -m pip install \
    --upgrade pip

.venv/bin/python -m pip install \
    -r requirements.txt

mkdir -p data/runs
mkdir -p reports/runs
mkdir -p .gui_status

chmod +x run_gui.sh 2>/dev/null || true

echo
echo "=================================================="
echo "Kurulum tamamlandı."
echo "=================================================="
echo
echo "Uygulamayı çalıştırmak için:"
echo
echo "    ./run_gui.sh"
echo
