"""
Backtrack End-to-End Integration Test Suite

This test suite validates the complete VLM memory pipeline from ingestion to retrieval.
It tests all critical paths and ensures enterprise-grade quality standards.
"""

import asyncio
import os
import time
import uuid
from dataclasses import dataclass
from typing import Any, Optional

import httpx
import pytest
from PIL import Image
import numpy as np

# Configuration
API_GATEWAY_URL = os.getenv("BACKTRACK_API_URL", "http://localhost:8000")
EMBEDDING_SERVICE_URL = os.getenv("EMBEDDING_SERVICE_URL", "http://localhost:8001")
QUERY_SERVICE_URL = os.getenv("QUERY_SERVICE_URL", "http://localhost:8002")
SCENE_GRAPH_SERVICE_URL = os.getenv("SCENE_GRAPH_SERVICE_URL", "http://localhost:8003")
VIDEO_SERVICE_URL = os.getenv("VIDEO_SERVICE_URL", "http://localhost:8004")
VECTOR_ENGINE_URL = os.getenv("VECTOR_ENGINE_URL", "http://localhost:8082")

# Performance thresholds (SLA)
EMBEDDING_LATENCY_P99_MS = 20
QUERY_LATENCY_P99_MS = 100
SCENE_GRAPH_LATENCY_P99_MS = 150
CROSS_MODAL_RECALL_10 = 0.90


@dataclass
class TestResult:
    """Test execution result."""
    name: str
    passed: bool
    duration_ms: float
    error: Optional[str] = None
    metrics: Optional[dict] = None


