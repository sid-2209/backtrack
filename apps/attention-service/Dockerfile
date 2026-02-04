FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH="/root/.local/bin:$PATH"

# Copy dependency files (paths relative to build context which is project root)
COPY apps/attention-service/pyproject.toml apps/attention-service/README.md ./
COPY libs/storage ./libs/storage

# Install dependencies
RUN uv pip install --system -e libs/storage
RUN uv pip install --system -e .

# Copy application
COPY apps/attention-service/backtrack_attention ./backtrack_attention
COPY apps/attention-service/main.py ./

# Run
EXPOSE 8005
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8005"]
