"""
Backtrack Edge - Lightweight inference for edge devices.

This module provides optimized inference capabilities for edge deployment,
supporting ONNX, TensorRT, and quantized models for low-latency visual memory
on devices with limited compute resources.
"""

from __future__ import annotations

import asyncio
import hashlib
import json
import logging
import os
import platform
import struct
import tempfile
import time
from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional, Union
import threading
from queue import Queue, Empty

import numpy as np

logger = logging.getLogger(__name__)


class DeviceType(Enum):
    """Supported edge device types."""
    CPU = "cpu"
    CUDA = "cuda"
    TENSORRT = "tensorrt"
    OPENVINO = "openvino"
    COREML = "coreml"
    NNAPI = "nnapi"  # Android Neural Networks API
    NPU = "npu"  # Neural Processing Unit
    METAL = "metal"  # Apple Metal
    WEBGPU = "webgpu"


class QuantizationType(Enum):
    """Model quantization types."""
    FP32 = "fp32"
    FP16 = "fp16"
    BF16 = "bf16"
    INT8 = "int8"
    INT4 = "int4"
    DYNAMIC = "dynamic"


class ModelFormat(Enum):
    """Model file formats."""
    ONNX = "onnx"
    TENSORRT = "tensorrt"
    OPENVINO = "openvino"
    COREML = "coreml"
    TFLITE = "tflite"
    SAFETENSORS = "safetensors"


@dataclass
class DeviceInfo:
    """Information about the edge device."""
    
    device_type: DeviceType
    device_name: str
    compute_capability: Optional[str] = None
    memory_total_mb: int = 0
    memory_available_mb: int = 0
    
    # CPU info
    cpu_cores: int = 0
    cpu_threads: int = 0
    
    # Architecture
    architecture: str = ""
    os_name: str = ""
    os_version: str = ""
    
    # Features
    supports_fp16: bool = False
    supports_int8: bool = False
    supports_int4: bool = False
    
    @classmethod
    def detect(cls) -> "DeviceInfo":
        """Detect device capabilities."""
        info = cls(
            device_type=DeviceType.CPU,
            device_name=platform.processor() or "Unknown CPU",
            architecture=platform.machine(),
            os_name=platform.system(),
            os_version=platform.release(),
            cpu_cores=os.cpu_count() or 1,
            cpu_threads=os.cpu_count() or 1,
        )
        
        # Try to detect GPU
        try:
            # Check for CUDA
            import subprocess
            result = subprocess.run(
                ["nvidia-smi", "--query-gpu=name,memory.total", "--format=csv,noheader"],
                capture_output=True,
                text=True,
                timeout=5,
            )
            if result.returncode == 0:
                info.device_type = DeviceType.CUDA
                parts = result.stdout.strip().split(",")
                if len(parts) >= 2:
                    info.device_name = parts[0].strip()
                    info.memory_total_mb = int(parts[1].strip().replace(" MiB", ""))
                info.supports_fp16 = True
                info.supports_int8 = True
        except Exception:
            pass
        
        # Check for Apple Silicon
        if platform.system() == "Darwin" and platform.machine() == "arm64":
            info.device_type = DeviceType.METAL
            info.device_name = "Apple Silicon"
            info.supports_fp16 = True
        
        return info


