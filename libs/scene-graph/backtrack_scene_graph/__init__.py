"""
Backtrack Scene Graph Library

ISGR (Interaction-augmented Scene Graph Reasoning) implementation
for VLM-native memory.
"""

from backtrack_scene_graph.graph import SceneGraph, SceneNode, SceneEdge
from backtrack_scene_graph.generator import SceneGraphGenerator
from backtrack_scene_graph.spatial import SpatialRelationExtractor, SpatialRelation

__all__ = [
    "SceneGraph",
    "SceneNode",
    "SceneEdge",
    "SceneGraphGenerator",
    "SpatialRelationExtractor",
    "SpatialRelation",
]

__version__ = "0.1.0"
