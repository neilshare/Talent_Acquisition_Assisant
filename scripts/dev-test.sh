#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND_DIR="$ROOT/backend"
FRONTEND_DIR="$ROOT/frontend"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"
API_BASE="http://localhost:$BACKEND_PORT/api"
LOG_DIR="${TMPDIR}agent-ta-test"
mkdir -p "$LOG_DIR"

# curl: 静默 + 单次请求最长等待 15s
CURL="curl -s --max-time 15"

RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m'

pass()  { echo -e "${GREEN}PASS${NC} $*"; }
fail() { echo -e "${RED}FAIL${NC} $*"; }
info() { echo -e "${YELLOW}INFO${NC} $*"; }

cleanup_servers() {
    if [ -n "${BACKEND_PID:-}" ]; then kill "$BACKEND_PID" 2>/dev/null || true; fi
    if [ -n "${FRONTEND_PID:-}" ]; then kill "$FRONTEND_PID" 2>/dev/null || true; fi
}
trap cleanup_servers EXIT

# ──────────────────────────────────────────────
# 1. 进程清理
# ──────────────────────────────────────────────
info "清理端口 $BACKEND_PORT / $FRONTEND_PORT 上的进程..."
for port in $BACKEND_PORT $FRONTEND_PORT; do
    pids=$(lsof -ti :$port 2>/dev/null || true)
    if [ -n "$pids" ]; then
        echo "  杀掉端口 $port: $pids"
        kill -9 $pids 2>/dev/null || true
    fi
done
sleep 1
info "端口清理完成"

# ──────────────────────────────────────────────
# 2. 环境检查
# ──────────────────────────────────────────────
info "检查 Python 环境..."
if [ ! -f "$BACKEND_DIR/.venv/bin/python" ]; then
    fail "未找到 $BACKEND_DIR/.venv/bin/python，请先创建虚拟环境"
    exit 1
fi

info "检查 embedding 模型..."
# 模型缓存目录（ModelScope 管理的根目录）
MODEL_CACHE_ROOT="$HOME/.cache/modelscope/hub"
# 模型在此目录下的预期位置
MODEL_LOCAL_PATH="$MODEL_CACHE_ROOT/BAAI/bge-m3/BAAI/bge-m3"

check_model_ok() {
    cd "$BACKEND_DIR"
    .venv/bin/python -c "
import os
os.environ['LOCAL_EMBEDDING_MODEL_PATH'] = '$MODEL_LOCAL_PATH'
os.environ['HF_HUB_OFFLINE'] = '1'
from sentence_transformers import SentenceTransformer
m = SentenceTransformer('$MODEL_LOCAL_PATH', local_files_only=True)
print(f'OK:{m.get_sentence_embedding_dimension()}')
" 2>/dev/null || echo "ERR"
}

MODEL_OK=false
# BGE-M3 可能是 pytorch_model.bin 或 model.safetensors 格式
if [ -f "$MODEL_LOCAL_PATH/pytorch_model.bin" ] || [ -f "$MODEL_LOCAL_PATH/model.safetensors" ]; then
    RESULT=$(check_model_ok)
    if echo "$RESULT" | grep -q "^OK:"; then
        pass "BGE-M3 本地模型就绪: $MODEL_LOCAL_PATH"
        if ! grep -q "LOCAL_EMBEDDING_MODEL_PATH" "$BACKEND_DIR/.env" 2>/dev/null; then
            echo "LOCAL_EMBEDDING_MODEL_PATH=$MODEL_LOCAL_PATH" >> "$BACKEND_DIR/.env"
        fi
        export LOCAL_EMBEDDING_MODEL_PATH="$MODEL_LOCAL_PATH"
        MODEL_OK=true
    else
        info "本地模型损坏，重新下载..."
    fi
fi