class BacktrackE2ETest:
    """End-to-end test suite for Backtrack."""

    def __init__(self):
        self.client = httpx.AsyncClient(timeout=60.0)
        self.agent_id = f"test-agent-{uuid.uuid4().hex[:8]}"
        self.results: list[TestResult] = []

    async def cleanup(self):
        """Clean up test resources."""
        await self.client.aclose()

    def _create_test_image(self, width: int = 640, height: int = 480) -> bytes:
        """Create a test image with objects."""
        # Create a simple test image
        img = Image.new('RGB', (width, height), color='white')
        pixels = img.load()
        
        # Add some simple shapes
        for x in range(100, 200):
            for y in range(100, 200):
                pixels[x, y] = (255, 0, 0)  # Red square
        
        for x in range(300, 400):
            for y in range(200, 300):
                pixels[x, y] = (0, 255, 0)  # Green square
        
        import io
        buffer = io.BytesIO()
        img.save(buffer, format='PNG')
        return buffer.getvalue()

    async def test_health_check(self) -> TestResult:
        """Test all service health endpoints."""
        start = time.time()
        try:
            services = [
                ("api-gateway", API_GATEWAY_URL),
                ("embedding", EMBEDDING_SERVICE_URL),
                ("query", QUERY_SERVICE_URL),
                ("scene-graph", SCENE_GRAPH_SERVICE_URL),
                ("video", VIDEO_SERVICE_URL),
                ("vector-engine", VECTOR_ENGINE_URL),
            ]
            
            healthy = []
            unhealthy = []
            
            for name, url in services:
                try:
                    resp = await self.client.get(f"{url}/health")
                    if resp.status_code == 200:
                        healthy.append(name)
                    else:
                        unhealthy.append(name)
                except Exception:
                    unhealthy.append(name)
            
            duration_ms = (time.time() - start) * 1000
            passed = len(unhealthy) == 0
            
            return TestResult(
                name="health_check",
                passed=passed,
                duration_ms=duration_ms,
                error=f"Unhealthy services: {unhealthy}" if unhealthy else None,
                metrics={"healthy": len(healthy), "unhealthy": len(unhealthy)}
            )
        except Exception as e:
            return TestResult(
                name="health_check",
                passed=False,
                duration_ms=(time.time() - start) * 1000,
                error=str(e)
            )

    async def test_embedding_generation(self) -> TestResult:
        """Test embedding generation for images."""
        start = time.time()
        try:
            image_data = self._create_test_image()
            
            # Test via API gateway
            resp = await self.client.post(
                f"{API_GATEWAY_URL}/v1/embed",
                files={"image": ("test.png", image_data, "image/png")},
                data={"model": "siglip2"}
            )
            
            duration_ms = (time.time() - start) * 1000
            
            if resp.status_code != 200:
                return TestResult(
                    name="embedding_generation",
                    passed=False,
                    duration_ms=duration_ms,
                    error=f"HTTP {resp.status_code}: {resp.text}"
                )
            
            data = resp.json()
            embedding = data.get("embedding", [])
            
            # Validate embedding
            if len(embedding) != 1152:  # SigLIP 2 dimension
                return TestResult(
                    name="embedding_generation",
                    passed=False,
                    duration_ms=duration_ms,
                    error=f"Invalid embedding dimension: {len(embedding)}, expected 1152"
                )
            
            # Check latency SLA
            passed = duration_ms <= EMBEDDING_LATENCY_P99_MS * 5  # Allow 5x for cold start
            
            return TestResult(
                name="embedding_generation",
                passed=passed,
                duration_ms=duration_ms,
                metrics={"dimension": len(embedding), "latency_ms": duration_ms}
            )
        except Exception as e:
            return TestResult(
                name="embedding_generation",
                passed=False,
                duration_ms=(time.time() - start) * 1000,
                error=str(e)
            )

    async def test_memory_store_and_retrieve(self) -> TestResult:
        """Test storing and retrieving visual memories."""
        start = time.time()
        try:
            image_data = self._create_test_image()
            
            # Store memory
            store_resp = await self.client.post(
                f"{API_GATEWAY_URL}/v1/memories",
                files={"image": ("test.png", image_data, "image/png")},
                data={
                    "agent_id": self.agent_id,
                    "description": "Test scene with red and green squares",
                    "metadata": '{"test": true}'
                }
            )
            
            if store_resp.status_code not in [200, 201]:
                return TestResult(
                    name="memory_store_and_retrieve",
                    passed=False,
                    duration_ms=(time.time() - start) * 1000,
                    error=f"Store failed: HTTP {store_resp.status_code}"
                )
            
            memory_id = store_resp.json().get("memory_id")
            
            # Retrieve by ID
            get_resp = await self.client.get(
                f"{API_GATEWAY_URL}/v1/memories/{memory_id}"
            )
            
            if get_resp.status_code != 200:
                return TestResult(
                    name="memory_store_and_retrieve",
                    passed=False,
                    duration_ms=(time.time() - start) * 1000,
                    error=f"Retrieve failed: HTTP {get_resp.status_code}"
                )
            
            duration_ms = (time.time() - start) * 1000
            
            return TestResult(
                name="memory_store_and_retrieve",
                passed=True,
                duration_ms=duration_ms,
                metrics={"memory_id": memory_id, "latency_ms": duration_ms}
            )
        except Exception as e:
            return TestResult(
                name="memory_store_and_retrieve",
                passed=False,
                duration_ms=(time.time() - start) * 1000,
                error=str(e)
            )

    async def test_visual_similarity_query(self) -> TestResult:
        """Test visual similarity search."""
        start = time.time()
        try:
            # First, store a few test memories
            for i in range(3):
                image_data = self._create_test_image(640 + i * 10, 480 + i * 10)
                await self.client.post(
                    f"{API_GATEWAY_URL}/v1/memories",
                    files={"image": ("test.png", image_data, "image/png")},
                    data={
                        "agent_id": self.agent_id,
                        "description": f"Test image {i}",
                    }
                )
            
            # Query with similar image
            query_image = self._create_test_image()
            query_resp = await self.client.post(
                f"{API_GATEWAY_URL}/v1/query/visual",
                files={"image": ("query.png", query_image, "image/png")},
                data={
                    "agent_id": self.agent_id,
                    "top_k": 5,
                    "min_similarity": 0.5
                }
            )
            
            duration_ms = (time.time() - start) * 1000
            
            if query_resp.status_code != 200:
                return TestResult(
                    name="visual_similarity_query",
                    passed=False,
                    duration_ms=duration_ms,
                    error=f"Query failed: HTTP {query_resp.status_code}"
                )
            
            results = query_resp.json().get("results", [])
            
            # Should find at least one similar memory
            passed = len(results) > 0 and duration_ms <= QUERY_LATENCY_P99_MS * 5
            
            return TestResult(
                name="visual_similarity_query",
                passed=passed,
                duration_ms=duration_ms,
                metrics={
                    "results_count": len(results),
                    "top_score": results[0]["score"] if results else 0,
                    "latency_ms": duration_ms
                }
            )
        except Exception as e:
            return TestResult(
                name="visual_similarity_query",
                passed=False,
                duration_ms=(time.time() - start) * 1000,
                error=str(e)
            )

    async def test_text_to_visual_query(self) -> TestResult:
        """Test cross-modal text-to-visual query."""
        start = time.time()
        try:
            # Store a test memory first
            image_data = self._create_test_image()
            await self.client.post(
                f"{API_GATEWAY_URL}/v1/memories",
                files={"image": ("test.png", image_data, "image/png")},
                data={
                    "agent_id": self.agent_id,
                    "description": "A scene with colorful geometric shapes",
                }
            )
            
            # Query with text
            query_resp = await self.client.post(
                f"{API_GATEWAY_URL}/v1/query",
                json={
                    "agent_id": self.agent_id,
                    "query": "colorful shapes",
                    "top_k": 5
                }
            )
            
            duration_ms = (time.time() - start) * 1000
            
            if query_resp.status_code != 200:
                return TestResult(
                    name="text_to_visual_query",
                    passed=False,
                    duration_ms=duration_ms,
                    error=f"Query failed: HTTP {query_resp.status_code}"
                )
            
            results = query_resp.json().get("results", [])
            passed = len(results) > 0
            
            return TestResult(
                name="text_to_visual_query",
                passed=passed,
                duration_ms=duration_ms,
                metrics={
                    "results_count": len(results),
                    "latency_ms": duration_ms
                }
            )
        except Exception as e:
            return TestResult(
                name="text_to_visual_query",
                passed=False,
                duration_ms=(time.time() - start) * 1000,
                error=str(e)
            )

    async def test_spatial_reasoning_query(self) -> TestResult:
        """Test spatial reasoning capabilities."""
        start = time.time()
        try:
            # Store a memory with spatial context
            image_data = self._create_test_image()
            await self.client.post(
                f"{API_GATEWAY_URL}/v1/memories",
                files={"image": ("test.png", image_data, "image/png")},
                data={
                    "agent_id": self.agent_id,
                    "description": "Red square on the left, green square on the right",
                }
            )
            
            # Spatial query
            query_resp = await self.client.post(
                f"{API_GATEWAY_URL}/v1/query/spatial",
                json={
                    "agent_id": self.agent_id,
                    "query": "What is to the left of the green square?",
                    "top_k": 3
                }
            )
            
            duration_ms = (time.time() - start) * 1000
            
            if query_resp.status_code != 200:
                return TestResult(
                    name="spatial_reasoning_query",
                    passed=False,
                    duration_ms=duration_ms,
                    error=f"Query failed: HTTP {query_resp.status_code}"
                )
            
            data = query_resp.json()
            
            return TestResult(
                name="spatial_reasoning_query",
                passed=True,
                duration_ms=duration_ms,
                metrics={
                    "has_reasoning": "reasoning" in data,
                    "latency_ms": duration_ms
                }
            )
        except Exception as e:
            return TestResult(
                name="spatial_reasoning_query",
                passed=False,
                duration_ms=(time.time() - start) * 1000,
                error=str(e)
            )

    async def test_scene_graph_generation(self) -> TestResult:
        """Test scene graph generation."""
        start = time.time()
        try:
            image_data = self._create_test_image()
            
            resp = await self.client.post(
                f"{SCENE_GRAPH_SERVICE_URL}/v1/scene-graph",
                files={"image": ("test.png", image_data, "image/png")}
            )
            
            duration_ms = (time.time() - start) * 1000
            
            if resp.status_code != 200:
                return TestResult(
                    name="scene_graph_generation",
                    passed=False,
                    duration_ms=duration_ms,
                    error=f"Failed: HTTP {resp.status_code}"
                )
            
            data = resp.json()
            nodes = data.get("nodes", [])
            edges = data.get("edges", [])
            
            passed = len(nodes) > 0 and duration_ms <= SCENE_GRAPH_LATENCY_P99_MS * 3
            
            return TestResult(
                name="scene_graph_generation",
                passed=passed,
                duration_ms=duration_ms,
                metrics={
                    "nodes_count": len(nodes),
                    "edges_count": len(edges),
                    "latency_ms": duration_ms
                }
            )
        except Exception as e:
            return TestResult(
                name="scene_graph_generation",
                passed=False,
                duration_ms=(time.time() - start) * 1000,
                error=str(e)
            )

    async def test_vector_engine_operations(self) -> TestResult:
        """Test vector engine directly."""
        start = time.time()
        try:
            collection_name = f"test_{uuid.uuid4().hex[:8]}"
            
            # Create collection
            create_resp = await self.client.post(
                f"{VECTOR_ENGINE_URL}/collections",
                json={"name": collection_name, "dimension": 1152}
            )
            
            if create_resp.status_code not in [200, 201]:
                return TestResult(
                    name="vector_engine_operations",
                    passed=False,
                    duration_ms=(time.time() - start) * 1000,
                    error=f"Create collection failed: {create_resp.status_code}"
                )
            
            # Insert vectors
            vectors = np.random.randn(10, 1152).astype(np.float32).tolist()
            insert_resp = await self.client.post(
                f"{VECTOR_ENGINE_URL}/collections/{collection_name}/vectors",
                json={"vectors": vectors}
            )
            
            if insert_resp.status_code not in [200, 201]:
                return TestResult(
                    name="vector_engine_operations",
                    passed=False,
                    duration_ms=(time.time() - start) * 1000,
                    error=f"Insert failed: {insert_resp.status_code}"
                )
            
            # Search
            query = np.random.randn(1152).astype(np.float32).tolist()
            search_resp = await self.client.post(
                f"{VECTOR_ENGINE_URL}/collections/{collection_name}/search",
                json={"vector": query, "k": 5}
            )
            
            duration_ms = (time.time() - start) * 1000
            
            if search_resp.status_code != 200:
                return TestResult(
                    name="vector_engine_operations",
                    passed=False,
                    duration_ms=duration_ms,
                    error=f"Search failed: {search_resp.status_code}"
                )
            
            results = search_resp.json().get("results", [])
            
            # Cleanup
            await self.client.delete(f"{VECTOR_ENGINE_URL}/collections/{collection_name}")
            
            passed = len(results) == 5
            
            return TestResult(
                name="vector_engine_operations",
                passed=passed,
                duration_ms=duration_ms,
                metrics={
                    "results_count": len(results),
                    "latency_ms": duration_ms
                }
            )
        except Exception as e:
            return TestResult(
                name="vector_engine_operations",
                passed=False,
                duration_ms=(time.time() - start) * 1000,
                error=str(e)
            )

    async def test_concurrent_queries(self) -> TestResult:
        """Test concurrent query handling."""
        start = time.time()
        try:
            # Prepare test data
            image_data = self._create_test_image()
            await self.client.post(
                f"{API_GATEWAY_URL}/v1/memories",
                files={"image": ("test.png", image_data, "image/png")},
                data={"agent_id": self.agent_id, "description": "Concurrent test"}
            )
            
            # Send concurrent queries
            async def make_query():
                return await self.client.post(
                    f"{API_GATEWAY_URL}/v1/query",
                    json={
                        "agent_id": self.agent_id,
                        "query": "test",
                        "top_k": 3
                    }
                )
            
            tasks = [make_query() for _ in range(10)]
            responses = await asyncio.gather(*tasks, return_exceptions=True)
            
            duration_ms = (time.time() - start) * 1000
            
            successful = sum(1 for r in responses if isinstance(r, httpx.Response) and r.status_code == 200)
            failed = len(responses) - successful
            
            passed = successful >= 8  # Allow some failures
            
            return TestResult(
                name="concurrent_queries",
                passed=passed,
                duration_ms=duration_ms,
                metrics={
                    "successful": successful,
                    "failed": failed,
                    "total_latency_ms": duration_ms,
                    "avg_latency_ms": duration_ms / 10
                }
            )
        except Exception as e:
            return TestResult(
                name="concurrent_queries",
                passed=False,
                duration_ms=(time.time() - start) * 1000,
                error=str(e)
            )

    async def run_all_tests(self) -> list[TestResult]:
        """Run all E2E tests."""
        tests = [
            self.test_health_check,
            self.test_embedding_generation,
            self.test_memory_store_and_retrieve,
            self.test_visual_similarity_query,
            self.test_text_to_visual_query,
            self.test_spatial_reasoning_query,
            self.test_scene_graph_generation,
            self.test_vector_engine_operations,
            self.test_concurrent_queries,
        ]
        
        results = []
        for test in tests:
            print(f"Running {test.__name__}...")
            result = await test()
            results.append(result)
            status = "✓" if result.passed else "✗"
            print(f"  {status} {result.name}: {result.duration_ms:.1f}ms")
            if result.error:
                print(f"    Error: {result.error}")
        
        return results


