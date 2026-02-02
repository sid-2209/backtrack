"""
LangChain Integration for Backtrack

Provides VLM-native memory for LangChain agents.
"""

from langchain_backtrack.memory import (
    BacktrackVisualMemory,
    BacktrackChatMemory,
)
from langchain_backtrack.retriever import (
    BacktrackVisualRetriever,
    BacktrackMultiModalRetriever,
)
from langchain_backtrack.tools import (
    VisualMemoryStoreTool,
    VisualMemoryQueryTool,
    SceneGraphQueryTool,
)
from langchain_backtrack.callbacks import (
    BacktrackCallbackHandler,
    AttentionCaptureCallback,
)

__version__ = "0.1.0"

__all__ = [
    # Memory
    "BacktrackVisualMemory",
    "BacktrackChatMemory",
    # Retrievers
    "BacktrackVisualRetriever",
    "BacktrackMultiModalRetriever",
    # Tools
    "VisualMemoryStoreTool",
    "VisualMemoryQueryTool",
    "SceneGraphQueryTool",
    # Callbacks
    "BacktrackCallbackHandler",
    "AttentionCaptureCallback",
]
