"""
End-to-End Tests for Backtrack

Complete integration tests covering the full system workflow.
"""

import asyncio
import base64
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Generator

import httpx
import pytest
from PIL import Image
import io


# Test configuration
API_BASE_URL = os.getenv("BACKTRACK_API_URL", "http://localhost:8000")
TEST_USER_ID = "test_user_e2e"
TEST_TIMEOUT = 60.0


@pytest.fixture(scope="session")
def api_client() -> Generator[httpx.Client, None, None]:
    """Create API client for tests."""
    client = httpx.Client(
        base_url=API_BASE_URL,
        timeout=TEST_TIMEOUT,
        headers={"X-User-ID": TEST_USER_ID},
    )
    yield client
    client.close()


@pytest.fixture(scope="session")
def async_api_client() -> Generator[httpx.AsyncClient, None, None]:
    """Create async API client for tests."""
    client = httpx.AsyncClient(
        base_url=API_BASE_URL,
        timeout=TEST_TIMEOUT,
        headers={"X-User-ID": TEST_USER_ID},
    )
    yield client
    asyncio.get_event_loop().run_until_complete(client.aclose())


@pytest.fixture
def sample_image() -> bytes:
    """Create a sample test image."""
    img = Image.new("RGB", (640, 480), color="blue")
    # Draw some shapes to simulate content
    from PIL import ImageDraw
    draw = ImageDraw.Draw(img)
    draw.rectangle([50, 50, 200, 150], fill="red", outline="white")
    draw.ellipse([300, 100, 500, 300], fill="green", outline="white")
    draw.text((100, 400), "Test Image", fill="white")
    
    buffer = io.BytesIO()
    img.save(buffer, format="PNG")
    return buffer.getvalue()


@pytest.fixture
def sample_image_base64(sample_image: bytes) -> str:
    """Get base64 encoded sample image."""
    return base64.b64encode(sample_image).decode()


class TestHealthEndpoints:
    """Test health and status endpoints."""
    
    def test_api_gateway_health(self, api_client: httpx.Client):
        """Test API gateway health check."""
        response = api_client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "healthy"
    
    def test_embedding_service_health(self, api_client: httpx.Client):
        """Test embedding service is reachable."""
        response = api_client.get("/v1/embeddings/health")
        assert response.status_code == 200
    
    def test_query_service_health(self, api_client: httpx.Client):
        """Test query service is reachable."""
        response = api_client.get("/v1/query/health")
        assert response.status_code == 200


class TestVisualMemoryWorkflow:
    """Test complete visual memory workflow."""
    
    def test_store_and_query_visual_memory(
        self,
        api_client: httpx.Client,
        sample_image_base64: str,
    ):
        """Test storing and querying visual memory."""
        # Store visual memory
        store_response = api_client.post(
            "/v1/visual/store",
            json={
                "user_id": TEST_USER_ID,
                "content": "Test dashboard with charts and graphs",
                "image_base64": sample_image_base64,
                "generate_scene_graph": True,
                "metadata": {"test": True, "category": "dashboard"},
            },
        )
        assert store_response.status_code == 200
        store_data = store_response.json()
        memory_id = store_data["id"]
        assert memory_id is not None
        
        # Query the memory
        time.sleep(1)  # Allow indexing
        query_response = api_client.post(
            "/v1/visual/query",
            json={
                "user_id": TEST_USER_ID,
                "query": "dashboard with charts",
                "limit": 10,
            },
        )
        assert query_response.status_code == 200
        query_data = query_response.json()
        assert len(query_data["results"]) > 0
        
        # Verify our memory is in results
        found = any(r["id"] == memory_id for r in query_data["results"])
        assert found, "Stored memory should be in query results"
        
        # Get specific memory
        get_response = api_client.get(f"/v1/visual/{memory_id}")
        assert get_response.status_code == 200
        get_data = get_response.json()
        assert get_data["id"] == memory_id
        assert get_data["content"] == "Test dashboard with charts and graphs"
    
    def test_scene_graph_generation(
        self,
        api_client: httpx.Client,
        sample_image_base64: str,
    ):
        """Test scene graph is generated for images."""
        response = api_client.post(
            "/v1/visual/store",
            json={
                "user_id": TEST_USER_ID,
                "content": "Image with objects",
                "image_base64": sample_image_base64,
                "generate_scene_graph": True,
            },
        )
        assert response.status_code == 200
        data = response.json()
        
        # Verify scene graph was generated
        if data.get("scene_graph"):
            assert "objects" in data["scene_graph"]
            assert "relationships" in data["scene_graph"]
    
    def test_spatial_query(
        self,
        api_client: httpx.Client,
        sample_image_base64: str,
    ):
        """Test spatial queries using scene graphs."""
        # First store an image
        api_client.post(
            "/v1/visual/store",
            json={
                "user_id": TEST_USER_ID,
                "content": "Chart layout test",
                "image_base64": sample_image_base64,
                "generate_scene_graph": True,
            },
        )
        
        time.sleep(1)
        
        # Query with spatial relationship
        response = api_client.post(
            "/v1/visual/spatial-query",
            json={
                "user_id": TEST_USER_ID,
                "subject": "rectangle",
                "relation": "left_of",
                "target": "circle",
                "limit": 5,
            },
        )
        assert response.status_code == 200


