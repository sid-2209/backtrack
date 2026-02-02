"""
Cross-Modal Fusion Strategies

Different approaches to combining embeddings from multiple modalities.
"""

from abc import ABC, abstractmethod
from enum import Enum
from typing import Any

import numpy as np
import structlog
import torch
import torch.nn as nn
import torch.nn.functional as F
from pydantic import BaseModel, Field

logger = structlog.get_logger()


class FusionStrategy(str, Enum):
    """Available fusion strategies."""

    EARLY = "early"  # Concatenate then project
    LATE = "late"  # Average/weighted sum of separate embeddings
    ATTENTION = "attention"  # Cross-attention fusion
    GATED = "gated"  # Learned gating mechanism
    HIERARCHICAL = "hierarchical"  # Multi-level fusion


class FusionConfig(BaseModel):
    """Configuration for fusion operations."""

    strategy: FusionStrategy = FusionStrategy.ATTENTION
    output_dim: int = Field(default=1152, ge=64)  # Match SigLIP
    dropout: float = Field(default=0.1, ge=0.0, le=0.5)
    num_heads: int = Field(default=8, ge=1)
    hidden_dim: int = Field(default=2048, ge=256)
    normalize_output: bool = True


class ModalityEmbedding(BaseModel):
    """Embedding from a single modality."""

    modality: str  # "visual", "text", "audio", "spatial", "temporal"
    embedding: list[float]
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    metadata: dict[str, Any] | None = None

    class Config:
        arbitrary_types_allowed = True


class FusedEmbedding(BaseModel):
    """Result of cross-modal fusion."""

    embedding: list[float]
    modalities: list[str]
    fusion_strategy: FusionStrategy
    attention_weights: dict[str, float] | None = None
    confidence: float = Field(ge=0.0, le=1.0)


class CrossModalFusion(ABC):
    """Base class for cross-modal fusion."""

    def __init__(self, config: FusionConfig):
        self.config = config

    @abstractmethod
    def fuse(self, embeddings: list[ModalityEmbedding]) -> FusedEmbedding:
        """Fuse embeddings from multiple modalities."""
        pass

    def _to_tensor(self, embedding: list[float]) -> torch.Tensor:
        """Convert embedding list to tensor."""
        return torch.tensor(embedding, dtype=torch.float32)

    def _to_list(self, tensor: torch.Tensor) -> list[float]:
        """Convert tensor to list."""
        return tensor.detach().cpu().numpy().tolist()

    def _normalize(self, tensor: torch.Tensor) -> torch.Tensor:
        """L2 normalize tensor."""
        return F.normalize(tensor, p=2, dim=-1)


class EarlyFusion(CrossModalFusion):
    """
    Early fusion: concatenate embeddings then project.

    Simple but effective for aligned modalities.
    """

    def __init__(self, config: FusionConfig, input_dims: dict[str, int]):
        super().__init__(config)
        self.input_dims = input_dims

        total_input_dim = sum(input_dims.values())
        self.projection = nn.Sequential(
            nn.Linear(total_input_dim, config.hidden_dim),
            nn.ReLU(),
            nn.Dropout(config.dropout),
            nn.Linear(config.hidden_dim, config.output_dim),
        )

    def fuse(self, embeddings: list[ModalityEmbedding]) -> FusedEmbedding:
        """Concatenate and project embeddings."""
        # Concatenate embeddings
        tensors = [self._to_tensor(e.embedding) for e in embeddings]
        concatenated = torch.cat(tensors, dim=-1)

        # Project to output dimension
        with torch.no_grad():
            fused = self.projection(concatenated)

        if self.config.normalize_output:
            fused = self._normalize(fused)

        return FusedEmbedding(
            embedding=self._to_list(fused),
            modalities=[e.modality for e in embeddings],
            fusion_strategy=FusionStrategy.EARLY,
            confidence=float(np.mean([e.confidence for e in embeddings])),
        )


class LateFusion(CrossModalFusion):
    """
    Late fusion: weighted combination of projected embeddings.

    Preserves modality-specific information.
    """

    def __init__(self, config: FusionConfig, input_dims: dict[str, int]):
        super().__init__(config)
        self.input_dims = input_dims

        # Per-modality projections
        self.projections = nn.ModuleDict(
            {
                modality: nn.Linear(dim, config.output_dim)
                for modality, dim in input_dims.items()
            }
        )

        # Learnable weights (or use confidence-based)
        self.use_learned_weights = False

    def fuse(
        self,
        embeddings: list[ModalityEmbedding],
        weights: dict[str, float] | None = None,
    ) -> FusedEmbedding:
        """Weight and combine projected embeddings."""
        projected = []
        modality_weights = []

        for emb in embeddings:
            tensor = self._to_tensor(emb.embedding)

            # Project to common space
            if emb.modality in self.projections:
                with torch.no_grad():
                    proj = self.projections[emb.modality](tensor)
            else:
                # If no projection, pad or truncate
                proj = F.pad(
                    tensor, (0, self.config.output_dim - len(emb.embedding))
                )[: self.config.output_dim]

            projected.append(proj)

            # Get weight
            if weights and emb.modality in weights:
                modality_weights.append(weights[emb.modality])
            else:
                modality_weights.append(emb.confidence)

        # Normalize weights
        weight_sum = sum(modality_weights)
        modality_weights = [w / weight_sum for w in modality_weights]

        # Weighted combination
        stacked = torch.stack(projected)
        weight_tensor = torch.tensor(modality_weights).unsqueeze(-1)
        fused = (stacked * weight_tensor).sum(dim=0)

        if self.config.normalize_output:
            fused = self._normalize(fused)

        return FusedEmbedding(
            embedding=self._to_list(fused),
            modalities=[e.modality for e in embeddings],
            fusion_strategy=FusionStrategy.LATE,
            attention_weights={
                e.modality: w for e, w in zip(embeddings, modality_weights)
            },
            confidence=float(np.mean([e.confidence for e in embeddings])),
        )


