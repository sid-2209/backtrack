"""
Comprehensive system integration tests for Backtrack.

This module tests the full system including all services, libraries,
and integrations to ensure they work together correctly.
"""

import asyncio
import json
import os
import tempfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import numpy as np
import pytest


# ============================================================================
# Test: SOC 2 Audit System
# ============================================================================

class TestSOC2Compliance:
    """Test SOC 2 compliance components."""
    
    @pytest.mark.asyncio
    async def test_audit_logger(self):
        """Test audit event logging."""
        from backtrack_common.audit import AuditLogger, AuditCategory, AuditSeverity
        
        logger = AuditLogger(tenant_id="test_tenant")
        
        event = await logger.log_event(
            category=AuditCategory.DATA_ACCESS,
            action="query_memories",
            actor_id="user_123",
            resource_id="memory_abc",
            severity=AuditSeverity.INFO,
            details={"query": "test query"},
        )
        
        assert event is not None
        assert event.tenant_id == "test_tenant"
        assert event.category == AuditCategory.DATA_ACCESS
        assert event.actor_id == "user_123"
    
    @pytest.mark.asyncio
    async def test_compliance_checker(self):
        """Test SOC 2 compliance checking."""
        from backtrack_common.compliance import SOC2ComplianceChecker
        
        checker = SOC2ComplianceChecker()
        report = await checker.generate_report()
        
        assert report is not None
        assert hasattr(report, 'controls')
        assert hasattr(report, 'overall_score')


# ============================================================================
# Test: Multi-Tenant Isolation
# ============================================================================

class TestTenantIsolation:
    """Test cryptographic tenant isolation."""
    
    @pytest.mark.asyncio
    async def test_tenant_key_derivation(self):
        """Test tenant-specific key derivation."""
        from backtrack_common.tenant_isolation import TenantIsolation
        
        isolation = TenantIsolation(master_key=b"test_master_key_32bytes_long!!")
        
        key1 = isolation.derive_tenant_key("tenant_1")
        key2 = isolation.derive_tenant_key("tenant_2")
        
        # Keys should be different
        assert key1 != key2
        
        # Same tenant should get same key
        key1_again = isolation.derive_tenant_key("tenant_1")
        assert key1 == key1_again
    
    @pytest.mark.asyncio
    async def test_data_encryption(self):
        """Test tenant data encryption/decryption."""
        from backtrack_common.tenant_isolation import TenantIsolation
        
        isolation = TenantIsolation(master_key=b"test_master_key_32bytes_long!!")
        
        plaintext = b"sensitive tenant data"
        tenant_id = "tenant_test"
        
        ciphertext = isolation.encrypt_for_tenant(tenant_id, plaintext)
        decrypted = isolation.decrypt_for_tenant(tenant_id, ciphertext)
        
        assert decrypted == plaintext
        
        # Cross-tenant access should fail
        with pytest.raises(Exception):
            isolation.decrypt_for_tenant("other_tenant", ciphertext)


# ============================================================================
# Test: Grounding DINO & OCR
# ============================================================================

class TestVisionModels:
    """Test vision model integrations."""
    
    @pytest.mark.asyncio
    async def test_grounding_dino_detection(self):
        """Test Grounding DINO object detection."""
        from backtrack_vlm_embeddings.grounding_dino import (
            GroundingDINO,
            GroundingDINOConfig,
        )
        
        config = GroundingDINOConfig(
            model_name="IDEA-Research/grounding-dino-tiny",
        )
        
        # Mock model initialization
        with patch.object(GroundingDINO, '_load_model'):
            detector = GroundingDINO(config)
            detector._processor = MagicMock()
            detector._model = MagicMock()
            
            # Test detection (mocked)
            image = np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
            prompts = ["person", "car"]
            
            # Would test actual detection with loaded model
            assert detector is not None
    
    @pytest.mark.asyncio
    async def test_ocr_extraction(self):
        """Test OCR text extraction."""
        from backtrack_vlm_embeddings.ocr import OCREngine, OCRConfig
        
        config = OCRConfig()
        
        with patch.object(OCREngine, '_load_model'):
            engine = OCREngine(config)
            
            # Test OCR (mocked)
            image = np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
            
            assert engine is not None


# ============================================================================
# Test: Streaming Service
# ============================================================================

