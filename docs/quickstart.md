# Backtrack Quickstart Guide

Get started with Backtrack, the enterprise memory layer for Vision Language AI agents.

## Installation

### Python SDK

```bash
pip install backtrack
```

### TypeScript SDK

```bash
npm install @backtrack/sdk
# or
yarn add @backtrack/sdk
```

### Docker (Self-Hosted)

```bash
# Clone the repository
git clone https://github.com/backtrack-ai/backtrack.git
cd backtrack

# Start all services
docker-compose -f infra/docker/docker-compose.yml up -d
```

## Quick Start

### Python

```python
from backtrack import BacktrackClient

# Initialize the client
client = BacktrackClient(
    api_url="http://localhost:8000",  # or https://api.backtrack.ai
    api_key="your-api-key"
)

# Store a visual memory
memory = client.visual.store(
    user_id="agent_001",
    image_url="https://example.com/screenshot.png",
    content="Dashboard showing Q4 revenue metrics",
    extract_scene_graph=True
)

print(f"Stored memory: {memory.id}")
print(f"Objects detected: {memory.object_count}")

# Query memories
results = client.visual.query(
    user_id="agent_001",
    text="revenue dashboard",
    top_k=5
)

for result in results:
    print(f"Memory: {result.memory_id}, Score: {result.similarity:.2f}")
```

### TypeScript

```typescript
import { BacktrackClient, VisualContent } from '@backtrack/sdk';

// Initialize the client
const client = new BacktrackClient({
  apiUrl: 'http://localhost:8000',
  apiKey: 'your-api-key'
});

// Store a visual memory
const memory = await client.visual.store({
  userId: 'agent_001',
  visualContent: await VisualContent.fromUrl('https://example.com/screenshot.png'),
  content: 'Dashboard showing Q4 revenue metrics',
  extractSceneGraph: true
});

console.log(`Stored memory: ${memory.memoryId}`);

// Query memories
const results = await client.visual.query({
  userId: 'agent_001',
  text: 'revenue dashboard',
  topK: 5
});

results.forEach(r => {
  console.log(`Memory: ${r.memoryId}, Score: ${r.score.toFixed(2)}`);
});
```

## Core Concepts

### Visual Memory

A visual memory is an image or screenshot stored with:
- **Scene Embedding**: SigLIP 2 embedding for semantic similarity search
- **Scene Graph**: Objects and their spatial relationships (ISGR-based)
- **Attention Map**: Where the VLM focused when processing the image
- **Metadata**: Custom tags, timestamps, and context

### Scene Graph Queries

Query memories by spatial relationships:

```python
# Find images with a laptop on a desk
results = client.visual.spatial_query(
    user_id="agent_001",
    constraints=[
        {"subject": "laptop", "relation": "on", "object": "desk"},
        {"subject": "monitor", "relation": "right_of", "object": "laptop"}
    ]
)
```

### Attention-Based Retrieval

Find memories where the VLM focused on specific regions:

```python
# Capture attention from your VLM
attention = client.attention.capture(
    memory_id="mem_123",
    model="gpt-4o",
    attention_weights=attention_tensor,
    task="identify UI elements"
)

# Later, find similar attention patterns
similar = client.attention.query(
    embedding=attention.embedding,
    model="gpt-4o",
    top_k=10
)
```

### Video Memory

Process and query video content:

```python
# Store a video with keyframe extraction
video = client.video.store(
    user_id="agent_001",
    video_url="https://example.com/meeting.mp4",
    content="Weekly standup meeting",
    extract_keyframes=True,
    generate_scene_graphs=True
)

# Find specific moments
moments = client.video.find_moments(
    video_id=video.id,
    query="presenter showing slides",
    top_k=5
)

for moment in moments:
    print(f"Timestamp: {moment.timestamp_ms}ms, Score: {moment.score:.2f}")
```

## Agent Framework Integrations

### LangChain

```python
from backtrack.integrations.langchain import BacktrackVisualMemory

# Add Backtrack as memory for your LangChain agent
memory = BacktrackVisualMemory(
    api_url="http://localhost:8000",
    api_key="your-api-key",
    user_id="agent_001"
)

# Use with your agent
from langchain.agents import create_openai_functions_agent
from langchain_openai import ChatOpenAI

llm = ChatOpenAI(model="gpt-4o")
agent = create_openai_functions_agent(
    llm=llm,
    tools=tools,
    memory=memory
)
```

### LlamaIndex

```python
from backtrack.integrations.llamaindex import BacktrackVisualRetriever

retriever = BacktrackVisualRetriever(
    api_url="http://localhost:8000",
    api_key="your-api-key",
    user_id="agent_001"
)

# Use in a query engine
from llama_index.core import VectorStoreIndex
index = VectorStoreIndex.from_retriever(retriever)
query_engine = index.as_query_engine()
```

### CrewAI

```python
from backtrack.integrations.crewai import BacktrackVisualTool

# Create a tool for CrewAI agents
visual_tool = BacktrackVisualTool(
    api_url="http://localhost:8000",
    api_key="your-api-key"
)

# Add to your agent
from crewai import Agent

agent = Agent(
    role="Visual Analyst",
    goal="Analyze visual content",
    tools=[visual_tool]
)
```

### AutoGen

