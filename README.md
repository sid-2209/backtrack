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

## Repository Structure

```
backtrack/
├── apps/                    # Microservices
│   ├── api-gateway/         # Kong/API Gateway
│   ├── visual-ingestion/    # VLM-native ingestion
│   ├── scene-graph-service/ # Scene graph generation (ISGR)
│   ├── embedding-service/   # Multimodal embeddings
│   ├── query-service/       # Cross-modal retrieval
│   ├── attention-service/   # Attention heatmap processing
│   ├── video-service/       # Video frame memory
│   └── lifecycle-manager/   # Memory consolidation
├── libs/                    # Shared libraries
│   ├── vlm-embeddings/      # SigLIP, CLIP integration
│   ├── scene-graph/         # Scene graph utilities
│   ├── spatial-reasoning/   # Spatial CoT
│   ├── cross-modal/         # Fusion algorithms
│   └── common/              # Shared utilities
├── sdks/                    # Client SDKs
│   ├── python/              # pip install backtrack
│   └── typescript/          # npm install @backtrack/sdk
├── models/                  # ML models
├── infra/                   # Infrastructure as Code
│   ├── terraform/
│   └── kubernetes/
├── benchmarks/              # VLM memory benchmarks
└── tests/                   # Test suites
```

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
