"""
Cross-Modal Alignment

Aligning embeddings from different modalities into a shared space.
"""

from abc import ABC, abstractmethod
from typing import Any

import numpy as np
import structlog
import torch
import torch.nn as nn
import torch.nn.functional as F
from pydantic import BaseModel, Field

logger = structlog.get_logger()


class AlignmentConfig(BaseModel):
    """Configuration for alignment."""

    embedding_dim: int = Field(default=1152, ge=64)
    temperature: float = Field(default=0.07, ge=0.01, le=1.0)
    margin: float = Field(default=0.2, ge=0.0, le=1.0)
    hidden_dim: int = Field(default=2048, ge=256)


class AlignedPair(BaseModel):
    """A pair of aligned embeddings."""

    source_modality: str
    target_modality: str
    source_embedding: list[float]
    target_embedding: list[float]
    alignment_score: float = Field(ge=0.0, le=1.0)


class AlignmentResult(BaseModel):
    """Result of alignment operation."""

    aligned_embedding: list[float]
    source_modality: str
    target_modality: str
    alignment_score: float
    metadata: dict[str, Any] | None = None


class CrossModalAligner(ABC):
    """Base class for cross-modal alignment."""

    def __init__(self, config: AlignmentConfig):
        self.config = config

    @abstractmethod
    def align(
        self,
        source_embedding: list[float],
        source_modality: str,
        target_modality: str,
    ) -> AlignmentResult:
        """Align embedding from source to target modality space."""
        pass

    @abstractmethod
    def compute_similarity(
        self,
        embedding_a: list[float],
        embedding_b: list[float],
    ) -> float:
        """Compute similarity between embeddings."""
        pass

    def _to_tensor(self, embedding: list[float]) -> torch.Tensor:
        """Convert embedding to tensor."""
        return torch.tensor(embedding, dtype=torch.float32)

    def _to_list(self, tensor: torch.Tensor) -> list[float]:
        """Convert tensor to list."""
        return tensor.detach().cpu().numpy().tolist()

    def _normalize(self, tensor: torch.Tensor) -> torch.Tensor:
        """L2 normalize."""
        return F.normalize(tensor, p=2, dim=-1)


class ContrastiveAligner(CrossModalAligner):
    """
    Contrastive learning-based alignment (CLIP-style).

    Uses InfoNCE loss for training, cosine similarity for inference.
    """

    def __init__(
        self,
        config: AlignmentConfig,
        modality_dims: dict[str, int],
    ):
        super().__init__(config)
        self.modality_dims = modality_dims

        # Projection heads for each modality
        self.projections = nn.ModuleDict()
        for modality, dim in modality_dims.items():
            self.projections[modality] = nn.Sequential(
                nn.Linear(dim, config.hidden_dim),
                nn.GELU(),
                nn.Linear(config.hidden_dim, config.embedding_dim),
            )

        # Learnable temperature
        self.log_temp = nn.Parameter(torch.log(torch.tensor(config.temperature)))

    @property
    def temperature(self) -> float:
        """Get current temperature."""
        return self.log_temp.exp().item()

    def project(
        self, embedding: list[float], modality: str
    ) -> torch.Tensor:
        """Project embedding to shared space."""
        tensor = self._to_tensor(embedding)

        if modality in self.projections:
            with torch.no_grad():
                projected = self.projections[modality](tensor)
        else:
            # Identity if no projection
            projected = tensor

        return self._normalize(projected)

    def align(
        self,
        source_embedding: list[float],
        source_modality: str,
        target_modality: str,
    ) -> AlignmentResult:
        """Project source embedding to shared space."""
        projected = self.project(source_embedding, source_modality)

        return AlignmentResult(
            aligned_embedding=self._to_list(projected),
            source_modality=source_modality,
            target_modality=target_modality,
            alignment_score=1.0,  # Projection is deterministic
        )

    def compute_similarity(
        self,
        embedding_a: list[float],
        embedding_b: list[float],
    ) -> float:
        """Compute cosine similarity with temperature scaling."""
        a = self._to_tensor(embedding_a)
        b = self._to_tensor(embedding_b)

        a = self._normalize(a)
        b = self._normalize(b)

        similarity = F.cosine_similarity(a, b, dim=-1).item()

        # Apply temperature
        return float(np.clip(similarity / self.temperature, -1, 1))

    def compute_batch_similarity(
        self,
        embeddings_a: list[list[float]],
        embeddings_b: list[list[float]],
    ) -> np.ndarray:
        """Compute pairwise similarities between two sets."""
        a = torch.stack([self._to_tensor(e) for e in embeddings_a])
        b = torch.stack([self._to_tensor(e) for e in embeddings_b])

        a = self._normalize(a)
        b = self._normalize(b)

        # Pairwise cosine similarity
        similarity_matrix = torch.mm(a, b.t())

        return (similarity_matrix / self.temperature).numpy()


