# Backtrack Training

Custom VLM model training and fine-tuning service for domain-specific visual memory applications.

## Features

- **LoRA Fine-tuning**: Memory-efficient fine-tuning with Low-Rank Adaptation
- **QLoRA Support**: 4-bit quantized training for consumer GPUs
- **Multiple Architectures**: CLIP, SigLIP, BLIP-2, LLaVA support
- **Model Registry**: Version control and management for trained models
- **Training Jobs**: Async job management with progress tracking
- **Data Augmentation**: Built-in augmentation pipeline

## Installation

```bash
# Basic installation
uv add backtrack-training

# Full installation with PyTorch and training dependencies
uv add "backtrack-training[full]"
```

## Quick Start

### Simple Training

```python
from backtrack_training import train_custom_model, ModelArchitecture, FineTuningMethod

# Train a custom model
model = await train_custom_model(
    dataset_path="./my_data",
    base_model=ModelArchitecture.SIGLIP_SO400M,
    method=FineTuningMethod.LORA,
    epochs=10,
    batch_size=32,
)

print(f"Model saved to: {model.weights_path}")
```

### Advanced Training Pipeline

```python
from backtrack_training import (
    TrainingService,
    TrainingConfig,
    TrainingExample,
    ModelArchitecture,
    FineTuningMethod,
)

# Create service
service = TrainingService(
    storage_path="./training_data",
    registry_path="./model_registry",
)

# Create dataset
examples = [
    TrainingExample(
        image_path="./images/001.jpg",
        caption="A red car parked in front of a house",
        objects=[
            {"label": "car", "bbox": [100, 100, 300, 200], "confidence": 0.95},
            {"label": "house", "bbox": [50, 50, 400, 300], "confidence": 0.92},
        ],
    ),
    # ... more examples
]

dataset_id = await service.create_dataset(
    name="custom_vehicles",
    description="Vehicle detection dataset",
    examples=examples,
)

# Configure training
config = TrainingConfig(
    base_model=ModelArchitecture.SIGLIP_SO400M,
    method=FineTuningMethod.QLORA,
    
    # Hyperparameters
    learning_rate=1e-4,
    batch_size=16,
    epochs=20,
    
    # LoRA settings
    lora_rank=32,
    lora_alpha=64,
    lora_dropout=0.05,
    
    # QLoRA settings
    quantization_bits=4,
    double_quantization=True,
    
    # Hardware
    mixed_precision="bf16",
    gradient_checkpointing=True,
)

# Create and start job
job_id = await service.create_job(
    name="vehicle_detector_v1",
    dataset_id=dataset_id,
    config=config,
)

await service.start_job(job_id)

# Monitor progress
while True:
    job = service.get_job(job_id)
    print(f"Status: {job.status.value}, Progress: {job.progress:.1%}")
    
    if job.status.value in ["completed", "failed", "cancelled"]:
        break
    
    await asyncio.sleep(5)

# Get trained model
if job.trained_model:
    print(f"Model ID: {job.trained_model.model_id}")
    print(f"Weights: {job.trained_model.weights_path}")
```

## Training Configuration

### Base Models

| Model | Description | Parameters | VRAM |
|-------|-------------|------------|------|
| `clip-vit-b32` | CLIP ViT-B/32 | 151M | 8GB |
| `clip-vit-l14` | CLIP ViT-L/14 | 428M | 16GB |
| `siglip-so400m` | SigLIP SO400M | 400M | 12GB |
| `siglip-large` | SigLIP Large | 652M | 16GB |
| `blip2-opt` | BLIP-2 with OPT | 3.7B | 24GB |
| `llava-next` | LLaVA-NeXT | 7B+ | 24GB+ |

### Fine-tuning Methods

| Method | Memory | Speed | Quality |
|--------|--------|-------|---------|
| `full` | High | Slow | Best |
| `lora` | Low | Fast | Good |
| `qlora` | Very Low | Medium | Good |
| `adapter` | Low | Fast | Good |
| `prefix` | Very Low | Fast | Medium |
| `prompt` | Very Low | Fast | Medium |

### LoRA Parameters

```python
config = TrainingConfig(
    lora_rank=16,        # Rank of LoRA matrices (8-64)
    lora_alpha=32,       # Scaling factor (usually 2x rank)
    lora_dropout=0.05,   # Dropout for regularization
    lora_target_modules=["q_proj", "v_proj"],  # Modules to adapt
)
```

## Model Registry

```python
# List models
models = service.registry.list_models()

# Get specific model
model = service.registry.get("vehicle_detector", version="1.0.0")

# Get latest version
latest = service.registry.get("vehicle_detector")

# Export for deployment
path = await service.export_model(
    model_name="vehicle_detector",
    version="1.0.0",
    format="safetensors",
    output_path="./exports/vehicle_detector.safetensors",
)
```

## Training Data Format

### Directory Structure

```
dataset/
├── images/
│   ├── 001.jpg
│   ├── 002.jpg
│   └── ...
├── annotations.json
└── metadata.json
```

### Annotations Format

```json
{
  "images": [
    {
      "id": "001",
      "path": "images/001.jpg",
      "caption": "A red car parked in front of a house",
      "objects": [
        {
          "label": "car",
          "bbox": [100, 100, 300, 200],
          "confidence": 1.0
        }
      ],
      "scene_graph": {
        "nodes": [...],
        "edges": [...]
      }
    }
  ]
}
```

## Hardware Requirements

### Minimum (QLoRA)
- 8GB VRAM GPU
- 16GB RAM
- 50GB disk space

### Recommended (LoRA)
- 24GB VRAM GPU (RTX 3090/4090, A10G)
- 32GB RAM
- 100GB SSD

### Production (Full Fine-tuning)
- 80GB VRAM GPU (A100/H100)
- 128GB RAM
- 500GB NVMe SSD

## Integration with Backtrack

```python
from backtrack import BacktrackClient
from backtrack_training import TrainingService

# Train custom model
service = TrainingService()
# ... training code ...

# Use with Backtrack
client = BacktrackClient(
    custom_model_path=trained_model.weights_path
)

# Queries now use your custom model
results = await client.query("Find vehicles in parking lot")
```

## License

MIT License - See LICENSE file for details