async def main():
    """Main entry point."""
    print("=" * 60)
    print("BACKTRACK END-TO-END TEST SUITE")
    print("=" * 60)
    print()
    
    test_suite = BacktrackE2ETest()
    
    try:
        results = await test_suite.run_all_tests()
        
        # Summary
        print()
        print("-" * 60)
        passed = sum(1 for r in results if r.passed)
        failed = len(results) - passed
        
        print(f"Results: {passed} passed, {failed} failed")
        print("-" * 60)
        
        # Performance summary
        print()
        print("Performance Metrics:")
        for r in results:
            if r.metrics:
                print(f"  {r.name}:")
                for k, v in r.metrics.items():
                    print(f"    {k}: {v}")
        
        # Exit code
        exit_code = 0 if failed == 0 else 1
        
    finally:
        await test_suite.cleanup()
    
    return exit_code


if __name__ == "__main__":
    exit_code = asyncio.run(main())
    exit(exit_code)


# Pytest fixtures and tests
@pytest.fixture
async def backtrack_client():
    """Create test client."""
    client = BacktrackE2ETest()
    yield client
    await client.cleanup()


@pytest.mark.asyncio
async def test_health(backtrack_client):
    """Test health check."""
    result = await backtrack_client.test_health_check()
    assert result.passed, result.error


