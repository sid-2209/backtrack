"""
CrewAI Integration for Backtrack

Provides VLM-native memory and tools for CrewAI agents.
"""

from crewai_backtrack.memory import (
    BacktrackCrewMemory,
    BacktrackAgentMemory,
)
from crewai_backtrack.tools import (
    VisualMemoryTool,
    SceneGraphTool,
    VideoMemoryTool,
    backtrack_tools,
)

__version__ = "0.1.0"

__all__ = [
    # Memory
    "BacktrackCrewMemory",
    "BacktrackAgentMemory",
    # Tools
    "VisualMemoryTool",
    "SceneGraphTool",
    "VideoMemoryTool",
    "backtrack_tools",
]