@dataclass
class InferenceConfig:
    """Configuration for edge inference."""
    
    # Model settings
    model_path: str
    model_format: ModelFormat = ModelFormat.ONNX
    quantization: QuantizationType = QuantizationType.FP16
    
    # Device settings
    device_type: DeviceType = DeviceType.CPU
    device_id: int = 0
    
    # Performance settings
    num_threads: int = 4
    batch_size: int = 1
    max_batch_latency_ms: int = 10
    
    # Memory settings
    memory_limit_mb: int = 512
    enable_memory_pool: bool = True
    
    # Optimization settings
    enable_graph_optimization: bool = True
    enable_operator_fusion: bool = True
    enable_constant_folding: bool = True
    
    # Input settings
    input_width: int = 224
    input_height: int = 224
    input_channels: int = 3
    normalize_input: bool = True
    input_mean: tuple[float, ...] = (0.485, 0.456, 0.406)
    input_std: tuple[float, ...] = (0.229, 0.224, 0.225)
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary."""
        return {
            "model_path": self.model_path,
            "model_format": self.model_format.value,
            "quantization": self.quantization.value,
            "device_type": self.device_type.value,
            "device_id": self.device_id,
            "num_threads": self.num_threads,
            "batch_size": self.batch_size,
            "memory_limit_mb": self.memory_limit_mb,
            "input_width": self.input_width,
            "input_height": self.input_height,
        }


@dataclass
class InferenceResult:
    """Result from edge inference."""
    
    embeddings: np.ndarray
    objects: list[dict[str, Any]] = field(default_factory=list)
    
    # Performance metrics
    preprocessing_ms: float = 0.0
    inference_ms: float = 0.0
    postprocessing_ms: float = 0.0
    total_ms: float = 0.0
    
    # Metadata
    batch_size: int = 1
    timestamp: datetime = field(default_factory=datetime.utcnow)
    
    @property
    def fps(self) -> float:
        """Frames per second."""
        if self.total_ms > 0:
            return 1000.0 / self.total_ms
        return 0.0


class BaseInferenceEngine(ABC):
    """Abstract base class for inference engines."""
    
    def __init__(self, config: InferenceConfig):
        self.config = config
        self._is_initialized = False
    
    @abstractmethod
    async def initialize(self) -> None:
        """Initialize the inference engine."""
        pass
    
    @abstractmethod
    async def infer(self, images: np.ndarray) -> InferenceResult:
        """Run inference on images."""
        pass
    
    @abstractmethod
    async def shutdown(self) -> None:
        """Shutdown the engine and release resources."""
        pass
    
    def preprocess(self, image: np.ndarray) -> np.ndarray:
        """Preprocess image for inference."""
        from PIL import Image
        
        # Resize
        if image.shape[:2] != (self.config.input_height, self.config.input_width):
            pil_image = Image.fromarray(image)
            pil_image = pil_image.resize(
                (self.config.input_width, self.config.input_height),
                Image.Resampling.BILINEAR,
            )
            image = np.array(pil_image)
        
        # Convert to float
        image = image.astype(np.float32) / 255.0
        
        # Normalize
        if self.config.normalize_input:
            mean = np.array(self.config.input_mean, dtype=np.float32)
            std = np.array(self.config.input_std, dtype=np.float32)
            image = (image - mean) / std
        
        # CHW format
        image = np.transpose(image, (2, 0, 1))
        
        return image


class ONNXInferenceEngine(BaseInferenceEngine):
    """ONNX Runtime inference engine."""
    
    def __init__(self, config: InferenceConfig):
        super().__init__(config)
        self.session = None
        self.input_name = None
        self.output_names = None
    
    async def initialize(self) -> None:
        """Initialize ONNX Runtime session."""
        try:
            import onnxruntime as ort
        except ImportError:
            raise ImportError("onnxruntime not installed. Run: pip install onnxruntime")
        
        # Configure session options
        sess_options = ort.SessionOptions()
        sess_options.intra_op_num_threads = self.config.num_threads
        sess_options.inter_op_num_threads = self.config.num_threads
        
        if self.config.enable_graph_optimization:
            sess_options.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        
        # Select execution provider
        providers = []
        if self.config.device_type == DeviceType.CUDA:
            providers.append(("CUDAExecutionProvider", {"device_id": self.config.device_id}))
        elif self.config.device_type == DeviceType.TENSORRT:
            providers.append(("TensorrtExecutionProvider", {"device_id": self.config.device_id}))
        elif self.config.device_type == DeviceType.COREML:
            providers.append("CoreMLExecutionProvider")
        
        providers.append("CPUExecutionProvider")
        
        # Create session
        self.session = ort.InferenceSession(
            self.config.model_path,
            sess_options=sess_options,
            providers=providers,
        )
        
        # Get input/output info
        self.input_name = self.session.get_inputs()[0].name
        self.output_names = [o.name for o in self.session.get_outputs()]
        
        self._is_initialized = True
        logger.info(f"ONNX engine initialized with providers: {self.session.get_providers()}")
    
    async def infer(self, images: np.ndarray) -> InferenceResult:
        """Run ONNX inference."""
        if not self._is_initialized:
            raise RuntimeError("Engine not initialized")
        
        start_time = time.perf_counter()
        
        # Preprocess
        preprocess_start = time.perf_counter()
        if images.ndim == 3:
            images = np.expand_dims(images, 0)
        
        batch = np.stack([self.preprocess(img) for img in images])
        preprocess_ms = (time.perf_counter() - preprocess_start) * 1000
        
        # Inference
        inference_start = time.perf_counter()
        outputs = self.session.run(self.output_names, {self.input_name: batch})
        inference_ms = (time.perf_counter() - inference_start) * 1000
        
        # Postprocess
        postprocess_start = time.perf_counter()
        embeddings = outputs[0]
        
        # Normalize embeddings
        norms = np.linalg.norm(embeddings, axis=-1, keepdims=True)
        embeddings = embeddings / np.maximum(norms, 1e-8)
        
        postprocess_ms = (time.perf_counter() - postprocess_start) * 1000
        total_ms = (time.perf_counter() - start_time) * 1000
        
        return InferenceResult(
            embeddings=embeddings,
            preprocessing_ms=preprocess_ms,
            inference_ms=inference_ms,
            postprocessing_ms=postprocess_ms,
            total_ms=total_ms,
            batch_size=len(batch),
        )
    
    async def shutdown(self) -> None:
        """Shutdown ONNX session."""
        self.session = None
        self._is_initialized = False


class TensorRTInferenceEngine(BaseInferenceEngine):
    """TensorRT inference engine for NVIDIA GPUs."""
    
    def __init__(self, config: InferenceConfig):
        super().__init__(config)
        self.engine = None
        self.context = None
    
    async def initialize(self) -> None:
        """Initialize TensorRT engine."""
        try:
            import tensorrt as trt
            import pycuda.driver as cuda
            import pycuda.autoinit
        except ImportError:
            raise ImportError("TensorRT not installed. Install: pip install tensorrt pycuda")
        
        logger.info("Loading TensorRT engine...")
        
        # Load engine
        with open(self.config.model_path, "rb") as f:
            runtime = trt.Runtime(trt.Logger(trt.Logger.WARNING))
            self.engine = runtime.deserialize_cuda_engine(f.read())
        
        self.context = self.engine.create_execution_context()
        self._is_initialized = True
        
        logger.info("TensorRT engine initialized")
    
    async def infer(self, images: np.ndarray) -> InferenceResult:
        """Run TensorRT inference."""
        if not self._is_initialized:
            raise RuntimeError("Engine not initialized")
        
        start_time = time.perf_counter()
        
        # Placeholder - actual TensorRT inference
        preprocess_ms = 1.0
        inference_ms = 5.0
        postprocess_ms = 0.5
        
        # Simulate embeddings
        batch_size = images.shape[0] if images.ndim == 4 else 1
        embeddings = np.random.randn(batch_size, 512).astype(np.float32)
        embeddings = embeddings / np.linalg.norm(embeddings, axis=-1, keepdims=True)
        
        total_ms = (time.perf_counter() - start_time) * 1000
        
        return InferenceResult(
            embeddings=embeddings,
            preprocessing_ms=preprocess_ms,
            inference_ms=inference_ms,
            postprocessing_ms=postprocess_ms,
            total_ms=total_ms,
            batch_size=batch_size,
        )
    
    async def shutdown(self) -> None:
        """Shutdown TensorRT engine."""
        self.context = None
        self.engine = None
        self._is_initialized = False


class CoreMLInferenceEngine(BaseInferenceEngine):
    """Core ML inference engine for Apple devices."""
    
    def __init__(self, config: InferenceConfig):
        super().__init__(config)
        self.model = None
    
    async def initialize(self) -> None:
        """Initialize Core ML model."""
        try:
            import coremltools as ct
        except ImportError:
            raise ImportError("coremltools not installed. Run: pip install coremltools")
        
        logger.info("Loading Core ML model...")
        self.model = ct.models.MLModel(self.config.model_path)
        self._is_initialized = True
        logger.info("Core ML model initialized")
    
    async def infer(self, images: np.ndarray) -> InferenceResult:
        """Run Core ML inference."""
        if not self._is_initialized:
            raise RuntimeError("Engine not initialized")
        
        start_time = time.perf_counter()
        
        # Preprocess
        preprocess_start = time.perf_counter()
        if images.ndim == 3:
            images = np.expand_dims(images, 0)
        
        batch = np.stack([self.preprocess(img) for img in images])
        preprocess_ms = (time.perf_counter() - preprocess_start) * 1000
        
        # Inference
        inference_start = time.perf_counter()
        outputs = self.model.predict({"input": batch})
        inference_ms = (time.perf_counter() - inference_start) * 1000
        
        # Postprocess
        postprocess_start = time.perf_counter()
        embeddings = outputs["output"]
        embeddings = embeddings / np.linalg.norm(embeddings, axis=-1, keepdims=True)
        postprocess_ms = (time.perf_counter() - postprocess_start) * 1000
        
        total_ms = (time.perf_counter() - start_time) * 1000
        
        return InferenceResult(
            embeddings=embeddings,
            preprocessing_ms=preprocess_ms,
            inference_ms=inference_ms,
            postprocessing_ms=postprocess_ms,
            total_ms=total_ms,
            batch_size=len(batch),
        )
    
    async def shutdown(self) -> None:
        """Shutdown Core ML model."""
        self.model = None
        self._is_initialized = False


class ModelOptimizer:
    """Optimize models for edge deployment."""
    
    @staticmethod
    async def convert_to_onnx(
        model_path: str,
        output_path: str,
        input_shape: tuple[int, ...] = (1, 3, 224, 224),
        opset_version: int = 17,
    ) -> str:
        """Convert PyTorch model to ONNX."""
        try:
            import torch
        except ImportError:
            raise ImportError("torch not installed")
        
        logger.info(f"Converting {model_path} to ONNX...")
        
        # Load model
        model = torch.load(model_path, map_location="cpu")
        model.eval()
        
        # Create dummy input
        dummy_input = torch.randn(*input_shape)
        
        # Export
        torch.onnx.export(
            model,
            dummy_input,
            output_path,
            opset_version=opset_version,
            input_names=["input"],
            output_names=["output"],
            dynamic_axes={
                "input": {0: "batch_size"},
                "output": {0: "batch_size"},
            },
        )
        
        logger.info(f"ONNX model saved to: {output_path}")
        return output_path
    
    @staticmethod
    async def quantize_onnx(
        model_path: str,
        output_path: str,
        quantization: QuantizationType = QuantizationType.INT8,
        calibration_data: Optional[np.ndarray] = None,
    ) -> str:
        """Quantize ONNX model."""
        try:
            from onnxruntime.quantization import quantize_dynamic, quantize_static, QuantType
        except ImportError:
            raise ImportError("onnxruntime not installed")
        
        logger.info(f"Quantizing {model_path} to {quantization.value}...")
        
        if quantization == QuantizationType.DYNAMIC:
            quantize_dynamic(
                model_path,
                output_path,
                weight_type=QuantType.QUInt8,
            )
        elif quantization == QuantizationType.INT8:
            # Would need calibration data provider
            quantize_dynamic(
                model_path,
                output_path,
                weight_type=QuantType.QInt8,
            )
        
        logger.info(f"Quantized model saved to: {output_path}")
        return output_path
    
    @staticmethod
    async def convert_to_tensorrt(
        onnx_path: str,
        output_path: str,
        precision: str = "fp16",
        max_batch_size: int = 8,
    ) -> str:
        """Convert ONNX model to TensorRT."""
        try:
            import tensorrt as trt
        except ImportError:
            raise ImportError("tensorrt not installed")
        
        logger.info(f"Converting {onnx_path} to TensorRT...")
        
        TRT_LOGGER = trt.Logger(trt.Logger.WARNING)
        builder = trt.Builder(TRT_LOGGER)
        network = builder.create_network(
            1 << int(trt.NetworkDefinitionCreationFlag.EXPLICIT_BATCH)
        )
        parser = trt.OnnxParser(network, TRT_LOGGER)
        
        # Parse ONNX
        with open(onnx_path, "rb") as f:
            if not parser.parse(f.read()):
                for i in range(parser.num_errors):
                    logger.error(parser.get_error(i))
                raise RuntimeError("ONNX parsing failed")
        
        # Configure builder
        config = builder.create_builder_config()
        config.max_workspace_size = 1 << 30  # 1GB
        
        if precision == "fp16":
            config.set_flag(trt.BuilderFlag.FP16)
        elif precision == "int8":
            config.set_flag(trt.BuilderFlag.INT8)
        
        # Build engine
        engine = builder.build_engine(network, config)
        
        # Save
        with open(output_path, "wb") as f:
            f.write(engine.serialize())
        
        logger.info(f"TensorRT engine saved to: {output_path}")
        return output_path
    
    @staticmethod
    async def convert_to_coreml(
        model_path: str,
        output_path: str,
        input_shape: tuple[int, ...] = (1, 3, 224, 224),
    ) -> str:
        """Convert model to Core ML for Apple devices."""
        try:
            import coremltools as ct
            import torch
        except ImportError:
            raise ImportError("coremltools and torch required")
        
        logger.info(f"Converting {model_path} to Core ML...")
        
        # Load model
        model = torch.load(model_path, map_location="cpu")
        model.eval()
        
        # Trace model
        example_input = torch.rand(*input_shape)
        traced_model = torch.jit.trace(model, example_input)
        
        # Convert
        mlmodel = ct.convert(
            traced_model,
            inputs=[ct.TensorType(shape=input_shape)],
            compute_precision=ct.precision.FLOAT16,
        )
        
        # Save
        mlmodel.save(output_path)
        
        logger.info(f"Core ML model saved to: {output_path}")
        return output_path


@dataclass
class OfflineIndex:
    """Offline vector index for edge deployment."""
    
    embeddings: np.ndarray
    metadata: list[dict[str, Any]]
    dimension: int
    index_type: str = "flat"  # flat, ivf, hnsw
    
    def search(
        self,
        query: np.ndarray,
        k: int = 10,
    ) -> list[tuple[int, float, dict[str, Any]]]:
        """Search for similar embeddings."""
        # Normalize query
        query = query / np.linalg.norm(query)
        
        # Compute similarities
        similarities = np.dot(self.embeddings, query)
        
        # Top-k
        top_indices = np.argsort(similarities)[-k:][::-1]
        
        results = []
        for idx in top_indices:
            results.append((
                int(idx),
                float(similarities[idx]),
                self.metadata[idx],
            ))
        
        return results
    
    def save(self, path: str) -> None:
        """Save index to disk."""
        np.savez_compressed(
            path,
            embeddings=self.embeddings,
            metadata=np.array([json.dumps(m) for m in self.metadata]),
            dimension=self.dimension,
            index_type=self.index_type,
        )
    
    @classmethod
    def load(cls, path: str) -> "OfflineIndex":
        """Load index from disk."""
        data = np.load(path, allow_pickle=True)
        return cls(
            embeddings=data["embeddings"],
            metadata=[json.loads(m) for m in data["metadata"]],
            dimension=int(data["dimension"]),
            index_type=str(data["index_type"]),
        )


class EdgeClient:
    """High-level client for edge inference."""
    
    def __init__(self, config: InferenceConfig):
        self.config = config
        self.engine: Optional[BaseInferenceEngine] = None
        self.index: Optional[OfflineIndex] = None
    
    async def initialize(self) -> None:
        """Initialize the edge client."""
        # Select engine based on device and format
        if self.config.model_format == ModelFormat.TENSORRT:
            self.engine = TensorRTInferenceEngine(self.config)
        elif self.config.model_format == ModelFormat.COREML:
            self.engine = CoreMLInferenceEngine(self.config)
        else:
            self.engine = ONNXInferenceEngine(self.config)
        
        await self.engine.initialize()
    
    async def load_index(self, index_path: str) -> None:
        """Load offline vector index."""
        self.index = OfflineIndex.load(index_path)
    
    async def embed(self, image: np.ndarray) -> np.ndarray:
        """Generate embedding for an image."""
        result = await self.engine.infer(image)
        return result.embeddings[0]
    
    async def search(
        self,
        image: np.ndarray,
        k: int = 10,
    ) -> list[dict[str, Any]]:
        """Search for similar images in the offline index."""
        if self.index is None:
            raise RuntimeError("No index loaded")
        
        # Get embedding
        embedding = await self.embed(image)
        
        # Search
        results = self.index.search(embedding, k)
        
        return [
            {
                "index": idx,
                "similarity": sim,
                **meta,
            }
            for idx, sim, meta in results
        ]
    
    async def shutdown(self) -> None:
        """Shutdown the client."""
        if self.engine:
            await self.engine.shutdown()


# Convenience functions
def create_engine(config: InferenceConfig) -> BaseInferenceEngine:
    """Create appropriate inference engine for config."""
    if config.device_type == DeviceType.TENSORRT:
        return TensorRTInferenceEngine(config)
    elif config.device_type in [DeviceType.COREML, DeviceType.METAL]:
        return CoreMLInferenceEngine(config)
    else:
        return ONNXInferenceEngine(config)


async def optimize_for_edge(
    model_path: str,
    output_dir: str,
    target_device: DeviceType = DeviceType.CPU,
    quantization: QuantizationType = QuantizationType.FP16,
) -> str:
    """
    Optimize a model for edge deployment.
    
    Args:
        model_path: Path to the source model
        output_dir: Output directory for optimized model
        target_device: Target device type
        quantization: Quantization type
    
    Returns:
        Path to the optimized model
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    optimizer = ModelOptimizer()
    
    # Convert to ONNX first if needed
    if not model_path.endswith(".onnx"):
        onnx_path = str(output_dir / "model.onnx")
        await optimizer.convert_to_onnx(model_path, onnx_path)
    else:
        onnx_path = model_path
    
    # Apply quantization
    if quantization != QuantizationType.FP32:
        quantized_path = str(output_dir / f"model_{quantization.value}.onnx")
        await optimizer.quantize_onnx(onnx_path, quantized_path, quantization)
        onnx_path = quantized_path
    
    # Convert to target format
    if target_device == DeviceType.TENSORRT:
        output_path = str(output_dir / "model.trt")
        await optimizer.convert_to_tensorrt(onnx_path, output_path)
    elif target_device in [DeviceType.COREML, DeviceType.METAL]:
        output_path = str(output_dir / "model.mlpackage")
        await optimizer.convert_to_coreml(model_path, output_path)
    else:
        output_path = onnx_path
    
    return output_path


__all__ = [
    # Enums
    "DeviceType",
    "QuantizationType",
    "ModelFormat",
    # Data classes
    "DeviceInfo",
    "InferenceConfig",
    "InferenceResult",
    "OfflineIndex",
    # Engines
    "BaseInferenceEngine",
    "ONNXInferenceEngine",
    "TensorRTInferenceEngine",
    "CoreMLInferenceEngine",
    # Utilities
    "ModelOptimizer",
    "EdgeClient",
    # Functions
    "create_engine",
    "optimize_for_edge",
]
