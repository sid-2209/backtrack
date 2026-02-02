# LangChain Integration for Backtrack

VLM-native memory for LangChain agents.

## Installation

```bash
pip install langchain-backtrack
```

## Quick Start

### Memory

```python
from langchain_backtrack import BacktrackVisualMemory
from langchain_openai import ChatOpenAI
from langchain.agents import create_react_agent

# Create visual memory
memory = BacktrackVisualMemory(
    api_key="bt_...",
    user_id="user_123",
    auto_capture_attention=True,
)

# Use with agent
agent = create_react_agent(
    llm=ChatOpenAI(model="gpt-4o"),
    tools=tools,
    memory=memory,
)
```

### Retriever for RAG

```python
from langchain_backtrack import BacktrackVisualRetriever
from langchain.chains import RetrievalQA

retriever = BacktrackVisualRetriever(
    api_key="bt_...",
    user_id="user_123",
    include_scene_graphs=True,
)

# RAG chain with visual memory
chain = RetrievalQA.from_chain_type(
    llm=ChatOpenAI(model="gpt-4o"),
    retriever=retriever,
)

response = chain.invoke({
    "query": "What charts did I see yesterday?"
})
```

### Tools for Agents

```python
from langchain_backtrack import get_backtrack_tools

# Get all Backtrack tools
tools = get_backtrack_tools(
    api_key="bt_...",
    user_id="user_123",
)

# Available tools:
# - store_visual_memory: Store images with descriptions
# - query_visual_memory: Search visual memories
# - spatial_query: Find images by object relationships
# - find_video_moment: Search video timestamps
```

### Callbacks for Logging

```python
from langchain_backtrack import BacktrackCallbackHandler

handler = BacktrackCallbackHandler(
    api_key="bt_...",
    user_id="user_123",
    log_prompts=True,
    log_completions=True,
)

llm = ChatOpenAI(callbacks=[handler])
```

## Components

### Memory Classes
- `BacktrackVisualMemory` - Visual context memory for agents
- `BacktrackChatMemory` - Persistent chat memory

### Retrievers
- `BacktrackVisualRetriever` - Text-to-visual retrieval
- `BacktrackMultiModalRetriever` - Hybrid text+image retrieval
- `BacktrackSceneGraphRetriever` - Spatial query retrieval

### Tools
- `VisualMemoryStoreTool` - Store visual content
- `VisualMemoryQueryTool` - Query visual memories
- `SceneGraphQueryTool` - Spatial relationship queries
- `VideoMomentQueryTool` - Video timestamp search

### Callbacks
- `BacktrackCallbackHandler` - Log all LLM interactions
- `AttentionCaptureCallback` - Capture VLM attention patterns

## License

Apache 2.0
