FROM python:3.11-slim

WORKDIR /app

# Install system dependencies for EasyOCR/OpenCV
RUN apt-get update && apt-get install -y --no-install-recommends \
    libgl1 \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender1 \
    libgomp1 \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY apps/ocr-service/pyproject.toml .
RUN pip install --no-cache-dir \
    fastapi>=0.109.0 \
    "uvicorn[standard]>=0.27.0" \
    pydantic>=2.5.0 \
    pydantic-settings>=2.1.0 \
    python-multipart>=0.0.7 \
    pillow>=10.2.0 \
    numpy>=1.26.0 \
    prometheus-client>=0.19.0 \
    structlog>=24.1.0 \
    easyocr>=1.7.0

# Pre-download EasyOCR models for English (cached in image)
RUN python -c "import easyocr; easyocr.Reader(['en'], gpu=False, model_storage_directory='/app/ocr_models', verbose=True)"

# Copy application
COPY apps/ocr-service/main.py .

# Environment
ENV OCR_HOST=0.0.0.0
ENV OCR_PORT=8010
ENV OCR_BACKEND=easyocr
ENV OCR_LANGUAGES=en
ENV OCR_USE_GPU=false
ENV OCR_MODEL_DIR=/app/ocr_models

EXPOSE 8010

# Health check
HEALTHCHECK --interval=30s --timeout=10s --start-period=60s --retries=3 \
    CMD curl -f http://localhost:8010/health || exit 1

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8010"]
