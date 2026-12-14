#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
cd "${BACKEND_DIR}"

echo "=================================================="
echo "  ReconX Full Kali Linux Worker Launcher"
echo "=================================================="

# 1. Install core Kali tools only if missing
if ! command -v nmap >/dev/null 2>&1 || ! command -v dig >/dev/null 2>&1 || ! command -v whois >/dev/null 2>&1; then
  echo "[1/3] Installing Kali scanner tools (first-time setup)..."
  sudo apt-get update
  sudo apt-get install -y nmap whois dnsutils openssl curl iputils-ping python3-venv python3-pip build-essential libpq-dev
else
  echo "[1/3] Kali scanner tools already installed."
fi

# 2. Install Nuclei & templates only if missing
if ! command -v nuclei >/dev/null 2>&1 && [ ! -x "${HOME}/.local/bin/nuclei" ] && [ ! -x "${BACKEND_DIR}/bin/nuclei" ]; then
  echo "[2/3] Installing Nuclei & templates (first-time setup)..."
  bash "${SCRIPT_DIR}/install_scanner_tools.sh"
else
  echo "[2/3] Nuclei already installed."
fi

# 3. Create Linux Python venv only if missing
if [ ! -f "${BACKEND_DIR}/.venv-kali/bin/activate" ]; then
  echo "[3/3] Creating Linux Python environment (.venv-kali)..."
  python3 -m venv "${BACKEND_DIR}/.venv-kali"
  source "${BACKEND_DIR}/.venv-kali/bin/activate"
  pip install --upgrade pip
  pip install -r "${BACKEND_DIR}/requirements.txt"
else
  echo "[3/3] Activating .venv-kali..."
  source "${BACKEND_DIR}/.venv-kali/bin/activate"
fi

echo ""
echo "Starting ReconX Kali Linux Worker (polling NeonDB scan_jobs)..."
echo "Press Ctrl+C to stop."
echo "=================================================="
exec python -m app.worker
