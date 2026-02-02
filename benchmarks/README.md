# Backtrack Benchmarks

Performance benchmarks for the Backtrack VLM Memory system.

## Running Benchmarks

### Quick Start

```bash
# Run all benchmarks
python benchmark_runner.py

# With custom settings
python benchmark_runner.py --url http://api.backtrack.dev --iterations 100

# Save results to file
python benchmark_runner.py --output results.json
```

### Benchmark Suite

1. **Embedding Generation** - Raw embedding latency without storage
2. **Visual Store** - End-to-end memory storage with/without scene graph
3. **Visual Query** - Vector similarity search latency
4. **Spatial Query** - Scene graph spatial query performance
5. **Concurrent Operations** - Multi-request throughput

## Metrics

- **Latency** - P50, P95, P99 in milliseconds
- **Throughput** - Operations per second
- **Error Rate** - Failed requests percentage

## Target Performance

| Operation | Target P50 | Target P95 | Target Throughput |
|-----------|-----------|-----------|-------------------|
| Embedding Generation | <100ms | <200ms | 10+ ops/sec |
| Visual Store | <200ms | <500ms | 5+ ops/sec |
| Visual Query | <50ms | <100ms | 50+ ops/sec |
| Spatial Query | <100ms | <200ms | 20+ ops/sec |

## Results

Results are saved in JSON format:

```json
{
  "name": "Visual Query (top-10)",
  "iterations": 100,
  "mean_latency_ms": 45.2,
  "p50_latency_ms": 42.1,
  "p95_latency_ms": 78.5,
  "p99_latency_ms": 95.2,
  "throughput": 22.1,
  "errors": 0
}
```

## CI Integration

Benchmarks run in CI on every release:

```yaml
benchmark:
  runs-on: ubuntu-latest
  steps:
    - uses: actions/checkout@v4
    - run: python benchmarks/benchmark_runner.py --output results.json
    - uses: benchmark-action/github-action-benchmark@v1
```
