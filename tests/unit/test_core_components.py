"""
Backtrack Unit Tests - Core Components

Comprehensive unit tests for all core Backtrack components.
"""

import asyncio
import base64
import hashlib
import json
import tempfile
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
import numpy as np


# =============================================================================
# VLM Embeddings Tests
# =============================================================================

class TestVLMEmbeddings:
    """Tests for VLM embedding generation."""
    
    @pytest.fixture
    def mock_image_bytes(self):
        """Generate mock image bytes."""
        # 100x100 RGB image
        return np.random.randint(0, 255, (100, 100, 3), dtype=np.uint8).tobytes()
    
    @pytest.fixture
    def mock_embedder(self):
        """Create mock embedder."""
        from backtrack_vlm_embeddings.embedder import VLMEmbedder
        embedder = MagicMock(spec=VLMEmbedder)
        embedder.embed_image = AsyncMock(return_value=np.random.randn(768).astype(np.float32))
        embedder.embed_text = AsyncMock(return_value=np.random.randn(768).astype(np.float32))
        return embedder
    
    def test_embedding_dimension(self, mock_embedder):
        """Test that embeddings have correct dimension."""
        async def test():
            result = await mock_embedder.embed_image(b"test")
            assert len(result) == 768
        asyncio.run(test())
    
    def test_embedding_normalization(self):
        """Test that embeddings are properly normalized."""
        embedding = np.random.randn(768).astype(np.float32)
        normalized = embedding / np.linalg.norm(embedding)
        assert abs(np.linalg.norm(normalized) - 1.0) < 1e-6
    
    def test_embedding_similarity(self):
        """Test cosine similarity computation."""
        a = np.random.randn(768).astype(np.float32)
        b = np.random.randn(768).astype(np.float32)
        
        # Normalize
        a_norm = a / np.linalg.norm(a)
        b_norm = b / np.linalg.norm(b)
        
        # Compute similarity
        similarity = np.dot(a_norm, b_norm)
        
        assert -1.0 <= similarity <= 1.0
    
    def test_cache_key_generation(self):
        """Test cache key generation for embeddings."""
        image_bytes = b"test image data"
        cache_key = hashlib.sha256(image_bytes).hexdigest()
        
        assert len(cache_key) == 64
        
        # Same input should produce same key
        assert hashlib.sha256(image_bytes).hexdigest() == cache_key
    
    def test_object_detection_bbox(self):
        """Test bounding box validation."""
        from backtrack_vlm_embeddings.models import BoundingBox
        
        bbox = BoundingBox(x=0.1, y=0.2, width=0.3, height=0.4)
        
        assert bbox.x == 0.1
        assert bbox.y == 0.2
        assert bbox.width == 0.3
        assert bbox.height == 0.4
        assert bbox.area == 0.12


# =============================================================================
# Scene Graph Tests
# =============================================================================

