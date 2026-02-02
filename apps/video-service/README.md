# Backtrack Video Service

Video Memory Processing Service with automatic keyframe extraction, scene detection, and temporal graph construction.

## Features

- **Keyframe Extraction**: Automatic extraction based on scene changes and intervals
- **Scene Detection**: PySceneDetect integration for intelligent moment detection
- **Temporal Relationships**: Frame-to-frame linking for timeline queries
- **Object Tracking**: Track objects across video frames
- **Embedding Generation**: Per-frame embeddings for semantic search

## API Endpoints

### Process Video
```bash
POST /v1/videos/process
Content-Type: multipart/form-data

file: video.mp4
user_id: user_123
extract_keyframes: true
keyframe_interval_sec: 2.0
```

### Query Video Moments
```bash
POST /v1/videos/query
{
  "user_id": "user_123",
  "query": "When did the error message appear?",
  "top_k": 10
}
```

### Get Video
```bash
GET /v1/videos/{video_id}
```

### Get Timeline
```bash
GET /v1/videos/{video_id}/timeline
```

## Usage with Python SDK

```python
from backtrack import BacktrackClient
from backtrack.video import VideoContent

client = BacktrackClient(api_key="bt_...")

# Store video memory
video = client.video.store(
    user_id="user_123",
    video_content=VideoContent.from_file("demo.mp4"),
    extract_keyframes=True,
    track_objects=True,
)

# Find moments
moments = client.video.find_moments(
    user_id="user_123",
    query="Show the dashboard loading"
)

for moment in moments:
    print(f"Found at {moment.timestamp_ms}ms: {moment.frame_url}")
```

## Configuration

| Variable | Default | Description |
|----------|---------|-------------|
| `VIDEO_MINIO_ENDPOINT` | `localhost:9000` | MinIO endpoint |
| `VIDEO_DATABASE_URL` | `postgresql+asyncpg://...` | Database URL |
| `VIDEO_MIN_KEYFRAME_INTERVAL_SEC` | `1.0` | Min interval between keyframes |
| `VIDEO_MAX_KEYFRAMES_PER_VIDEO` | `500` | Max keyframes to extract |
| `VIDEO_SCENE_THRESHOLD` | `30.0` | Scene change detection threshold |

## Running

```bash
# Development
uvicorn main:app --reload --port 8006

# Docker
docker build -t backtrack-video .
docker run -p 8006:8006 backtrack-video
```
