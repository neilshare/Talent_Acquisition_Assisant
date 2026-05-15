#!/usr/bin/env bash
set -euo pipefail
# 从 ModelScope 下载 BGE-M3 模型到本地目录
# Usage: ./download-bge-m3.sh [target_dir]

SCRIPT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
VENV_PYTHON="$SCRIPT_DIR/backend/.venv/bin/python"
MODEL_ID="BAAI/bge-m3"
TARGET="${1:-$HOME/.cache/modelscope/hub}"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

info() { echo -e "${YELLOW}INFO${NC} $*"; }
pass() { echo -e "${GREEN}OK${NC} $*"; }

if ! $VENV_PYTHON -c "import modelscope" 2>/dev/null; then
    info "安装 modelscope..."
    $VENV_PYTHON -m pip install modelscope
fi

info "从 ModelScope 下载 $MODEL_ID → $TARGET ..."

MODEL_ID="$MODEL_ID" TARGET_DIR="$TARGET" $VENV_PYTHON -u << 'PYEOF'
import os, sys
from modelscope import snapshot_download

model_id = os.environ["MODEL_ID"]
target = os.environ["TARGET_DIR"]

print(f"Downloading {model_id} -> {target}", flush=True)
print(f"Checking local cache first...", flush=True)
local_path = snapshot_download(model_id, cache_dir=target)
print(f"OK: {local_path}", flush=True)
PYEOF

MODEL_PATH="$TARGET/$MODEL_ID"

pass "模型下载完成: $MODEL_PATH"
echo ""
info "在 backend/.env 中设置:"
echo "  LOCAL_EMBEDDING_MODEL_PATH=$MODEL_PATH"