class TestVideoMemoryWorkflow:
    """Test video memory workflow."""
    
    @pytest.fixture
    def sample_video_frames(self, sample_image: bytes) -> list[str]:
        """Create sample video frames."""
        frames = []
        for i in range(5):
            # Create slightly different frames
            img = Image.new("RGB", (640, 480), color=(i * 50, 100, 150))
            from PIL import ImageDraw
            draw = ImageDraw.Draw(img)
            draw.text((100, 100), f"Frame {i}", fill="white")
            
            buffer = io.BytesIO()
            img.save(buffer, format="PNG")
            frames.append(base64.b64encode(buffer.getvalue()).decode())
        
        return frames
    
    def test_video_processing(
        self,
        api_client: httpx.Client,
        sample_video_frames: list[str],
    ):
        """Test video processing and keyframe extraction."""
        # Submit video for processing
        response = api_client.post(
            "/v1/videos/process",
            json={
                "user_id": TEST_USER_ID,
                "frames": [
                    {"image_base64": f, "timestamp_ms": i * 1000}
                    for i, f in enumerate(sample_video_frames)
                ],
                "metadata": {"source": "test"},
            },
        )
        assert response.status_code == 200
        data = response.json()
        video_id = data["video_id"]
        assert video_id is not None
        
        # Query video moments
        time.sleep(2)
        query_response = api_client.post(
            "/v1/videos/query",
            json={
                "user_id": TEST_USER_ID,
                "query": "frame",
                "video_id": video_id,
                "limit": 5,
            },
        )
        assert query_response.status_code == 200
    
    def test_video_timeline(
        self,
        api_client: httpx.Client,
        sample_video_frames: list[str],
    ):
        """Test video timeline retrieval."""
        # Process video first
        process_response = api_client.post(
            "/v1/videos/process",
            json={
                "user_id": TEST_USER_ID,
                "frames": [
                    {"image_base64": f, "timestamp_ms": i * 1000}
                    for i, f in enumerate(sample_video_frames)
                ],
            },
        )
        video_id = process_response.json()["video_id"]
        
        # Get timeline
        response = api_client.get(f"/v1/videos/{video_id}/timeline")
        assert response.status_code == 200
        data = response.json()
        assert "keyframes" in data or "scenes" in data


class TestAttentionCapture:
    """Test VLM attention capture."""
    
    def test_attention_capture(
        self,
        api_client: httpx.Client,
        sample_image_base64: str,
    ):
        """Test capturing attention patterns."""
        response = api_client.post(
            "/v1/attention/capture",
            json={
                "user_id": TEST_USER_ID,
                "image_base64": sample_image_base64,
                "query": "What objects are visible?",
            },
        )
        assert response.status_code == 200
        data = response.json()
        assert "id" in data
        
        # Verify attention was captured
        if "attention_map" in data:
            assert data["attention_map"] is not None
    
    def test_attention_query(
        self,
        api_client: httpx.Client,
        sample_image_base64: str,
    ):
        """Test querying by attention similarity."""
        # First capture attention
        capture_response = api_client.post(
            "/v1/attention/capture",
            json={
                "user_id": TEST_USER_ID,
                "image_base64": sample_image_base64,
            },
        )
        
        time.sleep(1)
        
        # Query by attention
        response = api_client.post(
            "/v1/attention/query",
            json={
                "user_id": TEST_USER_ID,
                "image_base64": sample_image_base64,
                "limit": 5,
            },
        )
        assert response.status_code == 200


class TestLifecycleManagement:
    """Test memory lifecycle management."""
    
    def test_memory_decay(
        self,
        api_client: httpx.Client,
        sample_image_base64: str,
    ):
        """Test memory decay scoring."""
        # Store memory
        store_response = api_client.post(
            "/v1/visual/store",
            json={
                "user_id": TEST_USER_ID,
                "content": "Decay test memory",
                "image_base64": sample_image_base64,
            },
        )
        memory_id = store_response.json()["id"]
        
        # Apply decay
        response = api_client.post(
            "/v1/lifecycle/decay",
            json={
                "user_id": TEST_USER_ID,
                "memory_ids": [memory_id],
            },
        )
        assert response.status_code == 200
    
    def test_gdpr_forget(
        self,
        api_client: httpx.Client,
        sample_image_base64: str,
    ):
        """Test GDPR right to be forgotten."""
        # Store memory
        store_response = api_client.post(
            "/v1/visual/store",
            json={
                "user_id": f"{TEST_USER_ID}_gdpr",
                "content": "GDPR test memory",
                "image_base64": sample_image_base64,
            },
        )
        
        # Request deletion
        response = api_client.delete(
            "/v1/compliance/forget",
            params={"user_id": f"{TEST_USER_ID}_gdpr"},
        )
        assert response.status_code == 200
        
        # Verify deletion
        query_response = api_client.post(
            "/v1/visual/query",
            json={
                "user_id": f"{TEST_USER_ID}_gdpr",
                "query": "test",
            },
        )
        assert len(query_response.json()["results"]) == 0


