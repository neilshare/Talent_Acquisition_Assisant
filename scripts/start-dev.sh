#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND_PORT="${BACKEND_PORT:-8000}"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"
LOG_DIR="${LOG_DIR:-$ROOT/.dev-logs}"

info() { printf '[dev] %s\n' "$*"; }
fail() { printf '[dev] ERROR: %s\n' "$*" >&2; exit 1; }

check_port_free() {
    local port="$1"
    if lsof -ti :"$port" >/dev/null 2>&1; then
        fail "Port $port is already in use. Stop that process or set a different port."
    fi
}

cleanup() {
    info "Stopping dev servers"
    if [ -n "${BACKEND_PID:-}" ]; then kill "$BACKEND_PID" 2>/dev/null || true; fi
    if [ -n "${FRONTEND_PID:-}" ]; then kill "$FRONTEND_PID" 2>/dev/null || true; fi
}

wait_for_url() {
    local name="$1"
    local url="$2"
    local pid="$3"

    for _ in $(seq 1 60); do
        if curl -fsS --max-time 2 "$url" >/dev/null 2>&1; then
            info "$name ready: $url"
            return 0
        fi
        if ! kill -0 "$pid" 2>/dev/null; then
            fail "$name exited early. Check logs in $LOG_DIR."
        fi
        sleep 1
    done

    fail "$name did not become ready in time. Check logs in $LOG_DIR."
}

trap cleanup INT TERM EXIT

mkdir -p "$LOG_DIR"
check_port_free "$BACKEND_PORT"
check_port_free "$FRONTEND_PORT"

info "Logs: $LOG_DIR"

BACKEND_PORT="$BACKEND_PORT" "$ROOT/scripts/start-backend.sh" > "$LOG_DIR/backend.log" 2>&1 &
BACKEND_PID=$!
info "Backend PID: $BACKEND_PID"

wait_for_url "Backend" "http://localhost:${BACKEND_PORT}/api/health" "$BACKEND_PID"

FRONTEND_PORT="$FRONTEND_PORT" "$ROOT/scripts/start-frontend.sh" > "$LOG_DIR/frontend.log" 2>&1 &
FRONTEND_PID=$!
info "Frontend PID: $FRONTEND_PID"

wait_for_url "Frontend" "http://localhost:${FRONTEND_PORT}" "$FRONTEND_PID"

cat <<EOF

Agent_TA is running.

Frontend: http://localhost:${FRONTEND_PORT}
Backend:  http://localhost:${BACKEND_PORT}
Health:   http://localhost:${BACKEND_PORT}/api/health

Logs:
  Backend:  $LOG_DIR/backend.log
  Frontend: $LOG_DIR/frontend.log

Press Ctrl+C to stop both servers.

EOF

wait
