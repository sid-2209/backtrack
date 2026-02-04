# Embedding Service Dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies (including OpenCV/YOLO requirements)
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    libgl1 \
    libglib2.0-0 \
    libxcb1 \
    libxcb-shm0 \
    libxcb-render0 \
    libsm6 \
    libxext6 \
    libxrender1 \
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