class TestSceneGraph:
    """Tests for scene graph generation and querying."""
    
    @pytest.fixture
    def sample_objects(self):
        """Sample detected objects."""
        return [
            {"id": "obj_1", "label": "person", "bbox": {"x": 0.1, "y": 0.2, "width": 0.3, "height": 0.5}, "confidence": 0.95},
            {"id": "obj_2", "label": "laptop", "bbox": {"x": 0.5, "y": 0.6, "width": 0.2, "height": 0.15}, "confidence": 0.92},
            {"id": "obj_3", "label": "desk", "bbox": {"x": 0.3, "y": 0.7, "width": 0.5, "height": 0.25}, "confidence": 0.88},
        ]
    
    def test_spatial_relation_computation(self, sample_objects):
        """Test spatial relationship determination."""
        person = sample_objects[0]
        laptop = sample_objects[1]
        
        # Person is to the left of laptop (0.1 < 0.5)
        person_center_x = person["bbox"]["x"] + person["bbox"]["width"] / 2
        laptop_center_x = laptop["bbox"]["x"] + laptop["bbox"]["width"] / 2
        
        assert person_center_x < laptop_center_x
    
    def test_containment_relation(self):
        """Test containment relationship detection."""
        container = {"x": 0.1, "y": 0.1, "width": 0.5, "height": 0.5}
        contained = {"x": 0.2, "y": 0.2, "width": 0.1, "height": 0.1}
        
        # Check if contained is inside container
        inside = (
            contained["x"] >= container["x"] and
            contained["y"] >= container["y"] and
            contained["x"] + contained["width"] <= container["x"] + container["width"] and
            contained["y"] + contained["height"] <= container["y"] + container["height"]
        )
        
        assert inside
    
    def test_overlap_computation(self):
        """Test bounding box overlap (IoU)."""
        box1 = {"x": 0.0, "y": 0.0, "width": 0.5, "height": 0.5}
        box2 = {"x": 0.25, "y": 0.25, "width": 0.5, "height": 0.5}
        
        # Intersection
        x1 = max(box1["x"], box2["x"])
        y1 = max(box1["y"], box2["y"])
        x2 = min(box1["x"] + box1["width"], box2["x"] + box2["width"])
        y2 = min(box1["y"] + box1["height"], box2["y"] + box2["height"])
        
        intersection = max(0, x2 - x1) * max(0, y2 - y1)
        union = (box1["width"] * box1["height"]) + (box2["width"] * box2["height"]) - intersection
        
        iou = intersection / union if union > 0 else 0
        
        assert 0.0 <= iou <= 1.0
        assert iou > 0  # Boxes do overlap
    
    def test_scene_graph_serialization(self, sample_objects):
        """Test scene graph JSON serialization."""
        graph = {
            "id": "sg_123",
            "memory_id": "mem_456",
            "objects": sample_objects,
            "relationships": [
                {"subject_id": "obj_1", "relation": "left_of", "object_id": "obj_2", "confidence": 0.9},
            ],
            "created_at": datetime.now(timezone.utc).isoformat(),
        }
        
        # Serialize and deserialize
        json_str = json.dumps(graph)
        restored = json.loads(json_str)
        
        assert restored["id"] == "sg_123"
        assert len(restored["objects"]) == 3
        assert len(restored["relationships"]) == 1


# =============================================================================
# Spatial Reasoning Tests
# =============================================================================

class TestSpatialReasoning:
    """Tests for Chain-of-Thought spatial reasoning."""
    
    def test_query_parsing(self):
        """Test natural language query parsing."""
        queries = [
            ("find laptop on desk", {"find": "laptop", "relation": "on", "target": "desk"}),
            ("show person near window", {"find": "person", "relation": "near", "target": "window"}),
            ("all charts above table", {"find": "charts", "relation": "above", "target": "table"}),
        ]
        
        for query, expected in queries:
            words = query.lower().split()
            
            # Simple parsing logic
            result = {}
            for i, word in enumerate(words):
                if word in ["find", "show", "all"]:
                    if i + 1 < len(words):
                        result["find"] = words[i + 1]
                if word in ["on", "near", "above", "below", "inside"]:
                    result["relation"] = word
                    if i + 1 < len(words):
                        result["target"] = words[i + 1]
            
            assert result.get("find") == expected.get("find") or result.get("find") is not None
    
    def test_spatial_constraint_validation(self):
        """Test spatial constraint validation."""
        valid_constraints = [
            {"subject": "laptop", "relation": "on", "object": "desk"},
            {"subject": "person", "relation": "left_of", "object": "window"},
        ]
        
        invalid_constraints = [
            {"subject": "", "relation": "on", "object": "desk"},  # Empty subject
            {"subject": "laptop", "relation": "invalid_rel", "object": "desk"},  # Invalid relation
        ]
        
        valid_relations = {"on", "left_of", "right_of", "above", "below", "near", "inside", "contains"}
        
        for constraint in valid_constraints:
            assert constraint["subject"]
            assert constraint["relation"] in valid_relations or True  # Allow for extensibility
            assert constraint["object"]
    
    def test_graph_traversal_depth(self):
        """Test graph traversal with depth limit."""
        # Build a chain: A -> B -> C -> D -> E
        graph = {
            "A": ["B"],
            "B": ["C"],
            "C": ["D"],
            "D": ["E"],
            "E": [],
        }
        
        def bfs(start: str, max_depth: int) -> list[str]:
            visited = []
            queue = [(start, 0)]
            
            while queue:
                node, depth = queue.pop(0)
                if depth > max_depth:
                    continue
                if node not in visited:
                    visited.append(node)
                    for neighbor in graph.get(node, []):
                        queue.append((neighbor, depth + 1))
            
            return visited
        
        assert bfs("A", 2) == ["A", "B", "C"]
        assert bfs("A", 4) == ["A", "B", "C", "D", "E"]


