"""
Backtrack Python SDK

The world's first enterprise memory layer for Vision Language AI Agents.

Example:
    from backtrack import BacktrackClient, VisualContent
    
    client = BacktrackClient(api_key="bt_...")
    
    # Store visual memory
    memory = client.visual.store(
        user_id="user_123",
        visual_content=VisualContent.from_file("dashboard.png"),
        content="Analyzed Q3 revenue",
        extract_scene_graph=True
    )
    
    # Cross-modal query
    results = client.visual.query(
        user_id="user_123",
        text="Find charts showing declining revenue"
    )
"""

from backtrack.client import BacktrackClient
from backtrack.visual import VisualMemory, VisualContent
from backtrack.video import VideoMemory
from backtrack.attention import AttentionCapture
from backtrack.types import (
    Memory,
    VisualMemoryResult,
    SceneGraph,
    AttentionMap,
    VideoFrame,
    QueryResult,
)
from backtrack.config import BacktrackConfig

__all__ = [
    # Main client
    "BacktrackClient",
    "BacktrackConfig",
    
    # Visual memory
    "VisualMemory",
    "VisualContent",
    
    # Video memory
    "VideoMemory",
    
    # Attention capture
    "AttentionCapture",
    
    # Types
    "Memory",
    "VisualMemoryResult",
    "SceneGraph",
    "AttentionMap",
    "VideoFrame",
    "QueryResult",
]

# Lazy imports for integrations (to avoid dependency issues)
def __getattr__(name):
    """Lazy load integrations."""
    if name == "integrations":
        from backtrack import integrations
        return integrations
    raise AttributeError(f"module 'backtrack' has no attribute '{name}'")

__version__ = "0.1.0"