if [ "$MODEL_OK" = false ]; then
    info "BGE-M3 模型未就绪，尝试从 ModelScope 下载..."
    if [ -f "$ROOT/scripts/download-bge-m3.sh" ]; then
        bash "$ROOT/scripts/download-bge-m3.sh" "$MODEL_CACHE_ROOT" 2>&1
        if [ $? -eq 0 ] && { [ -f "$MODEL_LOCAL_PATH/pytorch_model.bin" ] || [ -f "$MODEL_LOCAL_PATH/model.safetensors" ]; }; then
            echo "LOCAL_EMBEDDING_MODEL_PATH=$MODEL_LOCAL_PATH" >> "$BACKEND_DIR/.env"
            export LOCAL_EMBEDDING_MODEL_PATH="$MODEL_LOCAL_PATH"
            MODEL_OK=true
        fi
    fi
    if [ "$MODEL_OK" = false ]; then
        info "模型下载失败，POST/PATCH 将跳过向量化（数据仍会正常存储）"
        info "可手动运行: scripts/download-bge-m3.sh"
    fi
fi

# ──────────────────────────────────────────────
# 3. 启动后端
# ──────────────────────────────────────────────
info "启动后端 (FastAPI :$BACKEND_PORT)..."
cd "$BACKEND_DIR"
.venv/bin/python -m uvicorn app.main:app \
    --host 0.0.0.0 --port $BACKEND_PORT \
    > "$LOG_DIR/backend.log" 2>&1 &
BACKEND_PID=$!
echo "  后端 PID: $BACKEND_PID"

# 等待后端就绪
info "等待后端就绪..."
for i in $(seq 1 30); do
    if $CURL -f "$API_BASE/jds?status=open" > /dev/null 2>&1; then
        pass "后端就绪"
        break
    fi
    if ! kill -0 "$BACKEND_PID" 2>/dev/null; then
        fail "后端进程已退出，查看日志:"
        echo "---"
        cat "$LOG_DIR/backend.log"
        echo "---"
        exit 1
    fi
    if [ $i -eq 30 ]; then
        fail "后端启动超时，查看日志:"
        echo "---"
        cat "$LOG_DIR/backend.log"
        echo "---"
        exit 1
    fi
    sleep 1
done

# ──────────────────────────────────────────────
# 4. 启动前端
# ──────────────────────────────────────────────
info "启动前端 (Vite :$FRONTEND_PORT)..."
cd "$FRONTEND_DIR"
npm run dev > "$LOG_DIR/frontend.log" 2>&1 &
FRONTEND_PID=$!
echo "  前端 PID: $FRONTEND_PID"

info "等待前端就绪..."
for i in $(seq 1 30); do
    if $CURL -f "http://localhost:$FRONTEND_PORT" > /dev/null 2>&1; then
        pass "前端就绪"
        break
    fi
    if ! kill -0 "$FRONTEND_PID" 2>/dev/null; then
        fail "前端进程已退出，查看日志:"
        cat "$LOG_DIR/frontend.log"
        exit 1
    fi
    if [ $i -eq 30 ]; then
        fail "前端启动超时"
        cat "$LOG_DIR/frontend.log"
        exit 1
    fi
    sleep 1
done

# ──────────────────────────────────────────────
# 5. 冒烟测试
# ──────────────────────────────────────────────
echo ""
info "========== 冒烟测试 =========="
FAILURES=0

# --- JD APIs ---
echo ""
info "--- JD APIs ---"

info "GET /api/jds?status=open"
if JDS=$($CURL -f "$API_BASE/jds?status=open" 2>&1); then
    pass "列出 JD"
else
    fail "列出 JD 失败"
    FAILURES=$((FAILURES+1))
    JDS="[]"
fi
JD_COUNT=$(echo "$JDS" | python3 -c "import sys,json; print(len(json.load(sys.stdin)))" 2>/dev/null || echo "0")
echo "  返回 $JD_COUNT 条记录"

if [ "$JD_COUNT" -gt 0 ]; then
    JD_ID=$(echo "$JDS" | python3 -c "import sys,json; print(json.load(sys.stdin)[0]['id'])" 2>/dev/null || echo "")
    info "GET /api/jds/$JD_ID"
    if JD_DETAIL=$($CURL -f "$API_BASE/jds/$JD_ID" 2>&1); then
        RAW_LEN=$(echo "$JD_DETAIL" | python3 -c "import sys,json; print(len(json.load(sys.stdin).get('raw_text','')))" 2>/dev/null || echo "0")
        pass "获取 JD 详情 (raw_text: ${RAW_LEN} chars)"
    else
        fail "获取 JD 详情失败"
        FAILURES=$((FAILURES+1))
    fi
