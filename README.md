<p align="center">
  <img src="logo/backtrack_logo_transparent.svg" alt="Backtrack Logo" width="200">
</p>

<h1 align="center">Backtrack</h1>

> **The World's First Enterprise Memory Layer for Vision Language AI Agents**

[![License](https://img.shields.io/badge/License-Apache%202.0-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.11+-blue.svg)](https://python.org)
[![Rust](https://img.shields.io/badge/Rust-1.75+-orange.svg)](https://rust-lang.org)

---

## Overview

Backtrack is a specialized memory infrastructure purpose-built for Vision Language AI agents. Unlike text-optimized solutions, Backtrack provides:

- **VLM-Native Architecture** - Scene graphs, spatial reasoning, cross-modal retrieval
- **Attention Heatmap Storage** - Remember where your VLM focused
- **Video Frame Memory** - Temporal linking across video content
- **Enterprise-Grade** - SOC 2 Type II, HIPAA, GDPR compliant

## Quick Start

```bash
# Python SDK
pip install backtrack

# TypeScript SDK
npm install @backtrack/sdk
```

### Python

```python
from backtrack import BacktrackClient, VisualContent

client = BacktrackClient(api_key="bt_...")

# Store visual memory with scene graph
memory = client.visual.store(
    user_id="user_123",
    visual_content=VisualContent.from_file("dashboard.png"),
    content="Analyzed Q3 revenue dashboard",
    extract_scene_graph=True
)

# Cross-modal query
results = client.visual.query(
    user_id="user_123",
    text="Find charts showing declining revenue",
    include_scene_graph=True
)
```

### TypeScript

```typescript
import { BacktrackClient } from '@backtrack/sdk';

const client = new BacktrackClient({ apiKey: 'bt_...' });

// Store visual memory
const memory = await client.visual.store({
  userId: 'user_123',
  imageBase64: base64Image,
  content: 'Q3 revenue dashboard',
  generateSceneGraph: true,
});

// Query with React hooks
import { useVisualMemory } from '@backtrack/sdk/react';

function App() {
  const { query, results, isLoading } = useVisualMemory({ userId: 'user_123' });
  // ...
}
```

## Agent Framework Integrations

### LangChain

```python
from langchain_backtrack import BacktrackVisualMemory, get_backtrack_tools

memory = BacktrackVisualMemory(api_key="bt_...", user_id="user_123")
tools = get_backtrack_tools(api_key="bt_...", user_id="user_123")

agent = create_react_agent(llm=llm, tools=tools, memory=memory)
```

### LlamaIndex

```python
from llama_index_backtrack import BacktrackRetriever

retriever = BacktrackRetriever(api_key="bt_...", user_id="user_123")
index = VectorStoreIndex.from_vector_store(BacktrackVectorStore(...))
```

### CrewAI

```python
from crewai_backtrack import BacktrackCrewMemory, backtrack_tools

memory = BacktrackCrewMemory(api_key="bt_...", crew_id="research")
tools = backtrack_tools(api_key="bt_...", user_id="user_123")
```

## Repository Structure

```
backtrack/
├── apps/                    # Microservices
│   ├── api-gateway/         # FastAPI API Gateway
│   ├── visual-ingestion/    # VLM-native ingestion
│   ├── scene-graph-service/ # Scene graph generation
│   ├── embedding-service/   # SigLIP 2 embeddings
│   ├── query-service/       # Cross-modal retrieval
│   ├── attention-service/   # Attention heatmap processing
│   ├── video-service/       # Video frame memory
│   └── lifecycle-manager/   # Memory decay & compliance
├── libs/                    # Shared libraries
│   ├── vlm-embeddings/      # SigLIP, CLIP integration
│   ├── scene-graph/         # Scene graph utilities
│   ├── spatial-reasoning/   # Spatial CoT reasoning
│   ├── cross-modal/         # Fusion algorithms
│   ├── storage/             # Database models
│   └── common/              # Auth, middleware
├── sdks/                    # Client SDKs
│   ├── python/              # pip install backtrack
│   │   └── integrations/    # LangChain, LlamaIndex, CrewAI
│   └── typescript/          # npm install @backtrack/sdk
├── infra/                   # Infrastructure as Code
│   ├── terraform/           # AWS/GCP modules
│   ├── kubernetes/          # K8s manifests
│   └── docker/              # Docker Compose
├── benchmarks/              # Performance benchmarks
└── tests/                   # E2E & integration tests
```

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                        Client SDKs                               │
│         Python │ TypeScript │ LangChain │ LlamaIndex │ CrewAI   │
└─────────────────────────────────────────────────────────────────┘
                                 │
                    ┌────────────▼────────────┐
                    │      API Gateway        │
                    │   (Auth, Rate Limit)    │
                    └────────────┬────────────┘
                                 │
        ┌───────────┬────────────┼────────────┬───────────┐
        ▼           ▼            ▼            ▼           ▼
   ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
   │ Visual  │ │ Query   │ │Embedding│ │ Video   │ │Attention│
   │Ingestion│ │ Service │ │ Service │ │ Service │ │ Service │
   └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘ └────┬────┘
        │           │            │            │           │
        └───────────┴────────────┼────────────┴───────────┘
                                 │
        ┌───────────┬────────────┼────────────┬───────────┐
        ▼           ▼            ▼            ▼           ▼
   ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐
   │PostgreSQL│ │  Neo4j  │ │  Redis  │ │  MinIO  │ │ Model   │
   │(pgvector)│ │(Graphs) │ │ (Cache) │ │ (Blobs) │ │ Cache   │
   └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘
```

## Key Features

| Feature | Description |
|---------|-------------|
| **SigLIP 2 Embeddings** | 1152-dim visual embeddings with localization |
| **Scene Graphs** | YOLO-World detection + spatial relationships |
| **Spatial Queries** | "Find chart left_of table" |
| **Attention Capture** | Store VLM attention patterns |
| **Video Memory** | Keyframe extraction & temporal graphs |
| **Memory Decay** | Ebbinghaus forgetting curves |
| **Multi-Tenant** | Isolated user/org data |
| **GDPR/CCPA** | Right to be forgotten |

## Documentation

- [Implementation Plan](docs/backtrack_implementation_plan.md)
- [Project Overview](docs/backtrack_project_overview.md)
- [API Reference](docs/api/) (coming soon)

## Development

### Prerequisites

- Python 3.11+
- Rust 1.75+
- Node.js 20+
- Docker with GPU support

### Setup

```bash
# Clone repository
git clone https://github.com/your-org/backtrack.git
cd backtrack

# Install development dependencies
make setup

# Start development environment
make dev
```

## License

Apache 2.0 - See [LICENSE](LICENSE) for details.

---

*Backtrack: Where Vision Meets Memory.*
