FROM python:3.11-slim

WORKDIR /app

# Install system dependencies including FFmpeg
RUN apt-get update && apt-get install -y \
    build-essential \
    curl \
    ffmpeg \
    libsm6 \
    libxext6 \
    && rm -rf /var/lib/apt/lists/*

# Install uv
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
ENV PATH="/root/.local/bin:$PATH"

# Copy dependency files (paths relative to build context which is project root)
COPY apps/video-service/pyproject.toml apps/video-service/README.md ./
COPY libs/storage ./libs/storage

# Install dependencies
RUN uv pip install --system -e libs/storage
RUN uv pip install --system -e .

# Copy application
COPY apps/video-service/backtrack_video ./backtrack_video
COPY apps/video-service/main.py ./

# Create temp directory
RUN mkdir -p /tmp/backtrack-video

# Run
EXPOSE 8006
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8006"]
