"""
Cross-Modal Retrieval

Retrieve memories across modalities.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import structlog
import torch
import torch.nn.functional as F
from pydantic import BaseModel, Field

from .alignment import ContrastiveAligner, AlignmentConfig

logger = structlog.get_logger()


class RetrievalConfig(BaseModel):
    """Configuration for cross-modal retrieval."""

    embedding_dim: int = Field(default=1152)
    top_k: int = Field(default=10, ge=1)
    min_score: float = Field(default=0.0, ge=0.0, le=1.0)
    rerank: bool = True
    diversity_penalty: float = Field(default=0.0, ge=0.0, le=1.0)


@dataclass
class RetrievalCandidate:
    """A retrieval candidate."""

    id: str
    embedding: list[float]
    modality: str
    score: float = 0.0
    metadata: dict[str, Any] = field(default_factory=dict)


class RetrievalResult(BaseModel):
    """Result of retrieval operation."""

    candidates: list[dict[str, Any]]
    query_modality: str
    target_modality: str
    total_searched: int
    retrieval_time_ms: float


class CrossModalRetriever(ABC):
    """Base class for cross-modal retrieval."""

    def __init__(self, config: RetrievalConfig):
        self.config = config

    @abstractmethod
    def retrieve(
        self,
        query_embedding: list[float],
        query_modality: str,
        target_modality: str,
        candidates: list[RetrievalCandidate],
    ) -> RetrievalResult:
        """Retrieve across modalities."""
        pass

    def _to_tensor(self, embedding: list[float]) -> torch.Tensor:
        return torch.tensor(embedding, dtype=torch.float32)

    def _compute_scores(
        self,
        query: torch.Tensor,
        candidates: torch.Tensor,
    ) -> torch.Tensor:
        """Compute similarity scores."""
        query = F.normalize(query, p=2, dim=-1)
        candidates = F.normalize(candidates, p=2, dim=-1)
        return torch.matmul(candidates, query)


class Text2VisualRetriever(CrossModalRetriever):
    """
    Retrieve visual memories from text queries.

    Uses cross-modal alignment to bridge text and visual spaces.
    """

    def __init__(
        self,
        config: RetrievalConfig,
        aligner: ContrastiveAligner | None = None,
    ):
        super().__init__(config)

        if aligner:
            self.aligner = aligner
        else:
            alignment_config = AlignmentConfig(embedding_dim=config.embedding_dim)
            self.aligner = ContrastiveAligner(
                alignment_config,
                modality_dims={"text": 768, "visual": 1152},
            )

    def retrieve(
        self,
        query_embedding: list[float],
        query_modality: str,
        target_modality: str,
        candidates: list[RetrievalCandidate],
    ) -> RetrievalResult:
        """Retrieve visual memories from text query."""
        import time
        start_time = time.time()

        # Align text query to visual space
        aligned = self.aligner.align(
            source_embedding=query_embedding,
            source_modality="text",
            target_modality="visual",
        )
        query_in_visual_space = self._to_tensor(aligned.aligned_embedding)

        # Score candidates
        visual_candidates = [
            c for c in candidates if c.modality == "visual"
        ]

        if not visual_candidates:
            return RetrievalResult(
                candidates=[],
                query_modality="text",
                target_modality="visual",
                total_searched=0,
                retrieval_time_ms=0,
            )

        candidate_embeddings = torch.stack(
            [self._to_tensor(c.embedding) for c in visual_candidates]
        )

        scores = self._compute_scores(query_in_visual_space, candidate_embeddings)

        # Apply diversity penalty if needed
        if self.config.diversity_penalty > 0:
            scores = self._apply_diversity_penalty(
                scores, candidate_embeddings, self.config.diversity_penalty
            )

        # Get top-k
        top_k = min(self.config.top_k, len(scores))
        top_scores, top_indices = torch.topk(scores, top_k)

        results = []
        for score, idx in zip(top_scores.tolist(), top_indices.tolist()):
            if score >= self.config.min_score:
                candidate = visual_candidates[idx]
                results.append({
                    "id": candidate.id,
                    "score": score,
                    "modality": candidate.modality,
                    "metadata": candidate.metadata,
                })

        elapsed_ms = (time.time() - start_time) * 1000

        return RetrievalResult(
            candidates=results,
            query_modality="text",
            target_modality="visual",
            total_searched=len(visual_candidates),
            retrieval_time_ms=elapsed_ms,
        )

    def _apply_diversity_penalty(
        self,
        scores: torch.Tensor,
        embeddings: torch.Tensor,
        penalty: float,
    ) -> torch.Tensor:
        """Apply MMR-style diversity penalty."""
        # Compute pairwise similarities
        similarities = torch.matmul(embeddings, embeddings.t())

        # Penalize candidates similar to higher-scoring ones
        sorted_indices = torch.argsort(scores, descending=True)

        for i, idx in enumerate(sorted_indices[1:], 1):
            # Max similarity to any higher-ranked candidate
            max_sim = similarities[idx, sorted_indices[:i]].max()
            scores[idx] -= penalty * max_sim

        return scores


class Visual2TextRetriever(CrossModalRetriever):
    """
    Retrieve text/concepts from visual queries.

    Useful for finding descriptions, labels, or related concepts.
    """

    def __init__(
        self,
        config: RetrievalConfig,
        aligner: ContrastiveAligner | None = None,
    ):
        super().__init__(config)

        if aligner:
            self.aligner = aligner
        else:
            alignment_config = AlignmentConfig(embedding_dim=config.embedding_dim)
            self.aligner = ContrastiveAligner(
                alignment_config,
                modality_dims={"visual": 1152, "text": 768},
            )

    def retrieve(
        self,
        query_embedding: list[float],
        query_modality: str,
        target_modality: str,
        candidates: list[RetrievalCandidate],
    ) -> RetrievalResult:
        """Retrieve text from visual query."""
        import time
        start_time = time.time()

        # Align visual to text space
        aligned = self.aligner.align(
            source_embedding=query_embedding,
            source_modality="visual",
            target_modality="text",
        )
        query_in_text_space = self._to_tensor(aligned.aligned_embedding)

        # Score text candidates
        text_candidates = [c for c in candidates if c.modality == "text"]

        if not text_candidates:
            return RetrievalResult(
                candidates=[],
                query_modality="visual",
                target_modality="text",
                total_searched=0,
                retrieval_time_ms=0,
            )

        candidate_embeddings = torch.stack(
            [self._to_tensor(c.embedding) for c in text_candidates]
        )

        scores = self._compute_scores(query_in_text_space, candidate_embeddings)

        # Get top-k
        top_k = min(self.config.top_k, len(scores))
        top_scores, top_indices = torch.topk(scores, top_k)

        results = []
        for score, idx in zip(top_scores.tolist(), top_indices.tolist()):
            if score >= self.config.min_score:
                candidate = text_candidates[idx]
                results.append({
                    "id": candidate.id,
                    "score": score,
                    "modality": candidate.modality,
                    "metadata": candidate.metadata,
                    "text": candidate.metadata.get("text", ""),
                })

        elapsed_ms = (time.time() - start_time) * 1000

        return RetrievalResult(
            candidates=results,
            query_modality="visual",
            target_modality="text",
            total_searched=len(text_candidates),
            retrieval_time_ms=elapsed_ms,
        )


class HybridRetriever(CrossModalRetriever):
    """
    Hybrid retrieval supporting any modality pair.

    Automatically routes to appropriate specialized retriever.
    """

    def __init__(self, config: RetrievalConfig):
        super().__init__(config)

        # Initialize specialized retrievers
        self.text2visual = Text2VisualRetriever(config)
        self.visual2text = Visual2TextRetriever(config)

    def retrieve(
        self,
        query_embedding: list[float],
        query_modality: str,
        target_modality: str,
        candidates: list[RetrievalCandidate],
    ) -> RetrievalResult:
        """Route to appropriate retriever."""
        if query_modality == "text" and target_modality == "visual":
            return self.text2visual.retrieve(
                query_embedding, query_modality, target_modality, candidates
            )
        elif query_modality == "visual" and target_modality == "text":
            return self.visual2text.retrieve(
                query_embedding, query_modality, target_modality, candidates
            )
        else:
            # Same-modality retrieval
            return self._same_modality_retrieve(
                query_embedding, query_modality, candidates
            )

    def _same_modality_retrieve(
        self,
        query_embedding: list[float],
        modality: str,
        candidates: list[RetrievalCandidate],
    ) -> RetrievalResult:
        """Retrieve within the same modality."""
        import time
        start_time = time.time()

        query = self._to_tensor(query_embedding)
        same_modality = [c for c in candidates if c.modality == modality]

        if not same_modality:
            return RetrievalResult(
                candidates=[],
                query_modality=modality,
                target_modality=modality,
                total_searched=0,
                retrieval_time_ms=0,
            )

        candidate_embeddings = torch.stack(
            [self._to_tensor(c.embedding) for c in same_modality]
        )

        scores = self._compute_scores(query, candidate_embeddings)

        top_k = min(self.config.top_k, len(scores))
        top_scores, top_indices = torch.topk(scores, top_k)

        results = []
        for score, idx in zip(top_scores.tolist(), top_indices.tolist()):
            if score >= self.config.min_score:
                candidate = same_modality[idx]
                results.append({
                    "id": candidate.id,
                    "score": score,
                    "modality": candidate.modality,
                    "metadata": candidate.metadata,
                })

        elapsed_ms = (time.time() - start_time) * 1000

        return RetrievalResult(
            candidates=results,
            query_modality=modality,
            target_modality=modality,
            total_searched=len(same_modality),
            retrieval_time_ms=elapsed_ms,
        )

    def multi_modal_retrieve(
        self,
        query_embeddings: dict[str, list[float]],
        candidates: list[RetrievalCandidate],
        fusion_weights: dict[str, float] | None = None,
    ) -> RetrievalResult:
        """
        Retrieve using queries from multiple modalities.

        Fuses results from different modality queries.
        """
        import time
        start_time = time.time()

        # Default weights
        if fusion_weights is None:
            fusion_weights = {m: 1.0 / len(query_embeddings) for m in query_embeddings}

        # Collect scores from each query modality
        all_scores: dict[str, list[float]] = {c.id: [] for c in candidates}

        for modality, query_embedding in query_embeddings.items():
            query = self._to_tensor(query_embedding)

            for candidate in candidates:
                cand_embedding = self._to_tensor(candidate.embedding)
                score = F.cosine_similarity(
                    query.unsqueeze(0), cand_embedding.unsqueeze(0)
                ).item()
                all_scores[candidate.id].append(score * fusion_weights[modality])

        # Aggregate scores
        final_scores = []
        for candidate in candidates:
            total_score = sum(all_scores[candidate.id])
            final_scores.append((candidate, total_score))

        # Sort and get top-k
        final_scores.sort(key=lambda x: x[1], reverse=True)
        top_results = final_scores[: self.config.top_k]

        results = []
        for candidate, score in top_results:
            if score >= self.config.min_score:
                results.append({
                    "id": candidate.id,
                    "score": score,
                    "modality": candidate.modality,
                    "metadata": candidate.metadata,
                })

        elapsed_ms = (time.time() - start_time) * 1000

        return RetrievalResult(
            candidates=results,
            query_modality="multi",
            target_modality="any",
            total_searched=len(candidates),
            retrieval_time_ms=elapsed_ms,
        )
