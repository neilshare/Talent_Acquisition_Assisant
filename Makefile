.PHONY: help install install-backend install-frontend dev dev-backend dev-frontend
.PHONY: docker-up docker-down docker-logs docker-build docker-migrate
.PHONY: typecheck lint test test-backend test-frontend migrate migrate-new clean

help:  ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | \
		awk 'BEGIN {FS = ":.*?## "}; {printf "\033[36m%-20s\033[0m %s\n", $$1, $$2}'

# ── Install ──────────────────────────────────────────────

install: install-backend install-frontend  ## Install all dependencies

install-backend:  ## Install backend Python dependencies
	cd backend && pip install -r requirements.txt

install-frontend:  ## Install frontend Node.js dependencies
	cd frontend && npm install

# ── Dev servers ──────────────────────────────────────────

dev:  ## Start both frontend and backend dev servers (requires two terminals)
	./scripts/start-dev.sh

dev-backend:  ## Start backend dev server (uvicorn hot-reload)
	./scripts/start-backend.sh

dev-frontend:  ## Start frontend dev server (Vite, port 3000)
	./scripts/start-frontend.sh

# ── Docker ────────────────────────────────────────────────

docker-up:  ## Start all services with Docker Compose
	docker compose up -d

docker-down:  ## Stop all services
	docker compose down

docker-logs:  ## Tail logs from all services
	docker compose logs -f

docker-build:  ## Rebuild and start all services
	docker compose up -d --build

docker-migrate:  ## Run database migrations in Docker
	docker compose exec api alembic upgrade head

# ── Quality ──────────────────────────────────────────────

typecheck:  ## Run TypeScript type checking
	cd frontend && npx tsc --noEmit

test: test-backend typecheck  ## Run backend tests and frontend typecheck

test-backend:  ## Run backend unit tests
	cd backend && venv/bin/python -m unittest discover -s tests

test-frontend: typecheck  ## Run frontend checks

lint:  ## Run all linters (ruff + tsc)
	cd backend && pip install ruff -q && ruff check app/ --fix 2>/dev/null; \
		echo "--- Ruff done ---"; \
		cd ../frontend && npx tsc --noEmit

# ── Database ──────────────────────────────────────────────

migrate:  ## Apply database migrations (standalone backend)
	cd backend && alembic upgrade head

migrate-new:  ## Create a new migration (usage: make migrate-new msg="description")
	cd backend && alembic revision --autogenerate -m "$(msg)"

# ── Clean ─────────────────────────────────────────────────

clean:  ## Clean all cache and build artifacts
	find . -type d -name __pycache__ -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .vite -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name dist -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .ruff_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .mypy_cache -exec rm -rf {} + 2>/dev/null || true
	find . -type d -name .pytest_cache -exec rm -rf {} + 2>/dev/null || true
	rm -rf frontend/node_modules 2>/dev/null || true
	@echo "Cleaned."
