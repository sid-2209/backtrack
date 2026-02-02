# Embedding Service Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv
RUN curl -LsSf https://astral.sh/uv/install.sh | sh

# Copy package metadata (needed for hatchling build)
COPY apps/embedding-service/pyproject.toml apps/embedding-service/README.md ./
COPY libs/vlm-embeddings /libs/vlm-embeddings

# Install dependencies (libs first, then service)
RUN /root/.local/bin/uv pip install --system /libs/vlm-embeddings \
    && /root/.local/bin/uv pip install --system .

# Copy application code
COPY apps/embedding-service/*.py ./

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=30s --retries=3 \
    CMD curl -f http://localhost:8001/health || exit 1

EXPOSE 8001

CMD ["python", "main.py"]