class SoftAligner(CrossModalAligner):
    """
    Soft alignment using attention mechanism.

    Allows partial alignment between modalities.
    """

    def __init__(
        self,
        config: AlignmentConfig,
        modality_dims: dict[str, int],
    ):
        super().__init__(config)
        self.modality_dims = modality_dims

        # Modality-specific encoders
        self.encoders = nn.ModuleDict()
        for modality, dim in modality_dims.items():
            self.encoders[modality] = nn.Sequential(
                nn.Linear(dim, config.hidden_dim),
                nn.LayerNorm(config.hidden_dim),
                nn.GELU(),
                nn.Linear(config.hidden_dim, config.embedding_dim),
            )

        # Cross-modal attention
        self.cross_attention = nn.MultiheadAttention(
            embed_dim=config.embedding_dim,
            num_heads=8,
            batch_first=True,
        )

        # Alignment confidence predictor
        self.confidence_head = nn.Sequential(
            nn.Linear(config.embedding_dim * 2, config.hidden_dim),
            nn.ReLU(),
            nn.Linear(config.hidden_dim, 1),
            nn.Sigmoid(),
        )

    def encode(self, embedding: list[float], modality: str) -> torch.Tensor:
        """Encode embedding with modality-specific encoder."""
        tensor = self._to_tensor(embedding)

        if modality in self.encoders:
            with torch.no_grad():
                encoded = self.encoders[modality](tensor)
        else:
            encoded = tensor

        return self._normalize(encoded)

    def align(
        self,
        source_embedding: list[float],
        source_modality: str,
        target_modality: str,
        target_references: list[list[float]] | None = None,
    ) -> AlignmentResult:
        """
        Align source to target modality space.

        If target_references provided, uses cross-attention for soft alignment.
        """
        source_encoded = self.encode(source_embedding, source_modality)

        if target_references:
            # Soft alignment via attention
            target_encodings = torch.stack(
                [self.encode(ref, target_modality) for ref in target_references]
            ).unsqueeze(0)

            source_query = source_encoded.unsqueeze(0).unsqueeze(0)

            with torch.no_grad():
                aligned, attn_weights = self.cross_attention(
                    source_query, target_encodings, target_encodings
                )
                aligned = aligned.squeeze()

                # Predict alignment confidence
                combined = torch.cat([source_encoded, aligned], dim=-1)
                confidence = self.confidence_head(combined).item()
        else:
            # Direct projection
            aligned = source_encoded
            confidence = 1.0

        return AlignmentResult(
            aligned_embedding=self._to_list(aligned),
            source_modality=source_modality,
            target_modality=target_modality,
            alignment_score=confidence,
        )

    def compute_similarity(
        self,
        embedding_a: list[float],
        embedding_b: list[float],
    ) -> float:
        """Compute similarity between embeddings."""
        a = self._to_tensor(embedding_a)
        b = self._to_tensor(embedding_b)

        return F.cosine_similarity(a, b, dim=-1).item()


class OptimalTransportAligner(CrossModalAligner):
    """
    Optimal transport-based alignment.

    Finds optimal mapping between modality distributions.
    """

    def __init__(
        self,
        config: AlignmentConfig,
        modality_dims: dict[str, int],
    ):
        super().__init__(config)
        self.modality_dims = modality_dims

        # Transport matrices (learned)
        self.transport_matrices: dict[tuple[str, str], torch.Tensor] = {}

    def _compute_transport_plan(
        self,
        source_embeddings: list[list[float]],
        target_embeddings: list[list[float]],
        num_iterations: int = 100,
        reg: float = 0.1,
    ) -> torch.Tensor:
        """Compute optimal transport plan using Sinkhorn algorithm."""
        source = torch.stack([self._to_tensor(e) for e in source_embeddings])
        target = torch.stack([self._to_tensor(e) for e in target_embeddings])

        n, m = source.size(0), target.size(0)

        # Cost matrix (pairwise distances)
        cost = torch.cdist(source, target, p=2)

        # Sinkhorn iterations
        K = torch.exp(-cost / reg)
        u = torch.ones(n) / n
        v = torch.ones(m) / m

        for _ in range(num_iterations):
            u = 1.0 / (K @ v)
            v = 1.0 / (K.t() @ u)

        # Transport plan
        transport = torch.diag(u) @ K @ torch.diag(v)

        return transport

    def align(
        self,
        source_embedding: list[float],
        source_modality: str,
        target_modality: str,
    ) -> AlignmentResult:
        """Align using pre-computed transport."""
        key = (source_modality, target_modality)

        if key in self.transport_matrices:
            transport = self.transport_matrices[key]
            source = self._to_tensor(source_embedding)

            with torch.no_grad():
                # Apply transport
                aligned = transport @ source

            return AlignmentResult(
                aligned_embedding=self._to_list(aligned),
                source_modality=source_modality,
                target_modality=target_modality,
                alignment_score=1.0,
            )
        else:
            # Identity alignment if no transport learned
            return AlignmentResult(
                aligned_embedding=source_embedding,
                source_modality=source_modality,
                target_modality=target_modality,
                alignment_score=0.5,
                metadata={"warning": "No transport matrix available"},
            )

    def compute_similarity(
        self,
        embedding_a: list[float],
        embedding_b: list[float],
    ) -> float:
        """Compute Wasserstein-inspired similarity."""
        a = self._to_tensor(embedding_a)
        b = self._to_tensor(embedding_b)

        # Use negative L2 distance as similarity proxy
        distance = torch.norm(a - b, p=2).item()
        similarity = 1.0 / (1.0 + distance)

        return similarity

    def learn_transport(
        self,
        source_embeddings: list[list[float]],
        target_embeddings: list[list[float]],
        source_modality: str,
        target_modality: str,
    ):
        """Learn transport matrix from paired data."""
        transport = self._compute_transport_plan(
            source_embeddings, target_embeddings
        )
        self.transport_matrices[(source_modality, target_modality)] = transport
        logger.info(
            "learned_transport",
            source=source_modality,
            target=target_modality,
            samples=len(source_embeddings),
        )
