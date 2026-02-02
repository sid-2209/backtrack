#!/bin/bash
# Backtrack Run Script
# Usage: ./run.sh [dev|prod|test|services]

set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(dirname "$SCRIPT_DIR")"
DOCKER_DIR="$PROJECT_ROOT/infra/docker"

# Colors
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
RED='\033[0;31m'
NC='\033[0m'

log() {
    echo -e "${GREEN}[Backtrack]${NC} $1"
}

warn() {
    echo -e "${YELLOW}[Warning]${NC} $1"
}

error() {
    echo -e "${RED}[Error]${NC} $1"
    exit 1
}

start_infrastructure() {
    log "Starting infrastructure services..."
    cd "$DOCKER_DIR"
    docker compose -f docker-compose.dev.yml up -d
    log "Waiting for services to be healthy..."
    sleep 5
    
    # Check health
    docker compose -f docker-compose.dev.yml ps
    log "Infrastructure ready!"
    log "  PostgreSQL: localhost:5433"
    log "  Redis:      localhost:6380"
    log "  Neo4j:      localhost:7474"
    log "  MinIO:      localhost:9001"
}

start_services() {
    log "Starting application services..."
    
    # Check if infrastructure is running
    if ! docker ps | grep -q backtrack-postgres; then
        warn "Infrastructure not running. Starting..."
        start_infrastructure
    fi
    
    # Install dependencies
    log "Installing dependencies..."
    pip install -e "$PROJECT_ROOT/libs/vlm-embeddings" -q
    pip install -e "$PROJECT_ROOT/libs/scene-graph" -q
    pip install -e "$PROJECT_ROOT/libs/storage" -q
    
    # Start services in background
    log "Starting embedding-service on :8001..."
    cd "$PROJECT_ROOT/apps/embedding-service"
    pip install -e . -q
    python main.py &
    EMBED_PID=$!
    
    log "Starting scene-graph-service on :8002..."
    cd "$PROJECT_ROOT/apps/scene-graph-service"
    pip install -e . -q
    python main.py &
    SG_PID=$!
    
    log "Starting visual-ingestion on :8003..."
    cd "$PROJECT_ROOT/apps/visual-ingestion"
    pip install -e . -q
    python main.py &
    INGEST_PID=$!
    
    log "Starting query-service on :8004..."
    cd "$PROJECT_ROOT/apps/query-service"
    pip install -e . -q
    python main.py &
    QUERY_PID=$!
    
    # Wait for services
    sleep 3
    
    log "Starting api-gateway on :8000..."
    cd "$PROJECT_ROOT/apps/api-gateway"
    pip install -e . -q
    python main.py &
    GW_PID=$!
    
    log ""
    log "All services started!"
    log "  API Gateway:     http://localhost:8000"
    log "  Embedding:       http://localhost:8001"
    log "  Scene Graph:     http://localhost:8002"
    log "  Ingestion:       http://localhost:8003"
    log "  Query:           http://localhost:8004"
    log ""
    log "Press Ctrl+C to stop all services"
    
    # Wait for interrupt
    trap "kill $EMBED_PID $SG_PID $INGEST_PID $QUERY_PID $GW_PID 2>/dev/null; exit" SIGINT SIGTERM
    wait
}

start_production() {
    log "Starting production stack..."
    cd "$DOCKER_DIR"
    docker compose up --build -d
    log "Stack starting. Check status with: docker compose ps"
}

run_tests() {
    log "Running integration tests..."
    cd "$PROJECT_ROOT/tests"
    pip install -e . -q
    pytest integration/ -v "$@"
}

stop_all() {
    log "Stopping all services..."
    pkill -f "python main.py" 2>/dev/null || true
    cd "$DOCKER_DIR"
    docker compose down 2>/dev/null || true
    docker compose -f docker-compose.dev.yml down 2>/dev/null || true
    log "All services stopped"
}

case "${1:-help}" in
    dev)
        start_infrastructure
        ;;
    services)
        start_services
        ;;
    prod)
        start_production
        ;;
    test)
        shift
        run_tests "$@"
        ;;
    stop)
        stop_all
        ;;
    *)
        echo "Usage: $0 {dev|services|prod|test|stop}"
        echo ""
        echo "Commands:"
        echo "  dev       Start infrastructure only (PostgreSQL, Redis, Neo4j, MinIO)"
        echo "  services  Start all application services (requires infrastructure)"
        echo "  prod      Start full production stack with Docker Compose"
        echo "  test      Run integration tests"
        echo "  stop      Stop all services"
        exit 1
        ;;
esac