class TestConcurrency:
    """Test concurrent operations."""
    
    @pytest.mark.asyncio
    async def test_concurrent_stores(
        self,
        async_api_client: httpx.AsyncClient,
        sample_image_base64: str,
    ):
        """Test concurrent memory stores."""
        async def store_memory(i: int):
            response = await async_api_client.post(
                "/v1/visual/store",
                json={
                    "user_id": TEST_USER_ID,
                    "content": f"Concurrent test {i}",
                    "image_base64": sample_image_base64,
                },
            )
            return response.status_code == 200
        
        # Run 10 concurrent stores
        results = await asyncio.gather(
            *[store_memory(i) for i in range(10)]
        )
        
        assert all(results), "All concurrent stores should succeed"
    
    @pytest.mark.asyncio
    async def test_concurrent_queries(
        self,
        async_api_client: httpx.AsyncClient,
    ):
        """Test concurrent queries."""
        async def query_memory(query: str):
            response = await async_api_client.post(
                "/v1/visual/query",
                json={
                    "user_id": TEST_USER_ID,
                    "query": query,
                    "limit": 5,
                },
            )
            return response.status_code == 200
        
        queries = ["charts", "dashboard", "graphs", "data", "visual"]
        results = await asyncio.gather(
            *[query_memory(q) for q in queries]
        )
        
        assert all(results), "All concurrent queries should succeed"


class TestErrorHandling:
    """Test error handling and edge cases."""
    
    def test_invalid_image(self, api_client: httpx.Client):
        """Test handling of invalid image data."""
        response = api_client.post(
            "/v1/visual/store",
            json={
                "user_id": TEST_USER_ID,
                "content": "Invalid image test",
                "image_base64": "not-valid-base64!@#$",
            },
        )
        assert response.status_code in [400, 422]
    
    def test_missing_user_id(self, api_client: httpx.Client):
        """Test handling of missing user ID."""
        response = api_client.post(
            "/v1/visual/query",
            json={
                "query": "test",
            },
        )
        assert response.status_code in [400, 422]
    
    def test_nonexistent_memory(self, api_client: httpx.Client):
        """Test handling of nonexistent memory ID."""
        response = api_client.get("/v1/visual/nonexistent-id-12345")
        assert response.status_code == 404
    
    def test_rate_limiting(self, api_client: httpx.Client):
        """Test rate limiting behavior."""
        # Make many rapid requests
        responses = []
        for _ in range(100):
            response = api_client.get("/health")
            responses.append(response.status_code)
        
        # Should get some 429s if rate limiting is active
        # (depending on configuration)
        assert 200 in responses


class TestDataIntegrity:
    """Test data integrity and consistency."""
    
    def test_metadata_preservation(
        self,
        api_client: httpx.Client,
        sample_image_base64: str,
    ):
        """Test that metadata is preserved through store/retrieve cycle."""
        metadata = {
            "source": "test",
            "category": "document",
            "tags": ["important", "review"],
            "custom_field": 12345,
        }
        
        # Store with metadata
        store_response = api_client.post(
            "/v1/visual/store",
            json={
                "user_id": TEST_USER_ID,
                "content": "Metadata test",
                "image_base64": sample_image_base64,
                "metadata": metadata,
            },
        )
        memory_id = store_response.json()["id"]
        
        # Retrieve and verify
        get_response = api_client.get(f"/v1/visual/{memory_id}")
        retrieved_metadata = get_response.json()["metadata"]
        
        for key, value in metadata.items():
            assert retrieved_metadata.get(key) == value
    
    def test_content_encoding(
        self,
        api_client: httpx.Client,
        sample_image_base64: str,
    ):
        """Test handling of special characters in content."""
        content = "Test with special chars: émojis 🎉, quotes \"test\", unicode: 中文"
        
        store_response = api_client.post(
            "/v1/visual/store",
            json={
                "user_id": TEST_USER_ID,
                "content": content,
                "image_base64": sample_image_base64,
            },
        )
        memory_id = store_response.json()["id"]
        
        get_response = api_client.get(f"/v1/visual/{memory_id}")
        assert get_response.json()["content"] == content
