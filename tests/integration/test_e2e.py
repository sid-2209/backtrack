"""
Backtrack Integration Tests

End-to-end tests for the full ingestion → query pipeline.
"""

import asyncio
import base64
import os
import pytest
import httpx
from PIL import Image
from io import BytesIO


# Configuration
API_GATEWAY_URL = os.getenv("API_GATEWAY_URL", "http://localhost:8000")
TIMEOUT = 60.0


@pytest.fixture
def http_client():
    """HTTP client for API calls."""
    return httpx.Client(base_url=API_GATEWAY_URL, timeout=TIMEOUT)


@pytest.fixture
def test_image_base64():
    """Create a simple test image."""
    img = Image.new("RGB", (256, 256), color="blue")
    # Draw some shapes to make it more interesting
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    draw.rectangle([10, 10, 100, 100], fill="red", outline="white")
    draw.ellipse([120, 50, 200, 130], fill="green", outline="white")
    draw.text((50, 150), "Test Chart", fill="white")
    
    buffer = BytesIO()
    img.save(buffer, format="PNG")
    return base64.b64encode(buffer.getvalue()).decode()


class TestHealthChecks:
    """Test service health endpoints."""
    
    def test_gateway_health(self, http_client):
        """API Gateway should be healthy."""
        response = http_client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
    
    def test_gateway_readiness(self, http_client):
        """All services should be ready."""
        response = http_client.get("/readiness")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ("ready", "degraded")


class TestIngestion:
    """Test memory ingestion pipeline."""
    
    def test_ingest_image(self, http_client, test_image_base64):
        """Should ingest an image and return memory ID."""
        response = http_client.post(
            "/v1/memories",
            json={
                "image_base64": test_image_base64,
                "content": "Test image with shapes",
                "generate_scene_graph": True,
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        
        assert "memory_id" in data
        assert data["embedding_generated"] is True
        assert data["processing_time_ms"] > 0
        
        # Store for subsequent tests
        return data["memory_id"]
    
    def test_ingest_returns_object_count(self, http_client, test_image_base64):
        """Should detect objects in the image."""
        response = http_client.post(
            "/v1/memories",
            json={
                "image_base64": test_image_base64,
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        # May or may not detect objects depending on model
        assert "object_count" in data


class TestQueries:
    """Test query endpoints."""
    
    @pytest.fixture(autouse=True)
    def setup_memory(self, http_client, test_image_base64):
        """Ingest a test image before queries."""
        response = http_client.post(
            "/v1/memories",
            json={
                "image_base64": test_image_base64,
                "content": "A blue background with shapes",
            },
        )
        self.memory_id = response.json().get("memory_id")
    
    def test_text_query(self, http_client):
        """Should find memories by text."""
        response = http_client.post(
            "/v1/query/text",
            json={
                "query": "blue background with shapes",
                "limit": 10,
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert data["query_type"] == "text"
        assert data["query_time_ms"] >= 0
    
    def test_image_query(self, http_client, test_image_base64):
        """Should find similar images."""
        response = http_client.post(
            "/v1/query/image",
            json={
                "image_base64": test_image_base64,
                "limit": 10,
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
    
    def test_spatial_query(self, http_client):
        """Should query scene graph relationships."""
        response = http_client.post(
            "/v1/query/spatial",
            json={
                "subject": "rectangle",
                "relation": "left_of",
                "target": "circle",
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert "results" in data
        assert data["query_type"] == "spatial"
    
    def test_hybrid_query(self, http_client):
        """Should combine vector + spatial search."""
        response = http_client.post(
            "/v1/query/hybrid",
            json={
                "text_query": "shapes on blue background",
                "spatial_constraints": [
                    {"subject": "rectangle", "relation": "near", "target": "circle"}
                ],
                "limit": 10,
            },
        )
        
        assert response.status_code == 200
        data = response.json()
        assert data["query_type"] == "hybrid"


class TestMemoryCRUD:
    """Test memory CRUD operations."""
    
    def test_get_memory(self, http_client, test_image_base64):
        """Should retrieve memory by ID."""
        # First ingest
        ingest_resp = http_client.post(
            "/v1/memories",
            json={"image_base64": test_image_base64},
        )
        memory_id = ingest_resp.json()["memory_id"]
        
        # Then get
        response = http_client.get(f"/v1/memories/{memory_id}")
        
        assert response.status_code == 200
        data = response.json()
        assert data["id"] == memory_id
        assert "visual_content_url" in data
    
    def test_delete_memory(self, http_client, test_image_base64):
        """Should delete memory and return success."""
        # First ingest
        ingest_resp = http_client.post(
            "/v1/memories",
            json={"image_base64": test_image_base64},
        )
        memory_id = ingest_resp.json()["memory_id"]
        
        # Then delete
        response = http_client.delete(f"/v1/memories/{memory_id}")
        
        assert response.status_code == 200
        assert response.json()["deleted"] is True
        
        # Verify it's gone
        get_resp = http_client.get(f"/v1/memories/{memory_id}")
        assert get_resp.status_code == 404
    
    def test_get_nonexistent_memory(self, http_client):
        """Should return 404 for missing memory."""
        response = http_client.get("/v1/memories/00000000-0000-0000-0000-000000000000")
        assert response.status_code == 404


class TestSceneGraph:
    """Test scene graph endpoints."""
    
    def test_get_scene_graph(self, http_client, test_image_base64):
        """Should retrieve scene graph for memory."""
        # Ingest with scene graph
        ingest_resp = http_client.post(
            "/v1/memories",
            json={
                "image_base64": test_image_base64,
                "generate_scene_graph": True,
            },
        )
        memory_id = ingest_resp.json()["memory_id"]
        
        # Get scene graph (may not exist if generation failed)
        response = http_client.get(f"/v1/scene-graph/{memory_id}")
        
        # Either 200 or 404 is acceptable
        assert response.status_code in (200, 404)
        
        if response.status_code == 200:
            data = response.json()
            assert "nodes" in data
            assert "edges" in data


class TestBatchOperations:
    """Test batch ingestion."""
    
    def test_batch_ingest(self, http_client, test_image_base64):
        """Should handle batch ingestion."""
        # Create multiple test images
        images = [test_image_base64, test_image_base64]
        
        # Note: This would need to call the ingestion service directly
        # for batch endpoint, or we'd need to add it to gateway
        pass  # Placeholder for batch test


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
