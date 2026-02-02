# Visual Ingestion Service Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    libpq-dev \
    && rm -rf /var/lib/apt/lists/*

# Install uv
RUN curl -LsSf https://astral.sh/uv/install.sh | sh

# Copy package metadata (needed for hatchling build)
COPY apps/visual-ingestion/pyproject.toml apps/visual-ingestion/README.md ./
COPY libs/storage /libs/storage
COPY libs/vlm-embeddings /libs/vlm-embeddings
COPY libs/scene-graph /libs/scene-graph

# Install dependencies (libs first, then service)
RUN /root/.local/bin/uv pip install --system /libs/vlm-embeddings \
    && /root/.local/bin/uv pip install --system /libs/scene-graph \
    && /root/.local/bin/uv pip install --system /libs/storage \
    && /root/.local/bin/uv pip install --system .

# Copy application code
COPY apps/visual-ingestion/*.py ./

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8003/health || exit 1

EXPOSE 8003

CMD ["python", "main.py"]
