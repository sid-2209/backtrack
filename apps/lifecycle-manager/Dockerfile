FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast package management
RUN pip install uv

# Copy project files (paths relative to build context which is project root)
COPY apps/lifecycle-manager/pyproject.toml apps/lifecycle-manager/README.md ./
COPY apps/lifecycle-manager/main.py ./
COPY apps/lifecycle-manager/backtrack_lifecycle ./backtrack_lifecycle

# Install dependencies
RUN uv pip install --system -e .

# Create non-root user
RUN useradd -m -u 1000 appuser && chown -R appuser:appuser /app
USER appuser

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=5s --retries=3 \
    CMD curl -f http://localhost:8006/health || exit 1

# Expose port
EXPOSE 8006

# Run the service
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8006"]
