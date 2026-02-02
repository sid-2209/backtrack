# Backtrack VLM Embeddings

Visual-language model embeddings library using SigLIP, CLIP, and YOLO-World.

## Features

- SigLIP scene embeddings (1152-dim)
- CLIP cross-modal embeddings
- YOLO-World object detection
- Scene composition encoding
- Redis-based embedding cache

## Usage

```python
from backtrack_vlm_embeddings import EmbeddingPipeline, EmbeddingConfig

config = EmbeddingConfig(use_gpu=True)
pipeline = EmbeddingPipeline(config=config)

# Process an image
result = pipeline.process(image_bytes)
print(result.scene_embedding.shape)  # (1152,)
```
