# Backtrack OCR Service

High-accuracy OCR with precise bounding box extraction using EasyOCR or PaddleOCR.

## Why This Service?

VLMs (Vision Language Models) are excellent at understanding image content but poor at providing **precise pixel coordinates**. This service complements VLMs by providing:

- ✅ **Pixel-accurate bounding boxes** for text localization
- ✅ **High confidence scores** for detection quality
- ✅ **Multi-language support** (80+ languages)
- ✅ **Keyword filtering** for targeted annotations
- ✅ **Self-hosted** (no API costs)
- ✅ **Docker-ready** for enterprise deployment

## Quick Start (Docker - Recommended)

```bash
# From repository root
docker build -t backtrack-ocr-service:latest -f apps/ocr-service/Dockerfile .

# Run the container
docker run -d --name backtrack-ocr -p 8010:8010 backtrack-ocr-service:latest

# Check health
curl http://localhost:8010/health
```

### With Docker Compose (Full Stack)

```bash
cd infra/docker
docker-compose up ocr-service
```

### With GPU Support

```bash
# Build GPU image
docker build -t backtrack-ocr-service:gpu -f apps/ocr-service/Dockerfile.gpu .

# Run with GPU
docker run -d --gpus all --name backtrack-ocr-gpu -p 8010:8010 backtrack-ocr-service:gpu
```

## Architecture

```
User: "/annotate @image --find 'diabetes,health'"
                    │
                    ▼
┌─────────────────────────────────────────────────────────┐
│  OCR Service (EasyOCR)                                  │
│  - Extracts ALL text with precise bounding boxes        │
│  - Returns: [{text: "diabetes", bbox: {x1,y1,x2,y2}}]   │
└─────────────────────────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────────────────────────┐
│  Keyword Filtering                                       │
│  - Filters to only "diabetes" and "health"              │
│  - Fuzzy matching for partial matches                   │
└─────────────────────────────────────────────────────────┘
                    │
                    ▼
┌─────────────────────────────────────────────────────────┐
│  Canvas Annotation                                       │
│  - Draws accurate bounding boxes on image               │
└─────────────────────────────────────────────────────────┘
```

## Running the Service

### Local Development

```bash
# Install dependencies
cd apps/ocr-service
pip install -e .

# Run service (CPU mode)
python main.py

# Run service (GPU mode)
OCR_GPU=true python main.py
```

### Docker

```bash
docker build -t backtrack-ocr-service .
docker run -p 8010:8010 backtrack-ocr-service
```

### With GPU

```bash
docker run --gpus all -p 8010:8010 backtrack-ocr-service
```

## API Endpoints

### POST /extract

Extract text with bounding boxes from base64-encoded image.

**Request:**
```json
{
  "image_base64": "data:image/jpeg;base64,...",
  "languages": ["en"],
  "filter_keywords": ["diabetes", "health"],
  "min_confidence": 0.3,
  "paragraph_mode": false
}
```

**Response:**
```json
{
  "success": true,
  "detections": [
    {
      "text": "Break Free from Diabetes",
      "confidence": 0.9823,
      "bbox": {
        "x1": 152,
        "y1": 268,
        "x2": 748,
        "y2": 295,
        "points": [[152, 268], [748, 268], [748, 295], [152, 295]]
      },
      "word_count": 4,
      "is_multiline": false
    }
  ],
  "filtered_detections": [
    {
      "text": "Break Free from Diabetes",
      "confidence": 0.9823,
      "bbox": { "x1": 152, "y1": 268, "x2": 748, "y2": 295 }
    }
  ],
  "image_width": 1080,
  "image_height": 1920,
  "processing_time_ms": 245,
  "total_detections": 15,
  "language": "en"
}
```

### POST /extract/upload

Upload an image file directly.

```bash
curl -X POST "http://localhost:8010/extract/upload" \
  -F "file=@image.jpg" \
  -F "filter_keywords=diabetes,health"
```

### GET /health

Health check with OCR readiness status.

```json
{
  "status": "healthy",
  "ocr_ready": true,
  "gpu_available": false,
  "languages_loaded": ["en"]
}
```

## Configuration

| Environment Variable | Default | Description |
|---------------------|---------|-------------|
| `OCR_HOST` | `0.0.0.0` | Server host |
| `OCR_PORT` | `8010` | Server port |
| `OCR_LANGUAGES` | `["en"]` | Languages to support |
| `OCR_GPU` | `false` | Enable GPU acceleration |
| `OCR_MIN_CONFIDENCE` | `0.3` | Minimum detection confidence |
| `OCR_TEXT_THRESHOLD` | `0.7` | Text confidence threshold |
| `OCR_MODEL_STORAGE_DIRECTORY` | `./ocr_models` | Model cache directory |

## Comparison with VLM

| Feature | OCR Service | VLM |
|---------|------------|-----|
| Bounding box accuracy | ⭐⭐⭐⭐⭐ | ⭐ |
| Text recognition | ⭐⭐⭐⭐ | ⭐⭐⭐⭐ |
| Context understanding | ⭐⭐ | ⭐⭐⭐⭐⭐ |
| Latency | ~200ms | ~2-4s |
| Cost | Free (self-hosted) | API cost |
| Use case | Precise annotation | Semantic analysis |

## Best Practice: Hybrid Approach

Use both services together:

1. **OCR Service** → Precise text localization
2. **VLM Service** → Semantic understanding, context, Q&A

For annotation specifically, always use the OCR service for accurate bounding boxes.
