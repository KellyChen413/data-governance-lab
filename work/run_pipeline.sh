#!/usr/bin/env bash
# 一個指令跑完整條流程：bash run_pipeline.sh [原始資料目錄]
set -euo pipefail
cd "$(dirname "$0")"
PY=$(command -v python3 || command -v python)
"$PY" main.py "$@"
