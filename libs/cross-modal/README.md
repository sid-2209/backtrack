# Backtrack Cross-Modal Library

Advanced cross-modal reasoning and fusion for VLM memory systems.

## Features

### Fusion Strategies
- **Early Fusion** - Concatenate embeddings and project
- **Late Fusion** - Weighted combination of separate projections
- **Attention Fusion** - Cross-modal attention mechanism
- **Gated Fusion** - Learned gating for dynamic weighting

### Cross-Modal Alignment
- **Contrastive Alignment** - CLIP-style contrastive learning
- **Soft Alignment** - Attention-based soft alignment
- **Optimal Transport** - Wasserstein-based alignment

### Reasoning
- **Spatial-Temporal** - "Where was X when Y happened?"
- **Analogical** - "A is to B as C is to ?"
- **Compositional** - Combine multiple concepts

### Retrieval
- **Text → Visual** - Find images from text queries
- **Visual → Text** - Find descriptions from images
- **Hybrid** - Multi-modal retrieval

## Installation

```bash
cd libs/cross-modal
uv pip install -e .
```

## Usage

### Fusion

```python
from backtrack_cross_modal import (
    CrossModalFusion,
    FusionStrategy,
    FusionConfig,
    ModalityEmbedding,
    create_fusion,
)

# Create fusion strategy
config = FusionConfig(
    strategy=FusionStrategy.ATTENTION,
    output_dim=1152,
    num_heads=8,
)

fusion = create_fusion(
    FusionStrategy.ATTENTION,
    config,
    input_dims={"visual": 1152, "text": 768},
)

# Fuse embeddings
embeddings = [
    ModalityEmbedding(
        modality="visual",
        embedding=visual_embedding,
        confidence=0.95,
    ),
    ModalityEmbedding(
        modality="text",
        embedding=text_embedding,
        confidence=0.90,
    ),
]

fused = fusion.fuse(embeddings)
print(f"Fused embedding: {len(fused.embedding)} dims")
print(f"Attention weights: {fused.attention_weights}")
```

### Alignment

```python
from backtrack_cross_modal import ContrastiveAligner, AlignmentConfig

# Create aligner
config = AlignmentConfig(embedding_dim=1152)
aligner = ContrastiveAligner(
    config,
    modality_dims={"text": 768, "visual": 1152},
)

# Align text to visual space
result = aligner.align(
    source_embedding=text_embedding,
    source_modality="text",
    target_modality="visual",
)

print(f"Aligned embedding: {len(result.aligned_embedding)} dims")
print(f"Alignment score: {result.alignment_score}")

# Compute cross-modal similarity
similarity = aligner.compute_similarity(
    text_aligned,
    visual_embedding,
)
```

### Reasoning

```python
from backtrack_cross_modal import (
    SpatialTemporalReasoner,
    AnalogicalReasoner,
    ReasoningQuery,
    ReasoningType,
)

# Spatial-temporal reasoning
reasoner = SpatialTemporalReasoner()

# Add entities
from backtrack_cross_modal.reasoning import SpatialEntity
reasoner.add_entity(SpatialEntity(
    entity_id="car_1",
    label="Red Car",
    embedding=car_embedding,
    position=(10.5, 20.3, 0.0),
    timestamp=1234567890,
))

# Query
query = ReasoningQuery(
    query_type=ReasoningType.SPATIAL_TEMPORAL,
    query_text="Where was the red car at noon?",
    context_embeddings=[car_reference_embedding],
)

result = reasoner.reason(query)
print(f"Answer: {result.answer_text}")
print(f"Confidence: {result.confidence}")
print(f"Reasoning chain: {result.reasoning_chain}")

# Analogical reasoning
analogical = AnalogicalReasoner()

# A : B :: C : ?
query = ReasoningQuery(
    query_type=ReasoningType.ANALOGICAL,
    query_text="King is to Queen as Man is to ?",
    context_embeddings=[
        king_embedding,   # A
        queen_embedding,  # B
        man_embedding,    # C
    ],
)

result = analogical.reason(query)
# Result embedding should be close to "woman"
```

### Retrieval

```python
from backtrack_cross_modal import (
    Text2VisualRetriever,
    Visual2TextRetriever,
    RetrievalConfig,
)
from backtrack_cross_modal.retrieval import RetrievalCandidate

# Text to visual retrieval
config = RetrievalConfig(top_k=10, min_score=0.5)
retriever = Text2VisualRetriever(config)

candidates = [
    RetrievalCandidate(
        id="img_1",
        embedding=image_embedding,
        modality="visual",
        metadata={"url": "https://..."},
    ),
    # ... more candidates
]

results = retriever.retrieve(
    query_embedding=text_embedding,
    query_modality="text",
    target_modality="visual",
    candidates=candidates,
)

for r in results.candidates:
    print(f"ID: {r['id']}, Score: {r['score']:.3f}")
```

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                    Cross-Modal Library                       │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐   │
│  │   Fusion     │  │  Alignment   │  │    Reasoning     │   │
│  ├──────────────┤  ├──────────────┤  ├──────────────────┤   │
│  │ Early        │  │ Contrastive  │  │ Spatial-Temporal │   │
│  │ Late         │  │ Soft         │  │ Analogical       │   │
│  │ Attention    │  │ Optimal      │  │ Compositional    │   │
│  │ Gated        │  │ Transport    │  │ Causal           │   │
│  └──────────────┘  └──────────────┘  └──────────────────┘   │
│                                                              │
│  ┌──────────────────────────────────────────────────────┐   │
│  │                     Retrieval                         │   │
│  ├──────────────────────────────────────────────────────┤   │
│  │ Text2Visual  │  Visual2Text  │  Hybrid  │  MultiModal │   │
│  └──────────────────────────────────────────────────────┘   │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

## Performance Notes

- Fusion operations are ~10ms on CPU for typical embedding sizes
- Alignment adds ~5ms overhead for cross-modal queries  
- Batch operations recommended for >100 candidates
- GPU acceleration available via PyTorch CUDA

## Testing

```bash
cd libs/cross-modal
pytest tests/ -v
```
