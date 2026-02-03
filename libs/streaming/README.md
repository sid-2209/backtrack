# Backtrack Streaming Service

Real-time visual streaming service for live video and image processing with WebSocket support.

## Features

- **WebSocket Streaming**: Real-time bidirectional communication for video frames
- **Async Processing**: Non-blocking frame processing with asyncio
- **Session Management**: Multi-session support with automatic cleanup
- **Configurable Pipeline**: Customizable processing pipeline per stream
- **Auto-Reconnection**: Built-in reconnection handling for unstable networks
- **Backpressure Handling**: Intelligent frame dropping under load

## Installation

```bash
uv add backtrack-streaming
```

## Quick Start

```python
from backtrack_streaming import StreamingService, StreamConfig

# Create streaming service
service = StreamingService()

# Start a new stream session
config = StreamConfig(
    session_id="my-session",
    target_fps=30,
    enable_scene_graph=True,
    enable_embedding=True,
)

session = await service.create_session(config)

# Process frames
async for result in session.process_frame(frame_data):
    print(f"Objects detected: {len(result.objects)}")
    print(f"Scene graph: {result.scene_graph}")
```

## WebSocket API

Connect to the WebSocket endpoint and send frames as binary messages:

```javascript
const ws = new WebSocket('ws://localhost:8000/ws/stream/my-session');

// Configure the stream
ws.send(JSON.stringify({
    type: 'config',
    target_fps: 30,
    enable_scene_graph: true
}));

// Send video frames as binary data
const frame = captureFrame();
ws.send(frame);

// Receive results
ws.onmessage = (event) => {
    const result = JSON.parse(event.data);
    console.log('Detected objects:', result.objects);
};
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     Client Applications                          │
│            (Browsers, Mobile Apps, Desktop Apps)                 │
└─────────────────────────────────────────────────────────────────┘
                                │
                                │ WebSocket
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                    Streaming Gateway                             │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐       │
│  │   Session     │  │   Frame       │  │   Result      │       │
│  │   Manager     │  │   Queue       │  │   Publisher   │       │
│  └───────────────┘  └───────────────┘  └───────────────┘       │
└─────────────────────────────────────────────────────────────────┘
                                │
                                ▼
┌─────────────────────────────────────────────────────────────────┐
│                  Processing Pipeline                             │
│  ┌───────────────┐  ┌───────────────┐  ┌───────────────┐       │
│  │   Object      │  │   Scene       │  │   Embedding   │       │
│  │   Detection   │  │   Graph Gen   │  │   Generation  │       │
│  └───────────────┘  └───────────────┘  └───────────────┘       │
└─────────────────────────────────────────────────────────────────┘
```

## Configuration

| Parameter | Type | Default | Description |
|-----------|------|---------|-------------|
| `target_fps` | int | 30 | Target frames per second |
| `max_queue_size` | int | 100 | Maximum frame queue size |
| `enable_scene_graph` | bool | True | Generate scene graphs |
| `enable_embedding` | bool | True | Generate embeddings |
| `enable_ocr` | bool | False | Enable OCR detection |
| `compression` | str | "jpeg" | Frame compression format |
| `quality` | int | 85 | Compression quality (1-100) |

## Performance

- **Latency**: < 50ms end-to-end on GPU
- **Throughput**: Up to 60 FPS per stream
- **Concurrency**: 100+ simultaneous streams per instance
- **Memory**: ~100MB per active stream

## License

MIT License - See LICENSE file for details
