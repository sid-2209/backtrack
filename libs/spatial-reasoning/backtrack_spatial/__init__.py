"""
Backtrack Spatial Reasoning Library

Chain-of-Thought spatial reasoning for VLM memory queries.
"""

from backtrack_spatial.query_parser import (
    QueryParser,
    SpatialQuery,
    SpatialRelation,
)
from backtrack_spatial.graph_traverser import (
    GraphTraverser,
    TraversalResult,
)
from backtrack_spatial.cot_reasoner import (
    SpatialCoTReasoner,
    ReasoningStep,
    ReasoningResult,
)
from backtrack_spatial.reranker import (
    SpatialReranker,
    RankedResult,
)

__all__ = [
    # Query parsing
    "QueryParser",
    "SpatialQuery",
    "SpatialRelation",
    
    # Graph traversal
    "GraphTraverser",
    "TraversalResult",
    
    # CoT reasoning
    "SpatialCoTReasoner",
    "ReasoningStep",
    "ReasoningResult",
    
    # Reranking
    "SpatialReranker",
    "RankedResult",
]

__version__ = "0.1.0"