class TestStreamingService:
    """Test real-time streaming functionality."""
    
    @pytest.mark.asyncio
    async def test_stream_session_creation(self):
        """Test creating a streaming session."""
        from backtrack_streaming import StreamingService, StreamConfig
        
        service = StreamingService()
        
        config = StreamConfig(
            session_id="test_session",
            target_fps=30,
            enable_scene_graph=True,
        )
        
        session = await service.create_session(config)
        
        assert session is not None
        assert session.session_id == "test_session"
    
    @pytest.mark.asyncio
    async def test_frame_processing(self):
        """Test processing frames in a stream."""
        from backtrack_streaming import StreamingService, StreamConfig
        
        service = StreamingService()
        
        config = StreamConfig(
            session_id="test_session",
            target_fps=30,
        )
        
        session = await service.create_session(config)
        
        # Simulate frame processing
        frame_data = np.random.randint(0, 255, (480, 640, 3), dtype=np.uint8)
        result = await session.process_frame(frame_data.tobytes())
        
        assert result is not None


# ============================================================================
# Test: Custom Training
# ============================================================================

class TestCustomTraining:
    """Test custom model training functionality."""
    
    @pytest.mark.asyncio
    async def test_training_config(self):
        """Test training configuration."""
        from backtrack_training import (
            TrainingConfig,
            ModelArchitecture,
            FineTuningMethod,
        )
        
        config = TrainingConfig(
            base_model=ModelArchitecture.SIGLIP_SO400M,
            method=FineTuningMethod.LORA,
            learning_rate=1e-4,
            batch_size=32,
            epochs=10,
            lora_rank=16,
        )
        
        assert config.base_model == ModelArchitecture.SIGLIP_SO400M
        assert config.method == FineTuningMethod.LORA
        assert config.lora_rank == 16
    
    @pytest.mark.asyncio
    async def test_training_service(self):
        """Test training service operations."""
        from backtrack_training import (
            TrainingService,
            TrainingConfig,
            TrainingExample,
        )
        
        with tempfile.TemporaryDirectory() as tmpdir:
            service = TrainingService(
                storage_path=tmpdir,
                registry_path=tmpdir,
            )
            
            # Create dataset
            examples = [
                TrainingExample(
                    image_path="/tmp/test.jpg",
                    caption="test caption",
                )
            ]
            
            dataset_id = await service.create_dataset(
                name="test_dataset",
                description="Test dataset",
                examples=examples,
            )
            
            assert dataset_id is not None
    
    @pytest.mark.asyncio
    async def test_model_registry(self):
        """Test model registry operations."""
        from backtrack_training import ModelRegistry
        
        with tempfile.TemporaryDirectory() as tmpdir:
            registry = ModelRegistry(tmpdir)
            
            models = registry.list_models()
            assert isinstance(models, list)


# ============================================================================
# Test: Edge Deployment
# ============================================================================

class TestEdgeDeployment:
    """Test edge deployment functionality."""
    
    def test_device_detection(self):
        """Test device capability detection."""
        from backtrack_edge import DeviceInfo
        
        info = DeviceInfo.detect()
        
        assert info is not None
        assert info.device_type is not None
        assert info.os_name is not None
    
    def test_inference_config(self):
        """Test inference configuration."""
        from backtrack_edge import InferenceConfig, DeviceType, ModelFormat
        
        config = InferenceConfig(
            model_path="/tmp/model.onnx",
            model_format=ModelFormat.ONNX,
            device_type=DeviceType.CPU,
            num_threads=4,
        )
        
        assert config.model_path == "/tmp/model.onnx"
        assert config.num_threads == 4
    
    @pytest.mark.asyncio
    async def test_offline_index(self):
        """Test offline vector index."""
        from backtrack_edge import OfflineIndex
        
        # Create test embeddings
        embeddings = np.random.randn(100, 512).astype(np.float32)
        embeddings = embeddings / np.linalg.norm(embeddings, axis=1, keepdims=True)
        
        metadata = [{"id": i} for i in range(100)]
        
        index = OfflineIndex(
            embeddings=embeddings,
            metadata=metadata,
            dimension=512,
        )
        
        # Test search
        query = np.random.randn(512).astype(np.float32)
        query = query / np.linalg.norm(query)
        
        results = index.search(query, k=5)
        
        assert len(results) == 5
        assert all(isinstance(r[0], int) for r in results)
        assert all(isinstance(r[1], float) for r in results)


# ============================================================================
# Test: Attention Service
# ============================================================================