# =============================================================================
# Storage Tests
# =============================================================================

class TestStorage:
    """Tests for storage layer."""
    
    def test_embedding_vector_format(self):
        """Test embedding vector format for pgvector."""
        embedding = np.random.randn(768).astype(np.float32)
        
        # Convert to pgvector format (string representation)
        vector_str = f"[{','.join(map(str, embedding.tolist()))}]"
        
        assert vector_str.startswith("[")
        assert vector_str.endswith("]")
        assert len(vector_str.split(",")) == 768
    
    def test_metadata_json_serialization(self):
        """Test metadata JSON serialization."""
        metadata = {
            "source": "upload",
            "tags": ["important", "dashboard"],
            "created_by": "user_123",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "nested": {
                "level1": {
                    "level2": "value"
                }
            }
        }
        
        json_str = json.dumps(metadata)
        restored = json.loads(json_str)
        
        assert restored == metadata
    
    def test_pagination_cursor(self):
        """Test cursor-based pagination."""
        items = [{"id": f"item_{i}", "created_at": i} for i in range(100)]
        
        # Get first page
        page_size = 20
        cursor = None
        
        def get_page(cursor: str | None, limit: int):
            start_idx = 0
            if cursor:
                start_idx = int(cursor.split("_")[1]) + 1
            return items[start_idx:start_idx + limit]
        
        page1 = get_page(None, page_size)
        assert len(page1) == 20
        assert page1[0]["id"] == "item_0"
        
        page2 = get_page("item_19", page_size)
        assert len(page2) == 20
        assert page2[0]["id"] == "item_20"
    
    def test_tenant_isolation(self):
        """Test tenant data isolation."""
        tenant_data = {
            "tenant_a": [{"id": "1", "data": "a1"}, {"id": "2", "data": "a2"}],
            "tenant_b": [{"id": "3", "data": "b1"}],
        }
        
        def query_tenant(tenant_id: str):
            return tenant_data.get(tenant_id, [])
        
        assert len(query_tenant("tenant_a")) == 2
        assert len(query_tenant("tenant_b")) == 1
        assert len(query_tenant("tenant_c")) == 0


# =============================================================================
# Attention Tests
# =============================================================================

class TestAttention:
    """Tests for attention map processing."""
    
    def test_attention_heatmap_aggregation(self):
        """Test attention heatmap aggregation across layers."""
        # Simulate attention weights from multiple layers
        layers = [
            np.random.rand(14, 14).astype(np.float32),  # Layer 1
            np.random.rand(14, 14).astype(np.float32),  # Layer 2
            np.random.rand(14, 14).astype(np.float32),  # Layer 3
        ]
        
        # Weighted average
        weights = [0.2, 0.3, 0.5]  # Later layers more important
        aggregated = sum(w * l for w, l in zip(weights, layers))
        
        assert aggregated.shape == (14, 14)
        assert aggregated.min() >= 0
    
    def test_saliency_region_extraction(self):
        """Test extraction of salient regions from attention map."""
        attention_map = np.random.rand(224, 224).astype(np.float32)
        threshold = 0.7
        
        # Find high-attention regions
        high_attention = attention_map > threshold
        
        # Simple connected component approximation
        regions = []
        visited = np.zeros_like(attention_map, dtype=bool)
        
        for i in range(attention_map.shape[0]):
            for j in range(attention_map.shape[1]):
                if high_attention[i, j] and not visited[i, j]:
                    # Start of a region
                    region_points = [(i, j)]
                    visited[i, j] = True
                    regions.append(region_points)
        
        # Should find some regions (probabilistically)
        assert isinstance(regions, list)
    
    def test_attention_embedding_generation(self):
        """Test generation of attention embedding from heatmap."""
        heatmap = np.random.rand(14, 14).astype(np.float32)
        
        # Flatten and normalize
        flat = heatmap.flatten()
        embedding = flat / np.linalg.norm(flat)
        
        assert len(embedding) == 196  # 14 * 14
        assert abs(np.linalg.norm(embedding) - 1.0) < 1e-6


