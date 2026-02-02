# Scene Graph Service Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    libgl1-mesa-glx \
    libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

# Install uv
RUN curl -LsSf https://astral.sh/uv/install.sh | sh

# Copy dependencies
COPY apps/scene-graph-service/pyproject.toml ./
COPY libs/scene-graph /libs/scene-graph
COPY libs/vlm-embeddings /libs/vlm-embeddings

# Install dependencies
RUN /root/.local/bin/uv pip install --system . \
    && /root/.local/bin/uv pip install --system /libs/scene-graph \
    && /root/.local/bin/uv pip install --system /libs/vlm-embeddings

# Copy application code
COPY apps/scene-graph-service/*.py ./

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8002/health || exit 1

EXPOSE 8002

CMD ["python", "main.py"]