fi

info "POST /api/jds/create"
# 注：此操作会调用 AI，可能较慢；curl --max-time 15 超时后会记录失败
CREATE_RESULT=$(set +e; $CURL -w "\n%{http_code}" -X POST "$API_BASE/jds/create" \
    -H "Content-Type: application/json" \
    -d '{"title":"SmokeTest-JD","raw_text":"## Duties\nSoftware dev\n\n## Skills\nPython, FastAPI","department":"Engineering","location":"北京"}' 2>&1; true)
HTTP_CODE=$(echo "$CREATE_RESULT" | tail -1)
BODY=$(echo "$CREATE_RESULT" | sed '$d')
if [ "$HTTP_CODE" = "200" ]; then
    NEW_JD_ID=$(echo "$BODY" | python3 -c "import sys,json; print(json.load(sys.stdin).get('id',''))" 2>/dev/null || echo "")
    pass "创建 JD (ID: $NEW_JD_ID)"
else
    fail "创建 JD (HTTP $HTTP_CODE)"
    FAILURES=$((FAILURES+1))
    NEW_JD_ID=""
fi

if [ -n "$NEW_JD_ID" ]; then
    info "PATCH /api/jds/$NEW_JD_ID (编辑标题)"
    UPDATE_RESULT=$(set +e; $CURL -w "\n%{http_code}" -X PATCH "$API_BASE/jds/$NEW_JD_ID" \
        -H "Content-Type: application/json" \
        -d '{"title":"SmokeTest-JD-Updated"}' 2>&1; true)
    HTTP_CODE=$(echo "$UPDATE_RESULT" | tail -1)
    if [ "$HTTP_CODE" = "200" ]; then
        pass "编辑 JD 成功"
    else
        fail "编辑 JD (HTTP $HTTP_CODE)"
        FAILURES=$((FAILURES+1))
    fi

    info "PATCH /api/jds/$NEW_JD_ID (关闭)"
    $CURL -X PATCH "$API_BASE/jds/$NEW_JD_ID" \
        -H "Content-Type: application/json" \
        -d '{"status":"closed"}' > /dev/null 2>&1 || true
    pass "关闭测试 JD"
fi

# --- Resume APIs ---
echo ""
info "--- Resume APIs ---"

info "GET /api/resumes?status=candidate"
if RESUMES=$($CURL -f "$API_BASE/resumes?status=candidate" 2>&1); then
    pass "列出简历"
else
    fail "列出简历失败"
    FAILURES=$((FAILURES+1))
    RESUMES="[]"
fi
RESUME_COUNT=$(echo "$RESUMES" | python3 -c "import sys,json; print(len(json.load(sys.stdin)))" 2>/dev/null || echo "0")
echo "  返回 $RESUME_COUNT 条记录"

if [ "$RESUME_COUNT" -gt 0 ]; then
    RESUME_ID=$(echo "$RESUMES" | python3 -c "import sys,json; print(json.load(sys.stdin)[0]['id'])" 2>/dev/null || echo "")
    info "GET /api/resumes/$RESUME_ID"
    if RESUME_DETAIL=$($CURL -f "$API_BASE/resumes/$RESUME_ID" 2>&1); then
        FNAME=$(echo "$RESUME_DETAIL" | python3 -c "import sys,json; print(json.load(sys.stdin).get('original_filename',''))" 2>/dev/null || echo "")
        pass "获取简历详情 (file: $FNAME)"
    else
        fail "获取简历详情失败"
        FAILURES=$((FAILURES+1))
    fi
fi