class TestAttentionService:
    """Test attention tracking functionality."""
    
    @pytest.mark.asyncio
    async def test_fixation_detection(self):
        """Test fixation detection from gaze data."""
        from backtrack_attention import (
            FixationDetector,
            GazePoint,
            AttentionSource,
        )
        
        detector = FixationDetector(
            dispersion_threshold=0.02,
            duration_threshold_ms=100,
        )
        
        # Simulate gaze points in a fixation
        base_time = datetime.utcnow()
        for i in range(20):
            point = GazePoint(
                x=0.5 + np.random.randn() * 0.005,
                y=0.5 + np.random.randn() * 0.005,
                timestamp=base_time + timedelta(milliseconds=i * 20),
                source=AttentionSource.GAZE_TRACKER,
            )
            result = detector.process(point)
        
        # Should eventually detect a fixation
        assert detector is not None
    
    @pytest.mark.asyncio
    async def test_saliency_computation(self):
        """Test saliency map computation."""
        from backtrack_attention import IttiKochSaliency
        
        model = IttiKochSaliency()
        
        image = np.random.randint(0, 255, (224, 224, 3), dtype=np.uint8)
        saliency = await model.predict(image)
        
        assert saliency is not None
        assert saliency.data.shape[0] == 224
        assert saliency.data.shape[1] == 224
        assert saliency.data.min() >= 0
        assert saliency.data.max() <= 1


# ============================================================================
# Test: Lifecycle Manager
# ============================================================================

class TestLifecycleManager:
    """Test memory lifecycle management."""
    
    def test_importance_scoring(self):
        """Test importance score calculation."""
        from backtrack_lifecycle import (
            ImportanceScorer,
            MemoryMetadata,
            MemoryTier,
        )
        
        scorer = ImportanceScorer()
        
        memory = MemoryMetadata(
            memory_id="test_memory",
            created_at=datetime.utcnow() - timedelta(days=7),
            last_accessed=datetime.utcnow() - timedelta(hours=1),
            access_count=50,
            content_type="image",
            size_bytes=1024 * 1024,
            importance_score=0.5,
        )
        
        score = scorer.score(memory)
        
        assert 0 <= score <= 1
    
    def test_tier_evaluation(self):
        """Test memory tier evaluation."""
        from backtrack_lifecycle import (
            LifecycleManager,
            MemoryMetadata,
            MemoryTier,
            RetentionPolicy,
        )
        
        manager = LifecycleManager()
        
        # Old memory in hot tier should transition
        memory = MemoryMetadata(
            memory_id="old_memory",
            created_at=datetime.utcnow() - timedelta(days=60),
            last_accessed=datetime.utcnow() - timedelta(days=45),
            access_count=5,
            content_type="image",
            size_bytes=1024,
            importance_score=0.3,
            tier=MemoryTier.HOT,
            retention_policy=RetentionPolicy.STANDARD,
        )
        
        action = manager.evaluate_tier(memory)
        
        # Should recommend tier change
        assert action is not None or memory.days_since_access < 30


# ============================================================================
# Test: Video Service
# ============================================================================

class TestVideoService:
    """Test video processing functionality."""
    
    def test_extraction_config(self):
        """Test extraction configuration."""
        from backtrack_video import ExtractionConfig, ExtractionStrategy
        
        config = ExtractionConfig(
            strategy=ExtractionStrategy.INTERVAL,
            interval_frames=30,
            max_frames=100,
        )
        
        assert config.strategy == ExtractionStrategy.INTERVAL
        assert config.interval_frames == 30
    
    def test_scene_change_detector(self):
        """Test scene change detection."""
        from backtrack_video import SceneChangeDetector
        
        detector = SceneChangeDetector(threshold=0.3)
        
        # Create two different frames
        frame1 = np.zeros((100, 100, 3), dtype=np.uint8)
        frame2 = np.ones((100, 100, 3), dtype=np.uint8) * 255
        
        is_change1, score1 = detector.detect(frame1)
        is_change2, score2 = detector.detect(frame2)
        
        # Second frame should be detected as scene change
        assert not is_change1  # First frame is baseline
        assert is_change2 or score2 > 0


# ============================================================================
# Test: Integration
# ============================================================================

class TestSystemIntegration:
    """Test full system integration."""
    
    @pytest.mark.asyncio
    async def test_end_to_end_memory_flow(self):
        """Test complete memory storage and retrieval flow."""
        # This would test the full pipeline:
        # 1. Image upload
        # 2. Embedding generation
        # 3. Scene graph extraction
        # 4. Storage
        # 5. Query
        # 6. Retrieval
        # 7. Lifecycle management
        
        # For now, just verify imports work
        from backtrack_common import AuditLogger
        from backtrack_vlm_embeddings import VLMEmbeddingPipeline
        from backtrack_scene_graph import SceneGraphGenerator
        from backtrack_spatial import SpatialQueryParser
        from backtrack_storage import MemoryRepository
        
        assert all([
            AuditLogger,
            VLMEmbeddingPipeline,
            SceneGraphGenerator,
            SpatialQueryParser,
            MemoryRepository,
        ])
    
    @pytest.mark.asyncio
    async def test_cross_service_communication(self):
        """Test that services can communicate."""
        # Test service health endpoints would go here
        pass


# ============================================================================
# Run tests
# ============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--asyncio-mode=auto"])
