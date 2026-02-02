.PHONY: setup dev build test lint format clean docker-up docker-down

# Colors
GREEN := \033[0;32m
YELLOW := \033[0;33m
NC := \033[0m

# ============================================================================
# Development Setup
# ============================================================================

setup: ## Install all dependencies
	@echo "$(GREEN)Setting up Backtrack development environment...$(NC)"
	@echo "$(YELLOW)Installing Python dependencies with UV...$(NC)"
	curl -LsSf https://astral.sh/uv/install.sh | sh
	uv sync
	@echo "$(YELLOW)Installing Rust toolchain...$(NC)"
	rustup update stable
	@echo "$(YELLOW)Installing Node.js dependencies...$(NC)"
	npm install
	@echo "$(YELLOW)Installing pre-commit hooks...$(NC)"
	uv run pre-commit install
	@echo "$(GREEN)Setup complete!$(NC)"

dev: docker-up ## Start development environment
	@echo "$(GREEN)Development environment started$(NC)"
	@echo "Services available:"
	@echo "  PostgreSQL: localhost:5432"
	@echo "  Redis:      localhost:6379"
	@echo "  Neo4j:      localhost:7474 (browser), localhost:7687 (bolt)"
	@echo "  MinIO:      localhost:9000 (API), localhost:9001 (console)"

# ============================================================================
# Docker
# ============================================================================

docker-up: ## Start Docker services
	docker-compose -f infra/docker/docker-compose.yml up -d

docker-down: ## Stop Docker services
	docker-compose -f infra/docker/docker-compose.yml down

docker-dev: ## Start GPU development container
	docker-compose -f infra/docker/docker-compose.yml run --rm dev bash

docker-build: ## Build Docker images
	docker-compose -f infra/docker/docker-compose.yml build

# ============================================================================
# Build
# ============================================================================

build: build-rust build-python build-ts ## Build all components

build-rust: ## Build Rust components
	@echo "$(YELLOW)Building Rust components...$(NC)"
	cargo build --release

build-python: ## Build Python components
	@echo "$(YELLOW)Building Python components...$(NC)"
	uv build

build-ts: ## Build TypeScript components
	@echo "$(YELLOW)Building TypeScript components...$(NC)"
	npm run build

# ============================================================================
# Testing
# ============================================================================

test: test-rust test-python test-ts ## Run all tests

test-rust: ## Run Rust tests
	cargo test --all

test-python: ## Run Python tests
	uv run pytest tests/ -v --cov

test-ts: ## Run TypeScript tests
	npm run test

test-unit: ## Run unit tests only
	cargo test --lib
	uv run pytest tests/unit/ -v

test-integration: ## Run integration tests
	uv run pytest tests/integration/ -v

test-e2e: ## Run end-to-end tests
	uv run pytest tests/e2e/ -v

# ============================================================================
# Code Quality
# ============================================================================

lint: ## Lint all code
	@echo "$(YELLOW)Linting Rust...$(NC)"
	cargo clippy --all -- -D warnings
	@echo "$(YELLOW)Linting Python...$(NC)"
	uv run ruff check .
	uv run mypy .
	@echo "$(YELLOW)Linting TypeScript...$(NC)"
	npm run lint

format: ## Format all code
	@echo "$(YELLOW)Formatting Rust...$(NC)"
	cargo fmt
	@echo "$(YELLOW)Formatting Python...$(NC)"
	uv run ruff format .
	uv run isort .
	@echo "$(YELLOW)Formatting TypeScript...$(NC)"
	npm run format

check: lint test ## Run all checks (lint + test)

# ============================================================================
# Services
# ============================================================================

run-embedding: ## Run embedding service
	cd apps/embedding-service && cargo run

run-visual-ingestion: ## Run visual ingestion service
	cd apps/visual-ingestion && uv run python -m main

run-scene-graph: ## Run scene graph service
	cd apps/scene-graph-service && uv run python -m main

run-query: ## Run query service
	cd apps/query-service && cargo run

# ============================================================================
# SDK
# ============================================================================

sdk-python-build: ## Build Python SDK
	cd sdks/python && uv build

sdk-ts-build: ## Build TypeScript SDK
	cd sdks/typescript && npm run build

sdk-python-publish: ## Publish Python SDK to PyPI
	cd sdks/python && uv publish

sdk-ts-publish: ## Publish TypeScript SDK to npm
	cd sdks/typescript && npm publish

# ============================================================================
# Database
# ============================================================================

db-migrate: ## Run database migrations
	uv run alembic upgrade head

db-rollback: ## Rollback last migration
	uv run alembic downgrade -1

db-reset: ## Reset database
	docker-compose -f infra/docker/docker-compose.yml down -v
	docker-compose -f infra/docker/docker-compose.yml up -d postgres
	sleep 5
	make db-migrate

# ============================================================================
# Benchmarks
# ============================================================================

benchmark: ## Run VLM memory benchmarks
	uv run python benchmarks/run_benchmarks.py

benchmark-embedding: ## Benchmark embedding pipeline
	uv run python benchmarks/embedding_benchmark.py

benchmark-scene-graph: ## Benchmark scene graph generation
	uv run python benchmarks/scene_graph_benchmark.py

benchmark-retrieval: ## Benchmark cross-modal retrieval
	uv run python benchmarks/retrieval_benchmark.py

# ============================================================================
# Cleanup
# ============================================================================

clean: ## Clean build artifacts
	rm -rf target/
	rm -rf .pytest_cache/
	rm -rf .mypy_cache/
	rm -rf .ruff_cache/
	rm -rf dist/
	rm -rf node_modules/
	find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null || true
	find . -type f -name "*.pyc" -delete

clean-all: clean docker-down ## Clean everything including Docker volumes
	docker-compose -f infra/docker/docker-compose.yml down -v

# ============================================================================
# Help
# ============================================================================

help: ## Show this help
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "$(GREEN)%-20s$(NC) %s\n", $$1, $$2}'

.DEFAULT_GOAL := help
