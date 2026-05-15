#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
BACKEND_DIR="$ROOT/backend"
BACKEND_PORT="${BACKEND_PORT:-8000}"
HOST="${HOST:-0.0.0.0}"
VENV_DIR="${VENV_DIR:-}"

info() { printf '[backend] %s\n' "$*"; }
fail() { printf '[backend] ERROR: %s\n' "$*" >&2; exit 1; }

if [ -z "$VENV_DIR" ]; then
    if [ -x "$BACKEND_DIR/venv/bin/python" ]; then
        VENV_DIR="$BACKEND_DIR/venv"
    elif [ -x "$BACKEND_DIR/.venv/bin/python" ]; then
        VENV_DIR="$BACKEND_DIR/.venv"
    else
        fail "No backend virtualenv found. Expected backend/venv or backend/.venv."
    fi
fi

PYTHON="$VENV_DIR/bin/python"
ALEMBIC="$VENV_DIR/bin/alembic"

[ -x "$PYTHON" ] || fail "Python not executable: $PYTHON"
[ -x "$ALEMBIC" ] || fail "Alembic not executable: $ALEMBIC"

mkdir -p "$BACKEND_DIR/data"

if [ ! -f "$BACKEND_DIR/.env" ] && [ -f "$BACKEND_DIR/.env.example" ]; then
    info "backend/.env not found; copying backend/.env.example"
    cp "$BACKEND_DIR/.env.example" "$BACKEND_DIR/.env"
fi

cd "$BACKEND_DIR"

info "Applying SQLite migrations"
"$ALEMBIC" upgrade head

info "Starting FastAPI on http://localhost:${BACKEND_PORT}"
exec "$PYTHON" -m uvicorn app.main:app \
    --host "$HOST" \
    --port "$BACKEND_PORT" \
    --reload
