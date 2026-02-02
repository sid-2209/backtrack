"""
Backtrack Cross-Modal Library

Advanced cross-modal reasoning and fusion algorithms:
- Text ↔ Visual alignment
- Temporal ↔ Spatial reasoning
- Multi-modal embedding fusion
- Cross-modal retrieval
"""

from backtrack_cross_modal.fusion import (
    CrossModalFusion,
    FusionStrategy,
    AttentionFusion,
    GatedFusion,
    EarlyFusion,
    LateFusion,
)
from backtrack_cross_modal.alignment import (
    CrossModalAligner,
    ContrastiveAligner,
    SoftAligner,
)
from backtrack_cross_modal.reasoning import (
    CrossModalReasoner,
    SpatialTemporalReasoner,
    AnalogicalReasoner,
)
from backtrack_cross_modal.retrieval import (
    CrossModalRetriever,
    Text2VisualRetriever,
    Visual2TextRetriever,
)

__version__ = "0.1.0"

__all__ = [
    # Fusion
    "CrossModalFusion",
    "FusionStrategy",
    "AttentionFusion",
    "GatedFusion",
    "EarlyFusion",
    "LateFusion",
    # Alignment
    "CrossModalAligner",
    "ContrastiveAligner",
    "SoftAligner",
    # Reasoning
    "CrossModalReasoner",
    "SpatialTemporalReasoner",
    "AnalogicalReasoner",
    # Retrieval
    "CrossModalRetriever",
    "Text2VisualRetriever",
    "Visual2TextRetriever",
]
