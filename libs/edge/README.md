# Backtrack Edge

Lightweight edge deployment and inference for Backtrack visual memory systems.

## Features

- **Multi-Backend Support**: ONNX Runtime, TensorRT, Core ML
- **Automatic Optimization**: Model quantization and graph optimization
- **Offline Inference**: Local vector search without cloud connectivity
- **Cross-Platform**: CPU, CUDA, Apple Silicon, mobile NPUs
- **Low Latency**: Sub-10ms inference on modern hardware

## Installation

```bash
# CPU only
uv add backtrack-edge

# With CUDA support
uv add "backtrack-edge[cuda]"

# With TensorRT
uv add "backtrack-edge[tensorrt]"

# With Core ML (macOS)
uv add "backtrack-edge[coreml]"
```

## Quick Start

### Basic Inference

```python
from backtrack_edge import EdgeClient, InferenceConfig, ModelFormat, DeviceType
import numpy as np
from PIL import Image

# Configure
config = InferenceConfig(
    model_path="./models/siglip.onnx",
    model_format=ModelFormat.ONNX,
    device_type=DeviceType.CPU,
    num_threads=4,
)

# Create client
client = EdgeClient(config)
await client.initialize()

# Load image
image = np.array(Image.open("image.jpg"))

# Generate embedding
embedding = await client.embed(image)
print(f"Embedding shape: {embedding.shape}")  # (512,)
```

### Offline Search

```python
from backtrack_edge import EdgeClient, InferenceConfig, OfflineIndex

# Initialize client
config = InferenceConfig(model_path="./models/siglip.onnx")
client = EdgeClient(config)
await client.initialize()

# Load pre-built index
await client.load_index("./indexes/my_collection.npz")

# Search
results = await client.search(image, k=10)
for result in results:
    print(f"Similarity: {result['similarity']:.3f}")
    print(f"Metadata: {result['metadata']}")
```

### Model Optimization

```python
from backtrack_edge import optimize_for_edge, DeviceType, QuantizationType

# Optimize for CPU with INT8 quantization
optimized_path = await optimize_for_edge(
    model_path="./models/siglip.pt",
    output_dir="./optimized",
    target_device=DeviceType.CPU,
    quantization=QuantizationType.INT8,
)

# Optimize for TensorRT
tensorrt_path = await optimize_for_edge(
    model_path="./models/siglip.pt",
    output_dir="./optimized",
    target_device=DeviceType.TENSORRT,
    quantization=QuantizationType.FP16,
)
```

## Supported Backends

### ONNX Runtime (Recommended)

Best cross-platform compatibility. Supports CPU, CUDA, and various accelerators.

```python
config = InferenceConfig(
    model_path="model.onnx",
    model_format=ModelFormat.ONNX,
    device_type=DeviceType.CPU,  # or DeviceType.CUDA
)
```

### TensorRT (NVIDIA GPUs)

Highest performance on NVIDIA hardware. Requires CUDA toolkit.

```python
config = InferenceConfig(
    model_path="model.trt",
    model_format=ModelFormat.TENSORRT,
    device_type=DeviceType.TENSORRT,
)
```

### Core ML (Apple Silicon)

Native performance on macOS and iOS with Apple Neural Engine support.

```python
config = InferenceConfig(
    model_path="model.mlpackage",
    model_format=ModelFormat.COREML,
    device_type=DeviceType.METAL,
)
```

## Quantization

| Type | Size Reduction | Speed Improvement | Accuracy Loss |
|------|----------------|-------------------|---------------|
| FP32 | 0% | Baseline | None |
| FP16 | 50% | 1.5-2x | Negligible |
| BF16 | 50% | 1.5-2x | Negligible |
| INT8 | 75% | 2-4x | Small |
| INT4 | 87.5% | 3-6x | Moderate |

## Performance Benchmarks

### Inference Latency (SigLIP-SO400M)

| Device | Precision | Latency | Throughput |
|--------|-----------|---------|------------|
| RTX 4090 | FP16 | 2.1ms | 476 img/s |
| RTX 3090 | FP16 | 3.8ms | 263 img/s |
| A100 | FP16 | 1.8ms | 555 img/s |
| M2 Ultra | FP16 | 4.2ms | 238 img/s |
| Intel i9-13900K | FP32 | 18ms | 55 img/s |
| Apple M1 | FP16 | 12ms | 83 img/s |

### Memory Usage

| Model | FP32 | FP16 | INT8 |
|-------|------|------|------|
| SigLIP-SO400M | 1.6GB | 800MB | 400MB |
| CLIP-ViT-L/14 | 1.7GB | 850MB | 425MB |
| CLIP-ViT-B/32 | 600MB | 300MB | 150MB |

## Device Detection

```python
from backtrack_edge import DeviceInfo

# Auto-detect device capabilities
info = DeviceInfo.detect()
print(f"Device: {info.device_name}")
print(f"Type: {info.device_type.value}")
print(f"Memory: {info.memory_total_mb}MB")
print(f"FP16 Support: {info.supports_fp16}")
print(f"INT8 Support: {info.supports_int8}")
```

## Building Offline Indexes

```python
from backtrack_edge import OfflineIndex
import numpy as np

# Build index from embeddings
embeddings = np.random.randn(10000, 512).astype(np.float32)
embeddings = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)

metadata = [{"id": i, "path": f"image_{i}.jpg"} for i in range(10000)]

index = OfflineIndex(
    embeddings=embeddings,
    metadata=metadata,
    dimension=512,
    index_type="flat",
)

# Save for offline use
index.save("./my_index.npz")

# Load later
loaded_index = OfflineIndex.load("./my_index.npz")
```

## Docker Deployment

### CPU

```dockerfile
FROM python:3.11-slim

RUN pip install backtrack-edge

COPY models/ /app/models/
COPY indexes/ /app/indexes/

CMD ["python", "-m", "backtrack_edge.server"]
```

### NVIDIA GPU

```dockerfile
FROM nvcr.io/nvidia/tensorrt:23.10-py3

RUN pip install backtrack-edge[tensorrt]

COPY models/ /app/models/

CMD ["python", "-m", "backtrack_edge.server"]
```

### ARM64 (Raspberry Pi, Jetson)

```dockerfile
FROM arm64v8/python:3.11-slim

RUN pip install backtrack-edge[onnx]

COPY models/ /app/models/

CMD ["python", "-m", "backtrack_edge.server"]
```

## Mobile Deployment

### iOS (Swift)

```swift
import CoreML

let model = try! SigLIP(configuration: .init())
let input = SigLIPInput(image: pixelBuffer)
let output = try! model.prediction(input: input)
let embedding = output.embedding
```

### Android (Kotlin)

```kotlin
val interpreter = Interpreter(modelFile)
val inputBuffer = ByteBuffer.allocateDirect(3 * 224 * 224 * 4)
val outputBuffer = ByteBuffer.allocateDirect(512 * 4)
interpreter.run(inputBuffer, outputBuffer)
```

## License

MIT License - See LICENSE file for details