@pytest.mark.asyncio
async def test_embedding(backtrack_client):
    """Test embedding generation."""
    result = await backtrack_client.test_embedding_generation()
    assert result.passed, result.error


@pytest.mark.asyncio
async def test_memory_crud(backtrack_client):
    """Test memory CRUD operations."""
    result = await backtrack_client.test_memory_store_and_retrieve()
    assert result.passed, result.error


@pytest.mark.asyncio
async def test_visual_query(backtrack_client):
    """Test visual similarity query."""
    result = await backtrack_client.test_visual_similarity_query()
    assert result.passed, result.error


@pytest.mark.asyncio
async def test_cross_modal_query(backtrack_client):
    """Test cross-modal query."""
    result = await backtrack_client.test_text_to_visual_query()
    assert result.passed, result.error


@pytest.mark.asyncio
async def test_spatial_query(backtrack_client):
    """Test spatial reasoning."""
    result = await backtrack_client.test_spatial_reasoning_query()
    assert result.passed, result.error


@pytest.mark.asyncio
async def test_scene_graph(backtrack_client):
    """Test scene graph generation."""
    result = await backtrack_client.test_scene_graph_generation()
    assert result.passed, result.error


@pytest.mark.asyncio
async def test_vector_engine(backtrack_client):
    """Test vector engine."""
    result = await backtrack_client.test_vector_engine_operations()
    assert result.passed, result.error


@pytest.mark.asyncio
async def test_concurrency(backtrack_client):
    """Test concurrent queries."""
    result = await backtrack_client.test_concurrent_queries()
    assert result.passed, result.error
