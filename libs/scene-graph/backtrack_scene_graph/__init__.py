"""
Backtrack Scene Graph Library

ISGR (Interaction-augmented Scene Graph Reasoning) implementation
for VLM-native memory.
"""

from backtrack_scene_graph.graph import (
    SceneGraph,
    SceneNode,
    SceneEdge,
    BoundingBox,
    RelationType,
)
from backtrack_scene_graph.generator import SceneGraphGenerator
from backtrack_scene_graph.spatial import SpatialRelationExtractor, SpatialConfig
from backtrack_scene_graph.neo4j_store import Neo4jSceneGraphStore

__all__ = [
    # Data structures
    "SceneGraph",
    "SceneNode",
    "SceneEdge",
    "BoundingBox",
    "RelationType",
    
    # Generator
    "SceneGraphGenerator",
    
    # Spatial
    "SpatialRelationExtractor",
    "SpatialConfig",
    
    # Storage
    "Neo4jSceneGraphStore",
]

__version__ = "0.1.0"

