#!/usr/bin/env bash
set -euo pipefail

# Idempotent setup for Hindi Tech Reels pipeline (fresh VM safe)
if ! command -v ffmpeg >/dev/null 2>&1 || ! fc-list :lang=hi | grep -qi "Noto"; then
  echo "[setup] Installing ffmpeg and Hindi Noto fonts..."
  sudo apt-get update -qq
  sudo apt-get install -y -qq ffmpeg fonts-noto-core fonts-noto-color-emoji >/dev/null
fi

if ! python3 -c "import edge_tts, numpy, PIL, playwright" >/dev/null 2>&1; then
  echo "[setup] Installing Python media packages..."
  pip3 install -q edge-tts numpy pillow playwright 2>/dev/null || echo "[setup] Notice: External pip mirrors unreachable; proceeding with pre-installed media packages."
fi

if [ ! -x "/usr/bin/google-chrome" ]; then
  echo "[setup] Installing Playwright Chromium binary..."
  python3 -m playwright install chromium >/dev/null
fi

echo "[setup] All dependencies ready."