echo ""
info "--- DELETE Resume 测试 ---"
if [ "$RESUME_COUNT" -gt 0 ]; then
    LAST_ID=$(echo "$RESUMES" | python3 -c "import sys,json; print(json.load(sys.stdin)[-1]['id'])" 2>/dev/null || echo "")
    if [ -n "$LAST_ID" ]; then
        info "DELETE /api/resumes/$LAST_ID"
        DELETE_CODE=$(set +e; $CURL -o /dev/null -w "%{http_code}" -X DELETE "$API_BASE/resumes/$LAST_ID" 2>&1; true)
        if [ "$DELETE_CODE" = "200" ]; then
            pass "删除简历成功"
        else
            fail "删除简历 (HTTP $DELETE_CODE)"
            FAILURES=$((FAILURES+1))
        fi
    fi
fi

# --- Match API ---
echo ""
info "--- Match API (POST /api/match, 全流程: Embedding + 向量检索 + LLM 排序) ---"

# 尝试已有的 JD（优先用新创建的，因为肯定有关联数据）
MATCH_JD_ID="${NEW_JD_ID:-${JD_ID:-}}"
if [ -n "$MATCH_JD_ID" ]; then
    info "POST /api/match (jd_id=$MATCH_JD_ID, timeout=180s)"
    MATCH_RESULT=$(set +e; curl -s --max-time 180 -w "\n%{http_code}" -X POST "$API_BASE/match" \
        -H "Content-Type: application/json" \
        -d "{\"jd_id\":\"$MATCH_JD_ID\"}" 2>&1; true)
    MATCH_HTTP_CODE=$(echo "$MATCH_RESULT" | tail -1)
    MATCH_BODY=$(echo "$MATCH_RESULT" | sed '$d')
    if [ "$MATCH_HTTP_CODE" = "200" ]; then
        MATCH_ID=$(echo "$MATCH_BODY" | python3 -c "import sys,json; print(json.load(sys.stdin).get('match_id',''))" 2>/dev/null || echo "")
        RANKED_COUNT=$(echo "$MATCH_BODY" | python3 -c "import sys,json; print(len(json.load(sys.stdin).get('ranked_candidates',[])))" 2>/dev/null || echo "0")
        JD_TITLE=$(echo "$MATCH_BODY" | python3 -c "import sys,json; print(json.load(sys.stdin).get('jd_title',''))" 2>/dev/null || echo "")
        BM_COUNT=$(echo "$MATCH_BODY" | python3 -c "import sys,json; print(json.load(sys.stdin).get('benchmark_count',0))" 2>/dev/null || echo "0")
        pass "匹配分析完成 (match_id=$MATCH_ID, jd='$JD_TITLE', candidates=$RANKED_COUNT, benchmarks=$BM_COUNT)"
    else
        fail "匹配分析失败 (HTTP $MATCH_HTTP_CODE)"
        # 打印响应体前 300 字符帮助调试
        echo "  响应: $(echo "$MATCH_BODY" | head -c 300)"
        echo "  提示: 需要 embedding 模型和 DeepSeek API Key 均已配置"
        FAILURES=$((FAILURES+1))
    fi
else
    info "跳过 Match API 测试（无可用 JD ID）"
fi

# --- Stats API ---
echo ""
info "--- Stats API ---"
info "GET /api/stats"
if STATS=$($CURL -f "$API_BASE/stats" 2>&1); then
    pass "获取统计数据"
    echo "$STATS" | python3 -c "import sys,json; d=json.load(sys.stdin); print(f'  jds={d.get(\"total_jds\",\"?\")}, resumes={d.get(\"total_resumes\",\"?\")}')" 2>/dev/null || true
else
    fail "获取统计数据失败"
    FAILURES=$((FAILURES+1))
fi

# ──────────────────────────────────────────────
# 6. 结果汇总
# ──────────────────────────────────────────────
echo ""
if [ $FAILURES -eq 0 ]; then
    echo -e "${GREEN}========================================${NC}"
    echo -e "${GREEN}  所有测试通过${NC}"
    echo -e "${GREEN}========================================${NC}"
else
    echo -e "${RED}========================================${NC}"
    echo -e "${RED}  $FAILURES 个测试失败${NC}"
    echo -e "${RED}========================================${NC}"
fi

echo ""
info "日志目录: $LOG_DIR"
info "服务会自动清理，也可手动停止: kill $BACKEND_PID $FRONTEND_PID"

exit $FAILURES
