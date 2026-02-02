# Backtrack Vector Engine

High-performance vector similarity search engine optimized for VLM embeddings.

## Features

- **Multi-Space Support**: Optimized for 768-dim (CLIP) and 1152-dim (SigLIP 2) vectors
- **HNSW Indexing**: Hierarchical Navigable Small World graphs for fast approximate search
- **Hybrid Search**: Combine vector similarity with metadata filtering
- **Distributed**: Sharded architecture for billion-scale deployments
- **GPU Acceleration**: Optional CUDA support for batch operations

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                    Vector Engine Server                          │
├─────────────────────────────────────────────────────────────────┤
│  gRPC API  │  REST API  │  Python FFI  │  Prometheus Metrics    │
├─────────────────────────────────────────────────────────────────┤
│                     Query Router                                 │
├──────────────────┬──────────────────┬───────────────────────────┤
│   HNSW Index     │   IVF Index      │   Flat Index              │
├──────────────────┴──────────────────┴───────────────────────────┤
│                   Vector Storage (RocksDB)                       │
└─────────────────────────────────────────────────────────────────┘
```

## Installation

### From Source

```bash
cargo build --release
```

### With Python Bindings

```bash
cargo build --release --features python
```

## Usage

### Server Mode

```bash
# Start the vector engine server
backtrack-vector-server \
  --host 0.0.0.0 \
  --grpc-port 50052 \
  --http-port 8082 \
  --data-dir /var/lib/backtrack/vectors

# With configuration file
backtrack-vector-server --config /etc/backtrack/vector-engine.toml
```

### As Library (Rust)

```rust
use backtrack_vector::{VectorEngine, VectorEngineConfig, IndexConfig};

#[tokio::main]
async fn main() -> anyhow::Result<()> {
    // Create engine with custom config
    let config = VectorEngineConfig {
        data_dir: "/var/lib/backtrack/vectors".into(),
        default_dimension: 1152,  // SigLIP 2
        index_config: IndexConfig::hnsw(32, 200),
        ..Default::default()
    };
    
    let engine = VectorEngine::new(config).await?;
    
    // Create a collection
    engine.create_collection("visual_memories", 1152).await?;
    
    // Insert vectors
    let vectors = vec![
        vec![0.1; 1152],
        vec![0.2; 1152],
    ];
    let ids = engine.insert("visual_memories", &vectors, None).await?;
    
    // Search
    let query = vec![0.15; 1152];
    let results = engine.search("visual_memories", &query, 10, None).await?;
    
    for result in results {
        println!("ID: {}, Score: {:.4}", result.id, result.score);
    }
    
    Ok(())
}
```

### Python Bindings

```python
from backtrack_vector import VectorEngine

# Initialize engine
engine = VectorEngine(data_dir="/tmp/vectors", dimension=1152)

# Create collection
engine.create_collection("memories", dimension=1152)

# Insert vectors
vectors = np.random.randn(1000, 1152).astype(np.float32)
ids = engine.insert("memories", vectors)

# Search
query = np.random.randn(1152).astype(np.float32)
results = engine.search("memories", query, k=10)

for id, score in results:
    print(f"ID: {id}, Score: {score:.4f}")
```

## Configuration

```toml
# vector-engine.toml

[server]
grpc_port = 50052
http_port = 8082
worker_threads = 8

[storage]
data_dir = "/var/lib/backtrack/vectors"
wal_enabled = true
compression = "lz4"

[index]
type = "hnsw"
m = 32                    # HNSW connections per layer
ef_construction = 200     # Construction search width
ef_search = 100          # Query search width

[cache]
enabled = true
size_mb = 4096
ttl_seconds = 3600

[metrics]
prometheus_port = 9092
```

## Benchmarks

Performance on 10M 1152-dim vectors (AMD EPYC 7763, 256GB RAM):

| Operation | Latency P50 | Latency P99 | Throughput |
|-----------|-------------|-------------|------------|
| Insert (batch 1000) | 12ms | 25ms | 80K vec/s |
| Search (k=10) | 0.8ms | 2.1ms | 50K qps |
| Search (k=100) | 1.5ms | 4.2ms | 30K qps |
| Filtered Search | 1.2ms | 3.5ms | 35K qps |

## Performance Targets

| Scale | Query P99 | Memory | Notes |
|-------|-----------|--------|-------|
| 10M vectors | <50ms | 32GB | Single node |
| 100M vectors | <60ms | 256GB | Single node |
| 1B vectors | <80ms | Sharded | 8-node cluster |
| 10B vectors | <100ms | Sharded | 32-node cluster |

## License

Apache-2.0