class AttentionFusion(CrossModalFusion):
    """
    Attention-based fusion: cross-modal attention.

    Most expressive, learns modality interactions.
    """

    def __init__(self, config: FusionConfig, input_dims: dict[str, int]):
        super().__init__(config)
        self.input_dims = input_dims

        # Project all modalities to same dimension
        self.input_projections = nn.ModuleDict(
            {
                modality: nn.Linear(dim, config.output_dim)
                for modality, dim in input_dims.items()
            }
        )

        # Multi-head cross-attention
        self.cross_attention = nn.MultiheadAttention(
            embed_dim=config.output_dim,
            num_heads=config.num_heads,
            dropout=config.dropout,
            batch_first=True,
        )

        # Output projection
        self.output_projection = nn.Sequential(
            nn.Linear(config.output_dim, config.hidden_dim),
            nn.GELU(),
            nn.Dropout(config.dropout),
            nn.Linear(config.hidden_dim, config.output_dim),
        )

        # Layer norm
        self.layer_norm = nn.LayerNorm(config.output_dim)

    def fuse(self, embeddings: list[ModalityEmbedding]) -> FusedEmbedding:
        """Fuse using cross-modal attention."""
        # Project inputs
        projected = []
        for emb in embeddings:
            tensor = self._to_tensor(emb.embedding).unsqueeze(0)  # Add batch dim

            if emb.modality in self.input_projections:
                with torch.no_grad():
                    proj = self.input_projections[emb.modality](tensor)
            else:
                proj = tensor

            projected.append(proj)

        # Stack as sequence [batch=1, seq_len=num_modalities, dim]
        sequence = torch.cat(projected, dim=0).unsqueeze(0)

        # Self-attention across modalities
        with torch.no_grad():
            attended, attention_weights = self.cross_attention(
                sequence, sequence, sequence, need_weights=True
            )

            # Residual + layer norm
            attended = self.layer_norm(attended + sequence)

            # Pool across modalities (mean)
            pooled = attended.mean(dim=1)

            # Output projection
            fused = self.output_projection(pooled).squeeze(0)

        if self.config.normalize_output:
            fused = self._normalize(fused)

        # Extract attention weights per modality
        attn_weights = attention_weights.squeeze().mean(dim=0).tolist()

        return FusedEmbedding(
            embedding=self._to_list(fused),
            modalities=[e.modality for e in embeddings],
            fusion_strategy=FusionStrategy.ATTENTION,
            attention_weights={
                e.modality: float(w) for e, w in zip(embeddings, attn_weights)
            },
            confidence=float(np.mean([e.confidence for e in embeddings])),
        )


class GatedFusion(CrossModalFusion):
    """
    Gated fusion: learned gating controls information flow.

    Good for handling missing/noisy modalities.
    """

    def __init__(self, config: FusionConfig, input_dims: dict[str, int]):
        super().__init__(config)
        self.input_dims = input_dims
        self.num_modalities = len(input_dims)

        # Project all to same dimension
        self.input_projections = nn.ModuleDict(
            {
                modality: nn.Linear(dim, config.output_dim)
                for modality, dim in input_dims.items()
            }
        )

        # Gating network
        self.gate = nn.Sequential(
            nn.Linear(config.output_dim * self.num_modalities, config.hidden_dim),
            nn.ReLU(),
            nn.Linear(config.hidden_dim, self.num_modalities),
            nn.Softmax(dim=-1),
        )

        # Output projection
        self.output_projection = nn.Linear(config.output_dim, config.output_dim)

    def fuse(self, embeddings: list[ModalityEmbedding]) -> FusedEmbedding:
        """Fuse with learned gating."""
        # Project inputs
        projected = []
        for emb in embeddings:
            tensor = self._to_tensor(emb.embedding)

            if emb.modality in self.input_projections:
                with torch.no_grad():
                    proj = self.input_projections[emb.modality](tensor)
            else:
                proj = tensor[: self.config.output_dim]

            projected.append(proj)

        # Calculate gates
        with torch.no_grad():
            concatenated = torch.cat(projected, dim=-1)
            gates = self.gate(concatenated)

            # Gated combination
            stacked = torch.stack(projected)
            gated = (stacked * gates.unsqueeze(-1)).sum(dim=0)

            # Output projection
            fused = self.output_projection(gated)

        if self.config.normalize_output:
            fused = self._normalize(fused)

        return FusedEmbedding(
            embedding=self._to_list(fused),
            modalities=[e.modality for e in embeddings],
            fusion_strategy=FusionStrategy.GATED,
            attention_weights={
                e.modality: float(g) for e, g in zip(embeddings, gates.tolist())
            },
            confidence=float(np.mean([e.confidence for e in embeddings])),
        )


def create_fusion(
    strategy: FusionStrategy,
    config: FusionConfig | None = None,
    input_dims: dict[str, int] | None = None,
) -> CrossModalFusion:
    """Factory function to create fusion strategy."""
    config = config or FusionConfig(strategy=strategy)
    input_dims = input_dims or {"visual": 1152, "text": 768}

    if strategy == FusionStrategy.EARLY:
        return EarlyFusion(config, input_dims)
    elif strategy == FusionStrategy.LATE:
        return LateFusion(config, input_dims)
    elif strategy == FusionStrategy.ATTENTION:
        return AttentionFusion(config, input_dims)
    elif strategy == FusionStrategy.GATED:
        return GatedFusion(config, input_dims)
    else:
        raise ValueError(f"Unknown fusion strategy: {strategy}")
