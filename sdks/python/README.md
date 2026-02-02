# Backtrack Python SDK

> **Enterprise Memory Layer for Vision Language AI Agents**

## Installation

```bash
pip install backtrack
```

## Quick Start

```python
from backtrack import BacktrackClient, VisualContent

# Initialize client
client = BacktrackClient(api_key="bt_...")

# Store visual memory with scene graph
memory = client.visual.store(
    user_id="user_123",
    visual_content=VisualContent.from_file("dashboard.png"),
    content="Analyzed Q3 revenue dashboard",
    extract_scene_graph=True
)

# Cross-modal query: text → visual
results = client.visual.query(
    user_id="user_123",
    text="Find charts showing declining revenue",
    include_scene_graph=True
)

# Spatial query using scene graph relationships
from backtrack.visual import SceneQuery

results = client.visual.spatial_query(
    user_id="user_123",
    query=SceneQuery(
        find="bar_chart",
        relationship="left_of",
        target="data_table"
    )
)

# Visual similarity search
similar = client.visual.find_similar(
    user_id="user_123",
    reference_image=VisualContent.from_file("reference.png"),
    min_similarity=0.8
)
```

## Video Memory

```python
from backtrack.video import VideoContent

# Store video with keyframe extraction
video = client.video.store(
    user_id="user_123",
    video_content=VideoContent.from_file("recording.mp4"),
    extract_keyframes=True,
    track_objects=True
)

# Find specific moments
moments = client.video.find_moments(
    video_id=video.id,
    query="When did the error message appear?"
)
```

## Attention Capture

```python
from backtrack import AttentionCapture

# Capture VLM attention patterns
with AttentionCapture(client, model="gpt-4o") as capture:
    response = openai.chat.completions.create(
        model="gpt-4o",
        messages=[{
            "role": "user",
            "content": [
                {"type": "text", "text": "Analyze this chart"},
                {"type": "image_url", "image_url": {"url": image_url}}
            ]
        }]
    )
    
    # Store with attention data
    memory = capture.store_with_attention(
        user_id="user_123",
        content=response.choices[0].message.content,
        visual_content=VisualContent.from_file("chart.png")
    )
```

## Documentation

Full documentation: https://docs.backtrack.ai/sdk/python

## License

Apache 2.0
