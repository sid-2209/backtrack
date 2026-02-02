# LlamaIndex Integration for Backtrack

VLM-native memory and retrieval for LlamaIndex.

## Installation

```bash
pip install llama-index-backtrack
```

## Quick Start

### Retriever

```python
from llama_index_backtrack import BacktrackRetriever
from llama_index.core import VectorStoreIndex

retriever = BacktrackRetriever(
    api_key="bt_...",
    user_id="user_123",
    include_scene_graphs=True,
)

# Retrieve visual memories
nodes = retriever.retrieve("charts showing quarterly revenue")
```

### Vector Store

```python
from llama_index_backtrack import BacktrackVectorStore
from llama_index.core import VectorStoreIndex

vector_store = BacktrackVectorStore(
    api_key="bt_...",
    user_id="user_123",
)

index = VectorStoreIndex.from_vector_store(vector_store)
query_engine = index.as_query_engine()

response = query_engine.query("What dashboards did I see?")
```

### Image Store

```python
from llama_index_backtrack import BacktrackImageStore

image_store = BacktrackImageStore(
    api_key="bt_...",
    user_id="user_123",
)

# Store image
memory_id = image_store.add_image(
    image_bytes,
    description="Dashboard screenshot",
)

# Find similar images
similar = image_store.find_similar(reference_image, top_k=5)

# Spatial query
results = image_store.spatial_query(
    subject="chart",
    relation="left_of",
    target="table",
)
```

### Data Readers

```python
from llama_index_backtrack import BacktrackReader, BacktrackImageReader

# Load text documents
reader = BacktrackReader(api_key="bt_...", user_id="user_123")
documents = reader.load_data(query="meeting notes")

# Load images
image_reader = BacktrackImageReader(api_key="bt_...", user_id="user_123")
image_docs = image_reader.load_data(query="screenshots")
```

### Memory

```python
from llama_index_backtrack import BacktrackChatMemory
from llama_index.core.chat_engine import SimpleChatEngine

memory = BacktrackChatMemory(
    api_key="bt_...",
    user_id="user_123",
)

chat_engine = SimpleChatEngine.from_defaults(memory=memory)
```

## Components

### Retrievers
- `BacktrackRetriever` - Text-to-visual retrieval
- `BacktrackMultiModalRetriever` - Hybrid retrieval
- `BacktrackSpatialRetriever` - Scene graph queries

### Storage
- `BacktrackVectorStore` - Vector store backend
- `BacktrackImageStore` - Image storage and search

### Memory
- `BacktrackChatMemory` - Persistent chat memory
- `BacktrackVisualMemory` - Visual context memory

### Readers
- `BacktrackReader` - Load memories as Documents
- `BacktrackImageReader` - Load as ImageDocuments
- `BacktrackVideoReader` - Load video moments

## License

Apache 2.0
