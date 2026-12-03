#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
echo "============================================"
echo " FORGE — Test Automation & Quality Studio"
echo "============================================"
python3 -c "import sys; assert sys.version_info >= (3, 11), 'Python 3.11+ required'"
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
cat <<'MSG'

Setup complete. On Linux, Qt needs a few system libraries:

  Debian/Ubuntu:
    sudo apt install libgl1 libegl1 libxkbcommon-x11-0 libxcb-cursor0 \
                     libxcb-icccm4 libxcb-keysyms1 libxcb-shape0

Launch with:  ./launch_linux.sh
MSG
