"""
Backtrack SDK Integrations

Agent framework integrations for LangChain, LlamaIndex, CrewAI, AutoGen and more.
"""

# Lazy imports to avoid dependency issues
def __getattr__(name: str):
    """Lazy import integrations to avoid requiring all dependencies."""
    
    if name in ("BacktrackVisualMemory", "BacktrackRetriever", "BacktrackVectorStore", "BacktrackCallbackHandler"):
        from backtrack.integrations.langchain import (
            BacktrackVisualMemory,
            BacktrackRetriever,
            BacktrackVectorStore,
            BacktrackCallbackHandler,
        )
        return locals()[name]
    
    if name in ("BacktrackVisualRetriever", "BacktrackVectorIndex", "BacktrackNodeParser", "BacktrackToolSpec"):
        from backtrack.integrations.llamaindex import (
            BacktrackVisualRetriever,
            BacktrackNodeParser,
            BacktrackToolSpec,
        )
        if name == "BacktrackVectorIndex":
            return BacktrackVisualRetriever  # Alias
        return locals()[name]
    
    if name in ("BacktrackMemoryTool", "BacktrackVisualTool", "BacktrackSceneGraphTool", "BacktrackVideoTool"):
        from backtrack.integrations.crewai import (
            BacktrackVisualTool,
            BacktrackSceneGraphTool,
            BacktrackVideoTool,
        )
        if name == "BacktrackMemoryTool":
            return BacktrackVisualTool  # Alias
        return locals()[name]
    
    if name in ("BacktrackAgentMemory", "BacktrackMemoryAgent", "BacktrackVisualCapability"):
        from backtrack.integrations.autogen import (
            BacktrackMemoryAgent,
            BacktrackVisualCapability,
        )
        if name == "BacktrackAgentMemory":
            return BacktrackMemoryAgent  # Alias
        return locals()[name]
    
    raise AttributeError(f"module 'backtrack.integrations' has no attribute '{name}'")


__all__ = [
    # LangChain
    "BacktrackVisualMemory",
    "BacktrackRetriever",
    "BacktrackVectorStore",
    "BacktrackCallbackHandler",
    # LlamaIndex
    "BacktrackVisualRetriever",
    "BacktrackVectorIndex",
    "BacktrackNodeParser",
    "BacktrackToolSpec",
    # CrewAI
    "BacktrackMemoryTool",
    "BacktrackVisualTool",
    "BacktrackSceneGraphTool",
    "BacktrackVideoTool",
    # AutoGen
    "BacktrackAgentMemory",
    "BacktrackMemoryAgent",
    "BacktrackVisualCapability",
]
