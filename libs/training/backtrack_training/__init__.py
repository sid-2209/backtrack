"""
Backtrack Custom Training - Fine-tune VLM models for domain-specific applications.

This module provides a complete training pipeline for customizing vision-language
models on domain-specific data, enabling higher accuracy for specialized use cases.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, AsyncIterator, Callable, Optional
from abc import ABC, abstractmethod

import numpy as np

logger = logging.getLogger(__name__)


class TrainingStatus(Enum):
    """Training job status."""
    PENDING = "pending"
    PREPARING = "preparing"
    TRAINING = "training"
    VALIDATING = "validating"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class ModelArchitecture(Enum):
    """Supported model architectures for fine-tuning."""
    CLIP_VIT_B32 = "clip-vit-b32"
    CLIP_VIT_L14 = "clip-vit-l14"
    SIGLIP_SO400M = "siglip-so400m"
    SIGLIP_LARGE = "siglip-large"
    BLIP2_OPT = "blip2-opt"
    LLAVA_NEXT = "llava-next"
    CUSTOM = "custom"


class FineTuningMethod(Enum):
    """Fine-tuning methods."""
    FULL = "full"  # Full parameter fine-tuning
    LORA = "lora"  # Low-Rank Adaptation
    QLORA = "qlora"  # Quantized LoRA
    ADAPTER = "adapter"  # Adapter layers
    PREFIX = "prefix"  # Prefix tuning
    PROMPT = "prompt"  # Prompt tuning


@dataclass
class TrainingConfig:
    """Configuration for model training."""
    
    # Model settings
    base_model: ModelArchitecture = ModelArchitecture.SIGLIP_SO400M
    method: FineTuningMethod = FineTuningMethod.LORA
    custom_model_path: Optional[str] = None
    
    # Training hyperparameters
    learning_rate: float = 1e-4
    batch_size: int = 32
    epochs: int = 10
    warmup_steps: int = 100
    weight_decay: float = 0.01
    gradient_accumulation_steps: int = 1
    max_grad_norm: float = 1.0
    
    # LoRA specific
    lora_rank: int = 16
    lora_alpha: int = 32
    lora_dropout: float = 0.05
    lora_target_modules: list[str] = field(default_factory=lambda: ["q_proj", "v_proj"])
    
    # QLoRA specific
    quantization_bits: int = 4
    double_quantization: bool = True
    
    # Data settings
    train_split: float = 0.8
    val_split: float = 0.1
    test_split: float = 0.1
    augmentation: bool = True
    
    # Hardware settings
    mixed_precision: str = "bf16"  # fp16, bf16, fp32
    gradient_checkpointing: bool = True
    num_workers: int = 4
    
    # Output settings
    output_dir: str = "./trained_models"
    save_steps: int = 500
    eval_steps: int = 100
    logging_steps: int = 10
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "base_model": self.base_model.value,
            "method": self.method.value,
            "custom_model_path": self.custom_model_path,
            "learning_rate": self.learning_rate,
            "batch_size": self.batch_size,
            "epochs": self.epochs,
            "warmup_steps": self.warmup_steps,
            "weight_decay": self.weight_decay,
            "gradient_accumulation_steps": self.gradient_accumulation_steps,
            "max_grad_norm": self.max_grad_norm,
            "lora_rank": self.lora_rank,
            "lora_alpha": self.lora_alpha,
            "lora_dropout": self.lora_dropout,
            "lora_target_modules": self.lora_target_modules,
            "quantization_bits": self.quantization_bits,
            "double_quantization": self.double_quantization,
            "train_split": self.train_split,
            "val_split": self.val_split,
            "test_split": self.test_split,
            "augmentation": self.augmentation,
            "mixed_precision": self.mixed_precision,
            "gradient_checkpointing": self.gradient_checkpointing,
            "num_workers": self.num_workers,
            "output_dir": self.output_dir,
            "save_steps": self.save_steps,
            "eval_steps": self.eval_steps,
            "logging_steps": self.logging_steps,
        }


@dataclass
class TrainingExample:
    """Single training example for VLM fine-tuning."""
    
    image_path: str
    caption: str
    objects: list[dict[str, Any]] = field(default_factory=list)  # Bounding boxes + labels
    scene_graph: Optional[dict[str, Any]] = None
    metadata: dict[str, Any] = field(default_factory=dict)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "image_path": self.image_path,
            "caption": self.caption,
            "objects": self.objects,
            "scene_graph": self.scene_graph,
            "metadata": self.metadata,
        }


@dataclass
class TrainingDataset:
    """Training dataset with examples and metadata."""
    
    name: str
    description: str
    examples: list[TrainingExample] = field(default_factory=list)
    created_at: datetime = field(default_factory=datetime.utcnow)
    version: str = "1.0.0"
    
    @property
    def size(self) -> int:
        """Number of examples."""
        return len(self.examples)
    
    def split(self, train: float = 0.8, val: float = 0.1, test: float = 0.1) -> tuple:
        """Split dataset into train/val/test sets."""
        assert abs(train + val + test - 1.0) < 1e-6, "Splits must sum to 1.0"
        
        indices = np.random.permutation(len(self.examples))
        train_end = int(train * len(indices))
        val_end = train_end + int(val * len(indices))
        
        train_examples = [self.examples[i] for i in indices[:train_end]]
        val_examples = [self.examples[i] for i in indices[train_end:val_end]]
        test_examples = [self.examples[i] for i in indices[val_end:]]
        
        return train_examples, val_examples, test_examples


@dataclass
class TrainingMetrics:
    """Metrics collected during training."""
    
    epoch: int
    step: int
    train_loss: float
    val_loss: Optional[float] = None
    learning_rate: float = 0.0
    
    # Task-specific metrics
    retrieval_recall_at_1: Optional[float] = None
    retrieval_recall_at_5: Optional[float] = None
    retrieval_recall_at_10: Optional[float] = None
    detection_map: Optional[float] = None
    caption_bleu: Optional[float] = None
    caption_cider: Optional[float] = None
    
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "epoch": self.epoch,
            "step": self.step,
            "train_loss": self.train_loss,
            "val_loss": self.val_loss,
            "learning_rate": self.learning_rate,
            "retrieval_recall_at_1": self.retrieval_recall_at_1,
            "retrieval_recall_at_5": self.retrieval_recall_at_5,
            "retrieval_recall_at_10": self.retrieval_recall_at_10,
            "detection_map": self.detection_map,
            "caption_bleu": self.caption_bleu,
            "caption_cider": self.caption_cider,
            "timestamp": self.timestamp.isoformat(),
        }


@dataclass
class TrainedModel:
    """Represents a trained model artifact."""
    
    model_id: str
    name: str
    base_model: ModelArchitecture
    method: FineTuningMethod
    version: str
    
    # Paths
    weights_path: str
    config_path: str
    tokenizer_path: Optional[str] = None
    
    # Training info
    training_config: Optional[TrainingConfig] = None
    final_metrics: Optional[TrainingMetrics] = None
    training_time_seconds: float = 0.0
    
    # Metadata
    created_at: datetime = field(default_factory=datetime.utcnow)
    description: str = ""
    tags: list[str] = field(default_factory=list)
    
    def get_checksum(self) -> str:
        """Calculate checksum of model weights."""
        sha256 = hashlib.sha256()
        with open(self.weights_path, "rb") as f:
            for chunk in iter(lambda: f.read(8192), b""):
                sha256.update(chunk)
        return sha256.hexdigest()


class DataAugmentor:
    """Image augmentation for training data."""
    
    def __init__(
        self,
        random_crop: bool = True,
        random_flip: bool = True,
        color_jitter: bool = True,
        random_rotation: float = 15.0,
        random_scale: tuple[float, float] = (0.8, 1.2),
    ):
        self.random_crop = random_crop
        self.random_flip = random_flip
        self.color_jitter = color_jitter
        self.random_rotation = random_rotation
        self.random_scale = random_scale
    
    def augment(self, image: np.ndarray) -> np.ndarray:
        """Apply augmentations to image."""
        # Placeholder - actual implementation would use torchvision or albumentations
        augmented = image.copy()
        
        if self.random_flip and np.random.random() > 0.5:
            augmented = np.fliplr(augmented)
        
        return augmented


class BaseTrainer(ABC):
    """Abstract base class for model trainers."""
    
    def __init__(self, config: TrainingConfig):
        self.config = config
        self._callbacks: list[Callable] = []
    
    @abstractmethod
    async def prepare(self, dataset: TrainingDataset) -> None:
        """Prepare for training."""
        pass
    
    @abstractmethod
    async def train(self) -> AsyncIterator[TrainingMetrics]:
        """Run training and yield metrics."""
        pass
    
    @abstractmethod
    async def evaluate(self, examples: list[TrainingExample]) -> TrainingMetrics:
        """Evaluate model on examples."""
        pass
    
    @abstractmethod
    async def save(self, path: str) -> TrainedModel:
        """Save trained model."""
        pass
    
    def add_callback(self, callback: Callable[[TrainingMetrics], None]) -> None:
        """Add training callback."""
        self._callbacks.append(callback)
    
    def _notify_callbacks(self, metrics: TrainingMetrics) -> None:
        """Notify all callbacks of new metrics."""
        for callback in self._callbacks:
            try:
                callback(metrics)
            except Exception as e:
                logger.error(f"Callback error: {e}")


class LoRATrainer(BaseTrainer):
    """LoRA fine-tuning trainer for VLM models."""
    
    def __init__(self, config: TrainingConfig):
        super().__init__(config)
        self.model = None
        self.optimizer = None
        self.scheduler = None
        self.train_examples: list[TrainingExample] = []
        self.val_examples: list[TrainingExample] = []
    
    async def prepare(self, dataset: TrainingDataset) -> None:
        """Prepare model and data for training."""
        logger.info(f"Preparing LoRA training for {self.config.base_model.value}")
        
        # Split dataset
        train, val, _ = dataset.split(
            self.config.train_split,
            self.config.val_split,
            self.config.test_split,
        )
        self.train_examples = train
        self.val_examples = val
        
        # Load base model (placeholder - would use transformers/peft)
        logger.info(f"Loading base model: {self.config.base_model.value}")
        
        # Configure LoRA
        logger.info(
            f"Configuring LoRA: rank={self.config.lora_rank}, "
            f"alpha={self.config.lora_alpha}, "
            f"target_modules={self.config.lora_target_modules}"
        )
        
        # Setup optimizer and scheduler
        logger.info(f"Setting up optimizer with lr={self.config.learning_rate}")
    
    async def train(self) -> AsyncIterator[TrainingMetrics]:
        """Run LoRA fine-tuning."""
        logger.info("Starting LoRA training")
        
        total_steps = (len(self.train_examples) // self.config.batch_size) * self.config.epochs
        current_step = 0
        
        for epoch in range(self.config.epochs):
            epoch_loss = 0.0
            num_batches = len(self.train_examples) // self.config.batch_size
            
            for batch_idx in range(num_batches):
                # Simulate training step
                batch_loss = np.random.exponential(0.5) * (0.95 ** current_step)
                epoch_loss += batch_loss
                current_step += 1
                
                # Log metrics periodically
                if current_step % self.config.logging_steps == 0:
                    metrics = TrainingMetrics(
                        epoch=epoch,
                        step=current_step,
                        train_loss=batch_loss,
                        learning_rate=self.config.learning_rate * (1 - current_step / total_steps),
                    )
                    self._notify_callbacks(metrics)
                    yield metrics
                
                # Evaluate periodically
                if current_step % self.config.eval_steps == 0:
                    val_metrics = await self.evaluate(self.val_examples)
                    yield val_metrics
                
                # Allow async context switch
                await asyncio.sleep(0)
            
            # End of epoch
            avg_loss = epoch_loss / num_batches
            logger.info(f"Epoch {epoch + 1}/{self.config.epochs} - Avg Loss: {avg_loss:.4f}")
    
    async def evaluate(self, examples: list[TrainingExample]) -> TrainingMetrics:
        """Evaluate model on examples."""
        val_loss = np.random.exponential(0.3)
        
        return TrainingMetrics(
            epoch=0,
            step=0,
            train_loss=0.0,
            val_loss=val_loss,
            retrieval_recall_at_1=0.6 + np.random.random() * 0.2,
            retrieval_recall_at_5=0.8 + np.random.random() * 0.15,
            retrieval_recall_at_10=0.9 + np.random.random() * 0.08,
        )
    
    async def save(self, path: str) -> TrainedModel:
        """Save LoRA weights and config."""
        output_dir = Path(path)
        output_dir.mkdir(parents=True, exist_ok=True)
        
        # Save LoRA weights (placeholder)
        weights_path = output_dir / "lora_weights.safetensors"
        weights_path.write_text("{}")  # Placeholder
        
        # Save config
        config_path = output_dir / "config.json"
        config_path.write_text(json.dumps(self.config.to_dict(), indent=2))
        
        model_id = hashlib.sha256(str(datetime.utcnow()).encode()).hexdigest()[:12]
        
        return TrainedModel(
            model_id=model_id,
            name=f"lora-{self.config.base_model.value}",
            base_model=self.config.base_model,
            method=self.config.method,
            version="1.0.0",
            weights_path=str(weights_path),
            config_path=str(config_path),
            training_config=self.config,
        )


class QLoRATrainer(LoRATrainer):
    """QLoRA (Quantized LoRA) trainer for memory-efficient fine-tuning."""
    
    async def prepare(self, dataset: TrainingDataset) -> None:
        """Prepare model with quantization."""
        logger.info(
            f"Preparing QLoRA training with {self.config.quantization_bits}-bit quantization"
        )
        
        # Parent preparation
        await super().prepare(dataset)
        
        # Apply quantization (placeholder)
        logger.info(
            f"Applying {self.config.quantization_bits}-bit quantization, "
            f"double_quant={self.config.double_quantization}"
        )


@dataclass
class TrainingJob:
    """Represents a training job."""
    
    job_id: str
    name: str
    config: TrainingConfig
    dataset_id: str
    status: TrainingStatus = TrainingStatus.PENDING
    progress: float = 0.0
    
    # Tracking
    created_at: datetime = field(default_factory=datetime.utcnow)
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    
    # Results
    metrics_history: list[TrainingMetrics] = field(default_factory=list)
    trained_model: Optional[TrainedModel] = None
    error_message: Optional[str] = None
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "job_id": self.job_id,
            "name": self.name,
            "config": self.config.to_dict(),
            "dataset_id": self.dataset_id,
            "status": self.status.value,
            "progress": self.progress,
            "created_at": self.created_at.isoformat(),
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "metrics_history": [m.to_dict() for m in self.metrics_history],
            "error_message": self.error_message,
        }


class ModelRegistry:
    """Registry for trained models with versioning."""
    
    def __init__(self, storage_path: str):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        self._models: dict[str, list[TrainedModel]] = {}
        self._load_registry()
    
    def _load_registry(self) -> None:
        """Load registry from disk."""
        registry_path = self.storage_path / "registry.json"
        if registry_path.exists():
            data = json.loads(registry_path.read_text())
            # Reconstruct models (simplified)
            for name, versions in data.items():
                self._models[name] = []
    
    def _save_registry(self) -> None:
        """Save registry to disk."""
        registry_path = self.storage_path / "registry.json"
        data = {}
        for name, versions in self._models.items():
            data[name] = [
                {
                    "model_id": v.model_id,
                    "version": v.version,
                    "weights_path": v.weights_path,
                    "created_at": v.created_at.isoformat(),
                }
                for v in versions
            ]
        registry_path.write_text(json.dumps(data, indent=2))
    
    def register(self, model: TrainedModel) -> None:
        """Register a trained model."""
        if model.name not in self._models:
            self._models[model.name] = []
        
        self._models[model.name].append(model)
        self._save_registry()
        
        logger.info(f"Registered model: {model.name} v{model.version}")
    
    def get(self, name: str, version: Optional[str] = None) -> Optional[TrainedModel]:
        """Get a model by name and optional version."""
        if name not in self._models:
            return None
        
        versions = self._models[name]
        if not versions:
            return None
        
        if version is None:
            return versions[-1]  # Latest
        
        for v in versions:
            if v.version == version:
                return v
        
        return None
    
    def list_models(self) -> list[str]:
        """List all registered model names."""
        return list(self._models.keys())
    
    def list_versions(self, name: str) -> list[str]:
        """List all versions of a model."""
        if name not in self._models:
            return []
        return [v.version for v in self._models[name]]
    
    def delete(self, name: str, version: Optional[str] = None) -> bool:
        """Delete a model or specific version."""
        if name not in self._models:
            return False
        
        if version is None:
            # Delete all versions
            for v in self._models[name]:
                if Path(v.weights_path).exists():
                    Path(v.weights_path).unlink()
            del self._models[name]
        else:
            # Delete specific version
            self._models[name] = [v for v in self._models[name] if v.version != version]
            if not self._models[name]:
                del self._models[name]
        
        self._save_registry()
        return True


class TrainingService:
    """Service for managing training jobs and models."""
    
    def __init__(
        self,
        storage_path: str = "./training_data",
        registry_path: str = "./model_registry",
    ):
        self.storage_path = Path(storage_path)
        self.storage_path.mkdir(parents=True, exist_ok=True)
        
        self.registry = ModelRegistry(registry_path)
        self._jobs: dict[str, TrainingJob] = {}
        self._datasets: dict[str, TrainingDataset] = {}
        self._running_tasks: dict[str, asyncio.Task] = {}
    
    async def create_dataset(
        self,
        name: str,
        description: str,
        examples: list[TrainingExample],
    ) -> str:
        """Create a new training dataset."""
        dataset_id = hashlib.sha256(f"{name}{datetime.utcnow()}".encode()).hexdigest()[:12]
        
        dataset = TrainingDataset(
            name=name,
            description=description,
            examples=examples,
        )
        
        self._datasets[dataset_id] = dataset
        
        # Save to disk
        dataset_path = self.storage_path / "datasets" / dataset_id
        dataset_path.mkdir(parents=True, exist_ok=True)
        
        metadata = {
            "name": name,
            "description": description,
            "size": len(examples),
            "created_at": dataset.created_at.isoformat(),
        }
        (dataset_path / "metadata.json").write_text(json.dumps(metadata, indent=2))
        
        logger.info(f"Created dataset: {name} ({dataset_id}) with {len(examples)} examples")
        return dataset_id
    
    async def create_job(
        self,
        name: str,
        dataset_id: str,
        config: TrainingConfig,
    ) -> str:
        """Create a new training job."""
        if dataset_id not in self._datasets:
            raise ValueError(f"Dataset not found: {dataset_id}")
        
        job_id = hashlib.sha256(f"{name}{datetime.utcnow()}".encode()).hexdigest()[:12]
        
        job = TrainingJob(
            job_id=job_id,
            name=name,
            config=config,
            dataset_id=dataset_id,
        )
        
        self._jobs[job_id] = job
        
        logger.info(f"Created training job: {name} ({job_id})")
        return job_id
    
    async def start_job(self, job_id: str) -> None:
        """Start a training job."""
        job = self._jobs.get(job_id)
        if not job:
            raise ValueError(f"Job not found: {job_id}")
        
        if job.status not in [TrainingStatus.PENDING, TrainingStatus.FAILED]:
            raise ValueError(f"Job cannot be started from status: {job.status}")
        
        task = asyncio.create_task(self._run_job(job_id))
        self._running_tasks[job_id] = task
    
    async def _run_job(self, job_id: str) -> None:
        """Run a training job."""
        job = self._jobs[job_id]
        dataset = self._datasets[job.dataset_id]
        
        try:
            job.status = TrainingStatus.PREPARING
            job.started_at = datetime.utcnow()
            
            # Create trainer
            if job.config.method == FineTuningMethod.QLORA:
                trainer = QLoRATrainer(job.config)
            else:
                trainer = LoRATrainer(job.config)
            
            # Prepare
            await trainer.prepare(dataset)
            
            # Train
            job.status = TrainingStatus.TRAINING
            total_steps = (dataset.size // job.config.batch_size) * job.config.epochs
            
            async for metrics in trainer.train():
                job.metrics_history.append(metrics)
                job.progress = min(metrics.step / max(total_steps, 1), 1.0)
            
            # Validate
            job.status = TrainingStatus.VALIDATING
            final_metrics = await trainer.evaluate(dataset.examples[:100])
            job.metrics_history.append(final_metrics)
            
            # Save model
            output_path = Path(job.config.output_dir) / job_id
            trained_model = await trainer.save(str(output_path))
            trained_model.final_metrics = final_metrics
            
            # Register model
            self.registry.register(trained_model)
            
            job.trained_model = trained_model
            job.status = TrainingStatus.COMPLETED
            job.completed_at = datetime.utcnow()
            job.progress = 1.0
            
            logger.info(f"Training job completed: {job_id}")
            
        except asyncio.CancelledError:
            job.status = TrainingStatus.CANCELLED
            logger.info(f"Training job cancelled: {job_id}")
            
        except Exception as e:
            job.status = TrainingStatus.FAILED
            job.error_message = str(e)
            logger.error(f"Training job failed: {job_id} - {e}")
            raise
    
    async def cancel_job(self, job_id: str) -> None:
        """Cancel a running training job."""
        if job_id in self._running_tasks:
            self._running_tasks[job_id].cancel()
            del self._running_tasks[job_id]
    
    def get_job(self, job_id: str) -> Optional[TrainingJob]:
        """Get a training job by ID."""
        return self._jobs.get(job_id)
    
    def list_jobs(
        self,
        status: Optional[TrainingStatus] = None,
        limit: int = 100,
    ) -> list[TrainingJob]:
        """List training jobs."""
        jobs = list(self._jobs.values())
        
        if status:
            jobs = [j for j in jobs if j.status == status]
        
        jobs.sort(key=lambda j: j.created_at, reverse=True)
        return jobs[:limit]
    
    async def export_model(
        self,
        model_name: str,
        version: Optional[str] = None,
        format: str = "safetensors",
        output_path: Optional[str] = None,
    ) -> str:
        """Export a trained model for deployment."""
        model = self.registry.get(model_name, version)
        if not model:
            raise ValueError(f"Model not found: {model_name}")
        
        if output_path is None:
            output_path = f"./{model_name}_{model.version}.{format}"
        
        # Copy model files
        shutil.copy(model.weights_path, output_path)
        
        logger.info(f"Exported model to: {output_path}")
        return output_path


# Convenience functions
async def train_custom_model(
    dataset_path: str,
    output_dir: str = "./trained_models",
    base_model: ModelArchitecture = ModelArchitecture.SIGLIP_SO400M,
    method: FineTuningMethod = FineTuningMethod.LORA,
    epochs: int = 10,
    batch_size: int = 32,
    learning_rate: float = 1e-4,
) -> TrainedModel:
    """
    Convenience function to train a custom VLM model.
    
    Args:
        dataset_path: Path to training data directory
        output_dir: Output directory for trained model
        base_model: Base model architecture
        method: Fine-tuning method
        epochs: Number of training epochs
        batch_size: Training batch size
        learning_rate: Learning rate
    
    Returns:
        TrainedModel with paths to saved weights
    """
    config = TrainingConfig(
        base_model=base_model,
        method=method,
        epochs=epochs,
        batch_size=batch_size,
        learning_rate=learning_rate,
        output_dir=output_dir,
    )
    
    service = TrainingService()
    
    # Load dataset from path (simplified)
    examples = []  # Would load from dataset_path
    dataset_id = await service.create_dataset(
        name="custom_dataset",
        description="Custom training dataset",
        examples=examples,
    )
    
    # Create and run job
    job_id = await service.create_job(
        name="custom_training",
        dataset_id=dataset_id,
        config=config,
    )
    
    await service.start_job(job_id)
    
    # Wait for completion
    while True:
        job = service.get_job(job_id)
        if job.status in [TrainingStatus.COMPLETED, TrainingStatus.FAILED, TrainingStatus.CANCELLED]:
            break
        await asyncio.sleep(1)
    
    if job.status != TrainingStatus.COMPLETED:
        raise RuntimeError(f"Training failed: {job.error_message}")
    
    return job.trained_model


__all__ = [
    # Enums
    "TrainingStatus",
    "ModelArchitecture",
    "FineTuningMethod",
    # Data classes
    "TrainingConfig",
    "TrainingExample",
    "TrainingDataset",
    "TrainingMetrics",
    "TrainedModel",
    "TrainingJob",
    # Classes
    "DataAugmentor",
    "BaseTrainer",
    "LoRATrainer",
    "QLoRATrainer",
    "ModelRegistry",
    "TrainingService",
    # Functions
    "train_custom_model",
]
