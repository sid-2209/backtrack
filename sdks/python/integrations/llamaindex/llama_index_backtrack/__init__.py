"""
LlamaIndex Integration for Backtrack

Provides VLM-native memory and retrieval for LlamaIndex.
"""

from llama_index_backtrack.retriever import (
    BacktrackRetriever,
    BacktrackMultiModalRetriever,
)
from llama_index_backtrack.storage import (
    BacktrackVectorStore,
    BacktrackImageStore,
)
from llama_index_backtrack.memory import (
    BacktrackChatMemory,
    BacktrackVisualMemory,
)
from llama_index_backtrack.readers import (
    BacktrackReader,
    BacktrackImageReader,
)

__version__ = "0.1.0"

__all__ = [
    # Retrievers
    "BacktrackRetriever",
    "BacktrackMultiModalRetriever",
    # Storage
    "BacktrackVectorStore",
    "BacktrackImageStore",
    # Memory
    "BacktrackChatMemory",
    "BacktrackVisualMemory",
    # Readers
    "BacktrackReader",
    "BacktrackImageReader",
]