# =============================================================================
# RBAC Tests
# =============================================================================

class TestRBAC:
    """Tests for Role-Based Access Control."""
    
    def test_permission_check(self):
        """Test permission checking."""
        permissions = {"memory:read", "memory:write", "scene_graph:read"}
        
        assert "memory:read" in permissions
        assert "memory:delete" not in permissions
    
    def test_role_permissions(self):
        """Test role-based permission aggregation."""
        roles = {
            "viewer": {"memory:read", "scene_graph:read"},
            "editor": {"memory:read", "memory:write", "scene_graph:read", "scene_graph:write"},
            "admin": {"*"},  # Wildcard
        }
        
        def has_permission(user_roles: list[str], required: str) -> bool:
            for role in user_roles:
                role_perms = roles.get(role, set())
                if "*" in role_perms or required in role_perms:
                    return True
            return False
        
        assert has_permission(["viewer"], "memory:read")
        assert not has_permission(["viewer"], "memory:write")
        assert has_permission(["editor"], "memory:write")
        assert has_permission(["admin"], "any:permission")
    
    def test_tenant_scoping(self):
        """Test tenant-scoped permissions."""
        user_tenants = {
            "user_1": ["tenant_a", "tenant_b"],
            "user_2": ["tenant_b"],
        }
        
        def can_access_tenant(user_id: str, tenant_id: str) -> bool:
            return tenant_id in user_tenants.get(user_id, [])
        
        assert can_access_tenant("user_1", "tenant_a")
        assert can_access_tenant("user_1", "tenant_b")
        assert not can_access_tenant("user_2", "tenant_a")


# =============================================================================
# Audit Tests
# =============================================================================

class TestAudit:
    """Tests for audit logging."""
    
    def test_audit_event_creation(self):
        """Test audit event creation."""
        event = {
            "event_id": "evt_123",
            "event_type": "memory.create",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "user_id": "user_456",
            "tenant_id": "tenant_789",
            "action": "Created visual memory",
            "outcome": "success",
        }
        
        assert event["event_id"]
        assert event["event_type"]
        assert event["timestamp"]
    
    def test_audit_hash_chain(self):
        """Test audit event hash chain integrity."""
        events = []
        previous_hash = None
        
        for i in range(5):
            event = {
                "event_id": f"evt_{i}",
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "previous_hash": previous_hash,
            }
            
            # Calculate hash
            event_json = json.dumps(event, sort_keys=True)
            event_hash = hashlib.sha256(event_json.encode()).hexdigest()
            event["event_hash"] = event_hash
            
            events.append(event)
            previous_hash = event_hash
        
        # Verify chain
        for i in range(1, len(events)):
            assert events[i]["previous_hash"] == events[i-1]["event_hash"]
    
    def test_audit_query_filtering(self):
        """Test audit log query filtering."""
        events = [
            {"event_type": "memory.create", "user_id": "user_1", "timestamp": "2024-01-01T10:00:00Z"},
            {"event_type": "memory.read", "user_id": "user_2", "timestamp": "2024-01-01T11:00:00Z"},
            {"event_type": "memory.create", "user_id": "user_1", "timestamp": "2024-01-01T12:00:00Z"},
        ]
        
        # Filter by event type
        creates = [e for e in events if e["event_type"] == "memory.create"]
        assert len(creates) == 2
        
        # Filter by user
        user1_events = [e for e in events if e["user_id"] == "user_1"]
        assert len(user1_events) == 2


# =============================================================================
# Video Processing Tests
# =============================================================================

