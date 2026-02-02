# Contributing to Backtrack

Thank you for your interest in contributing to Backtrack! This document provides guidelines and information for contributors.

## Table of Contents

- [Code of Conduct](#code-of-conduct)
- [Getting Started](#getting-started)
- [Development Setup](#development-setup)
- [Architecture Overview](#architecture-overview)
- [Making Changes](#making-changes)
- [Testing](#testing)
- [Pull Request Process](#pull-request-process)
- [Code Style](#code-style)

## Code of Conduct

We are committed to providing a welcoming and inclusive environment. Please read and follow our Code of Conduct.

## Getting Started

### Prerequisites

- **Python 3.11+** - For ML services and SDKs
- **Rust 1.75+** - For the vector engine
- **Node.js 20+** - For TypeScript SDK
- **Docker & Docker Compose** - For local development
- **kubectl** - For Kubernetes deployments

### Repository Structure

```
backtrack/
├── apps/                    # Microservices
│   ├── api-gateway/         # Main API entry point
│   ├── attention-service/   # Attention heatmap processing
│   ├── embedding-service/   # VLM embedding generation
│   ├── lifecycle-manager/   # Memory lifecycle management
│   ├── query-service/       # Query processing & retrieval
│   ├── scene-graph-service/ # Scene graph generation
│   ├── video-service/       # Video processing
│   └── visual-ingestion/    # Visual data ingestion
├── libs/                    # Shared libraries
│   ├── common/              # Common utilities
│   ├── cross-modal/         # Cross-modal embeddings
│   ├── scene-graph/         # Scene graph library
│   ├── spatial-reasoning/   # Spatial reasoning engine
│   ├── storage/             # Database abstractions
│   ├── vector-engine/       # Rust vector search engine
│   └── vlm-embeddings/      # VLM embedding pipeline
├── sdks/                    # Client SDKs
│   ├── python/              # Python SDK
│   └── typescript/          # TypeScript SDK
├── cli/                     # Command-line interface
├── infra/                   # Infrastructure
│   ├── docker/              # Docker configurations
│   ├── helm/                # Helm charts
│   ├── kubernetes/          # K8s manifests
│   └── terraform/           # Terraform modules
├── proto/                   # gRPC protocol definitions
├── api/                     # API specifications
│   ├── graphql/             # GraphQL schema
│   └── openapi/             # OpenAPI specification
├── tests/                   # Test suites
├── benchmarks/              # Performance benchmarks
└── docs/                    # Documentation
```

## Development Setup

### Quick Start

```bash
# Clone the repository
git clone https://github.com/backtrack-ai/backtrack.git
cd backtrack

# Start development environment
make dev-up

# Run tests
make test

# Build all services
make build
```

### Manual Setup

#### Python Services

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install development dependencies
pip install -e ".[dev]"

# Install service dependencies
pip install -e apps/api-gateway
pip install -e apps/embedding-service
# ... etc
```

#### Rust Components

```bash
# Build vector engine
cd libs/vector-engine
cargo build --release

# Run tests
cargo test
```

#### TypeScript SDK

```bash
cd sdks/typescript
npm install
npm run build
npm test
```

### Environment Variables

Create a `.env` file in the root directory:

```bash
# Database
DATABASE_URL=postgresql://backtrack:backtrack@localhost:5432/backtrack

# Redis
REDIS_URL=redis://localhost:6379

# Neo4j
NEO4J_URI=bolt://localhost:7687
NEO4J_USER=neo4j
NEO4J_PASSWORD=backtrack

# S3/MinIO
S3_ENDPOINT=http://localhost:9000
S3_BUCKET=backtrack
AWS_ACCESS_KEY_ID=minioadmin
AWS_SECRET_ACCESS_KEY=minioadmin

# Models
MODEL_CACHE_DIR=/tmp/backtrack/models
SIGLIP_MODEL=google/siglip-so400m-patch14-384
```

## Architecture Overview

### Core Components

1. **API Gateway** - FastAPI-based entry point handling REST/GraphQL
2. **Embedding Service** - Generates VLM embeddings using SigLIP 2
3. **Vector Engine** - High-performance Rust vector search
4. **Scene Graph Service** - Builds semantic scene graphs
5. **Query Service** - Processes queries with spatial reasoning
6. **Video Service** - Handles video ingestion and frame extraction

### Data Flow

```
Image/Video → Ingestion → Embedding → Vector Storage
                ↓
           Scene Graph → Neo4j
                ↓
Query → Embedding → Vector Search → Reranking → Results
```

### Key Technologies

| Component | Technology |
|-----------|------------|
| VLM Embeddings | SigLIP 2 (1152-dim) |
| Object Detection | YOLO-World / Grounding DINO |
| Vector Search | Custom HNSW (Rust) |
| Graph Storage | Neo4j |
| Cache | Redis |
| Object Storage | S3-compatible |
| API | FastAPI + gRPC |

## Making Changes

### Branch Naming

- `feature/` - New features
- `fix/` - Bug fixes
- `docs/` - Documentation changes
- `refactor/` - Code refactoring
- `perf/` - Performance improvements
- `test/` - Test additions/changes

### Commit Messages

Follow [Conventional Commits](https://www.conventionalcommits.org/):

```
<type>(<scope>): <description>

[optional body]

[optional footer]
```

Types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `chore`

Examples:
```
feat(embedding): add SigLIP 2 support for 1152-dim embeddings
fix(query): handle empty results in spatial reasoning
perf(vector-engine): optimize HNSW search with SIMD
docs(sdk): add Python SDK usage examples
```

## Testing

### Test Categories

1. **Unit Tests** - Test individual functions/classes
2. **Integration Tests** - Test service interactions
3. **E2E Tests** - Test complete workflows

### Running Tests

```bash
# All tests
make test

# Unit tests only
make test-unit

# Integration tests
make test-integration

# E2E tests (requires running services)
make test-e2e

# With coverage
make test-coverage
```

### Writing Tests

```python
# Unit test example
def test_embedding_dimension():
    """Test that embeddings have correct dimension."""
    embedder = SigLIPEmbedder()
    image = create_test_image()
    
    embedding = embedder.embed(image)
    
    assert len(embedding) == 1152

# Integration test example
@pytest.mark.integration
async def test_store_and_retrieve():
    """Test memory storage and retrieval."""
    async with BacktrackClient() as client:
        memory_id = await client.store(image_data, description="test")
        memory = await client.get(memory_id)
        
        assert memory is not None
        assert memory.description == "test"
```

### Performance Tests

```bash
# Run benchmarks
make benchmark

# Specific benchmark
cd benchmarks
python run_benchmark.py --test embedding --iterations 1000
```

### Quality Gates

All PRs must pass:
- [ ] Unit tests (>90% coverage)
- [ ] Integration tests
- [ ] Linting (ruff, clippy)
- [ ] Type checking (mypy, TypeScript)
- [ ] VLM quality metrics (if applicable):
  - Scene Graph F1 ≥ 85%
  - Cross-Modal Recall@10 ≥ 90%
  - Spatial Reasoning Accuracy ≥ 88%

## Pull Request Process

1. **Create a branch** from `main`
2. **Make changes** following coding standards
3. **Write tests** for new functionality
4. **Update documentation** if needed
5. **Run all tests** locally
6. **Submit PR** with clear description
7. **Address review feedback**
8. **Squash and merge** when approved

### PR Template

```markdown
## Description
Brief description of changes

## Type of Change
- [ ] Bug fix
- [ ] New feature
- [ ] Breaking change
- [ ] Documentation update

## Testing
- [ ] Unit tests added/updated
- [ ] Integration tests added/updated
- [ ] Manual testing performed

## Checklist
- [ ] Code follows style guidelines
- [ ] Self-review completed
- [ ] Documentation updated
- [ ] No new warnings
```

## Code Style

### Python

- Follow PEP 8
- Use type hints
- Maximum line length: 100
- Use `ruff` for linting

```python
from typing import Optional
from dataclasses import dataclass

@dataclass
class Memory:
    """A visual memory with embedding."""
    
    id: str
    embedding: list[float]
    description: Optional[str] = None
    
    def similarity(self, other: "Memory") -> float:
        """Compute cosine similarity with another memory."""
        ...
```

### Rust

- Follow Rust API guidelines
- Use `clippy` for linting
- Document public APIs

```rust
/// A vector collection with HNSW index.
pub struct Collection {
    name: String,
    dimension: usize,
    index: HnswIndex,
}

impl Collection {
    /// Create a new collection.
    ///
    /// # Arguments
    /// * `name` - Collection name
    /// * `dimension` - Vector dimension
    ///
    /// # Example
    /// ```
    /// let collection = Collection::new("memories", 1152);
    /// ```
    pub fn new(name: &str, dimension: usize) -> Self {
        ...
    }
}
```

### TypeScript

- Use TypeScript strict mode
- Use ESLint + Prettier
- Document exported functions

```typescript
/**
 * Store a visual memory.
 * 
 * @param image - Image data as Uint8Array or Buffer
 * @param options - Storage options
 * @returns The created memory ID
 */
export async function storeMemory(
  image: Uint8Array | Buffer,
  options?: StoreOptions
): Promise<string> {
  ...
}
```

## Performance Considerations

When making changes, consider:

1. **Latency** - Query P99 must stay under 100ms
2. **Memory** - Avoid unnecessary allocations
3. **GPU Utilization** - Batch operations when possible
4. **Concurrency** - Use async I/O appropriately

## Getting Help

- **Discord** - [Join our community](https://discord.gg/backtrack)
- **GitHub Issues** - For bugs and feature requests
- **Discussions** - For questions and ideas

## License

By contributing to Backtrack, you agree that your contributions will be licensed under the Apache 2.0 License.
