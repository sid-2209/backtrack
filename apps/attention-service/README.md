# Backtrack Attention Service

VLM Attention Heatmap Processing Service for capturing, storing, and querying attention patterns from Vision Language Models.

## Features

- **Multi-VLM Support**: Capture attention from GPT-4V, Claude 3, Gemini Pro Vision
- **Heatmap Generation**: Convert raw attention weights to visual heatmaps
- **Attention Embeddings**: Compact 256-dim embeddings for similarity search
- **Saliency Extraction**: Automatic detection of high-attention regions
- **Pattern Matching**: Find memories with similar attention patterns

## API Endpoints

### Capture Attention
```bash
POST /v1/attention/capture
{
  "memory_id": "uuid",
  "model": "gpt-4o",
  "attention_data": "base64...",
  "image_base64": "base64...",
  "task_context": "Analyzing chart trends"
}
```

### Query Similar Patterns
```bash
POST /v1/attention/query
{
  "attention_embedding": [0.1, 0.2, ...],
  "top_k": 10,
  "model_filter": "gpt-4o"
}
```

### Get Attention by ID
```bash
GET /v1/attention/{attention_id}
```

### Get Attention by Memory
```bash
GET /v1/attention/memory/{memory_id}
```

## Usage with Python SDK

```python
from backtrack import BacktrackClient
from backtrack.attention import AttentionCapture

client = BacktrackClient(api_key="bt_...")

# Capture attention during VLM call
with AttentionCapture(client, model="gpt-4o") as capture:
    response = openai.chat.completions.create(...)
    
    memory = capture.store_with_attention(
        user_id="user_123",
        visual_content=image,
        content=response.choices[0].message.content
    )
```

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `ATTENTION_MINIO_ENDPOINT` | `localhost:9000` | MinIO endpoint |
| `ATTENTION_DATABASE_URL` | `postgresql+asyncpg://...` | Database URL |
| `ATTENTION_SALIENCY_TOP_K` | `5` | Max saliency regions |
| `ATTENTION_EMBEDDING_DIM` | `256` | Attention embedding dimension |

## Running

```bash
# Development
uvicorn main:app --reload --port 8005

# Docker
docker build -t backtrack-attention .
docker run -p 8005:8005 backtrack-attention
```