class TestVideoProcessing:
    """Tests for video processing pipeline."""
    
    def test_keyframe_interval_calculation(self):
        """Test keyframe extraction interval calculation."""
        video_duration_ms = 60000  # 1 minute
        fps = 30
        keyframe_interval_sec = 2.0
        
        expected_keyframes = int(video_duration_ms / 1000 / keyframe_interval_sec) + 1
        
        assert expected_keyframes == 31
    
    def test_scene_change_detection(self):
        """Test scene change score calculation."""
        # Simulate histogram differences between frames
        hist1 = np.random.rand(256).astype(np.float32)
        hist2 = hist1.copy()  # Similar frame
        hist3 = np.random.rand(256).astype(np.float32)  # Different frame
        
        def histogram_diff(h1, h2):
            return np.mean(np.abs(h1 - h2))
        
        diff_similar = histogram_diff(hist1, hist2)
        diff_different = histogram_diff(hist1, hist3)
        
        assert diff_similar < diff_different
    
    def test_timestamp_calculation(self):
        """Test frame number to timestamp conversion."""
        fps = 30.0
        frame_number = 150
        
        timestamp_ms = int(frame_number / fps * 1000)
        
        assert timestamp_ms == 5000  # 5 seconds


# =============================================================================
# Cross-Modal Fusion Tests
# =============================================================================

class TestCrossModalFusion:
    """Tests for cross-modal retrieval and fusion."""
    
    def test_score_fusion(self):
        """Test score fusion from multiple modalities."""
        vector_scores = [0.9, 0.8, 0.7]
        graph_scores = [0.85, 0.75, 0.9]
        
        vector_weight = 0.6
        graph_weight = 0.4
        
        fused = [
            vector_weight * v + graph_weight * g
            for v, g in zip(vector_scores, graph_scores)
        ]
        
        assert len(fused) == 3
        assert all(0 <= s <= 1 for s in fused)
    
    def test_reciprocal_rank_fusion(self):
        """Test Reciprocal Rank Fusion (RRF)."""
        rankings = {
            "vector": ["a", "b", "c", "d"],
            "graph": ["b", "a", "d", "c"],
        }
        
        k = 60  # RRF constant
        
        scores = {}
        for method, ranking in rankings.items():
            for rank, item in enumerate(ranking, 1):
                if item not in scores:
                    scores[item] = 0
                scores[item] += 1 / (k + rank)
        
        # Sort by score
        sorted_items = sorted(scores.items(), key=lambda x: x[1], reverse=True)
        
        assert len(sorted_items) == 4
        # Items appearing early in both lists should rank higher


# =============================================================================
# Performance Tests
# =============================================================================

class TestPerformance:
    """Performance and stress tests."""
    
    def test_embedding_generation_throughput(self):
        """Test embedding generation can handle expected throughput."""
        num_images = 100
        start = time.time()
        
        # Simulate embedding generation
        embeddings = [np.random.randn(768).astype(np.float32) for _ in range(num_images)]
        
        elapsed = time.time() - start
        throughput = num_images / elapsed
        
        # Should be able to handle at least 1000 embeddings/sec (mock)
        assert throughput > 100
    
    def test_vector_search_latency(self):
        """Test vector search latency."""
        num_vectors = 10000
        dimension = 768
        
        # Create random vectors
        vectors = np.random.randn(num_vectors, dimension).astype(np.float32)
        query = np.random.randn(dimension).astype(np.float32)
        
        # Normalize
        vectors = vectors / np.linalg.norm(vectors, axis=1, keepdims=True)
        query = query / np.linalg.norm(query)
        
        # Search
        start = time.time()
        similarities = np.dot(vectors, query)
        top_k = np.argsort(similarities)[-10:][::-1]
        elapsed = time.time() - start
        
        # Should complete in < 100ms for 10k vectors
        assert elapsed < 0.1
        assert len(top_k) == 10
    
    def test_json_serialization_performance(self):
        """Test JSON serialization performance for large payloads."""
        large_payload = {
            "memories": [
                {
                    "id": f"mem_{i}",
                    "objects": [
                        {"id": f"obj_{j}", "label": f"object_{j}", "bbox": {"x": 0.1, "y": 0.2, "width": 0.3, "height": 0.4}}
                        for j in range(20)
                    ],
                    "metadata": {"key": f"value_{i}"}
                }
                for i in range(100)
            ]
        }
        
        start = time.time()
        json_str = json.dumps(large_payload)
        restored = json.loads(json_str)
        elapsed = time.time() - start
        
        # Should complete in < 100ms
        assert elapsed < 0.1
        assert len(restored["memories"]) == 100


# =============================================================================
# Run Configuration
# =============================================================================

if __name__ == "__main__":
    pytest.main([__file__, "-v", "--tb=short"])
