# API Gateway Dockerfile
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
COPY apps/api-gateway/pyproject.toml apps/api-gateway/README.md ./

# Install dependencies
RUN /root/.local/bin/uv pip install --system .

# Copy application code
COPY apps/api-gateway/*.py ./

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=10s --retries=3 \
    CMD curl -f http://localhost:8000/health || exit 1

EXPOSE 8000

CMD ["python", "main.py"]
