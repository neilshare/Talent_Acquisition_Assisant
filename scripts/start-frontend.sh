#!/usr/bin/env bash
set -euo pipefail

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
FRONTEND_DIR="$ROOT/frontend"
FRONTEND_PORT="${FRONTEND_PORT:-3000}"

info() { printf '[frontend] %s\n' "$*"; }
fail() { printf '[frontend] ERROR: %s\n' "$*" >&2; exit 1; }

[ -f "$FRONTEND_DIR/package.json" ] || fail "frontend/package.json not found"

cd "$FRONTEND_DIR"

if [ ! -d node_modules ]; then
    info "node_modules not found; running npm install"
    npm install
fi

info "Starting Vite on http://localhost:${FRONTEND_PORT}"
exec npm run dev -- --host 0.0.0.0 --port "$FRONTEND_PORT"