```python
from backtrack.integrations.autogen import BacktrackMemoryAgent

# Create an AutoGen agent with visual memory
agent = BacktrackMemoryAgent(
    name="visual_assistant",
    api_url="http://localhost:8000",
    api_key="your-api-key",
    user_id="agent_001"
)

# Auto-capture screenshots during operation
async with agent.auto_capture():
    # Agent performs tasks...
    # Screenshots are automatically stored
    pass
```

## API Reference

### REST API

Base URL: `http://localhost:8000/v1`

#### Store Memory

```bash
POST /v1/memories
Content-Type: application/json

{
  "user_id": "agent_001",
  "image_url": "https://example.com/image.png",
  "content": "Description of the image",
  "extract_scene_graph": true
}
```

#### Query Memories

```bash
POST /v1/query/text
Content-Type: application/json

{
  "user_id": "agent_001",
  "query": "revenue dashboard",
  "limit": 10,
  "min_similarity": 0.3
}
```

#### Spatial Query

```bash
POST /v1/query/spatial
Content-Type: application/json

{
  "user_id": "agent_001",
  "constraints": [
    {"subject": "button", "relation": "inside", "object": "dialog"}
  ],
  "limit": 10
}
```

### GraphQL API

Endpoint: `http://localhost:8000/graphql`

```graphql
query SearchMemories {
  queryVisualMemories(input: {
    userId: "agent_001"
    text: "revenue dashboard"
    topK: 10
  }) {
    memory {
      id
      content
      imageUrls {
        thumbnail
        full
      }
      objects {
        label
        confidence
      }
    }
    similarity
  }
}
```

### gRPC API

```protobuf
service VisualMemoryService {
  rpc StoreMemory(StoreMemoryRequest) returns (StoreMemoryResponse);
  rpc QueryByText(QueryByTextRequest) returns (QueryResponse);
  rpc QuerySpatial(QuerySpatialRequest) returns (QueryResponse);
}
```

## Configuration

### Environment Variables

```bash
# API
BACKTRACK_API_URL=http://localhost:8000
BACKTRACK_API_KEY=your-api-key

# Database
BACKTRACK_DATABASE_URL=postgresql://user:pass@localhost:5432/backtrack
BACKTRACK_REDIS_URL=redis://localhost:6379

# Storage
BACKTRACK_MINIO_ENDPOINT=localhost:9000
BACKTRACK_MINIO_ACCESS_KEY=minioadmin
BACKTRACK_MINIO_SECRET_KEY=minioadmin

# Models
BACKTRACK_EMBEDDING_MODEL=google/siglip-so400m-patch14-384
BACKTRACK_SCENE_GRAPH_MODEL=scene-graph-benchmark/model-isgr
```

### Client Configuration

```python
from backtrack import BacktrackClient

client = BacktrackClient(
    api_url="https://api.backtrack.ai",
    api_key="your-api-key",
    timeout=30.0,
    max_retries=3,
    default_tenant_id="my-company"
)
```

## Best Practices

### 1. Use Appropriate Memory Types

- **Screenshots**: Store UI state for navigation
- **Documents**: Store PDFs and reports for reference
- **Videos**: Store recordings for temporal context

### 2. Leverage Scene Graphs

Scene graphs enable powerful spatial queries:

```python
# Find images with specific layouts
results = client.visual.spatial_query(
    constraints=[
        {"subject": "table", "relation": "contains", "object": "chart"},
        {"subject": "legend", "relation": "right_of", "object": "chart"}
    ]
)
```

### 3. Capture Attention Patterns

Attention maps improve retrieval relevance:

```python
# When your agent processes an image
attention = model.get_attention_weights(image)

# Store the attention pattern
client.attention.capture(
    memory_id=memory.id,
    model="gpt-4o",
    attention_weights=attention,
    task="identify clickable elements"
)
```

### 4. Use Multi-Tenancy

Isolate data between users/organizations:

```python
# Each tenant has isolated data
client_a = BacktrackClient(api_key="key-a", tenant_id="company-a")
client_b = BacktrackClient(api_key="key-b", tenant_id="company-b")
```

### 5. Implement Lifecycle Management

Set retention policies and enable forgetting:

```python
# Configure memory importance scoring
client.lifecycle.set_importance(
    memory_id="mem_123",
    importance=0.8  # High importance, retained longer
)

# Run decay to forget unimportant memories
client.lifecycle.run_decay(
    user_id="agent_001",
    decay_rate=0.1
)
```

## Troubleshooting

### Connection Issues

```python
# Check service health
import requests

response = requests.get("http://localhost:8000/health")
print(response.json())

# Check individual services
services = [8001, 8002, 8003, 8004, 8005, 8006, 8007]
for port in services:
    try:
        r = requests.get(f"http://localhost:{port}/health")
        print(f"Port {port}: {r.status_code}")
    except:
        print(f"Port {port}: UNAVAILABLE")
```

### Performance Optimization

1. **Batch Operations**: Use bulk APIs for multiple memories
2. **Async Client**: Use async methods for concurrent operations
3. **Caching**: Enable Redis caching for frequently accessed memories

## Next Steps

- [Full API Reference](./api-reference.md)
- [Architecture Overview](./architecture.md)
- [Enterprise Features](./enterprise.md)
- [Benchmark Results](./benchmarks.md)
