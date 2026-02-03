"""
VLM Memory Benchmark Suite

Comprehensive benchmarks for VLM-native memory features:
- Cross-modal recall@k
- Scene graph F1 score
- Spatial reasoning accuracy
- Attention pattern matching
- Video frame retrieval
"""

import asyncio
import json
import time
import statistics
from dataclasses import dataclass, field
from typing import Optional
from pathlib import Path
from enum import Enum

import numpy as np
import httpx


class BenchmarkType(str, Enum):
    """Types of VLM benchmarks."""
    CROSS_MODAL_RECALL = "cross_modal_recall"
    SCENE_GRAPH_F1 = "scene_graph_f1"
    SPATIAL_REASONING = "spatial_reasoning"
    ATTENTION_MATCHING = "attention_matching"
    VIDEO_RETRIEVAL = "video_retrieval"
    SCALE_LATENCY = "scale_latency"


@dataclass
class VLMBenchmarkResult:
    """Result from a VLM benchmark."""
    benchmark_type: BenchmarkType
    metric_name: str
    value: float
    target: float
    passed: bool
    iterations: int
    latency_p99_ms: Optional[float] = None
    details: dict = field(default_factory=dict)
    
    def __str__(self) -> str:
        status = "✓ PASSED" if self.passed else "✗ FAILED"
        return f"""
{self.benchmark_type.value}: {self.metric_name}
  Result:    {self.value:.4f}
  Target:    {self.target:.4f}
  Status:    {status}
  Iterations: {self.iterations}
  P99 Latency: {self.latency_p99_ms:.2f}ms
"""


@dataclass
class VLMBenchmarkSuite:
    """Complete VLM benchmark suite results."""
    
    results: list[VLMBenchmarkResult] = field(default_factory=list)
    total_time_sec: float = 0.0
    
    @property
    def all_passed(self) -> bool:
        return all(r.passed for r in self.results)
    
    @property
    def pass_rate(self) -> float:
        if not self.results:
            return 0.0
        return sum(1 for r in self.results if r.passed) / len(self.results)
    
    def to_dict(self) -> dict:
        return {
            "results": [
                {
                    "benchmark_type": r.benchmark_type.value,
                    "metric_name": r.metric_name,
                    "value": r.value,
                    "target": r.target,
                    "passed": r.passed,
                    "latency_p99_ms": r.latency_p99_ms,
                }
                for r in self.results
            ],
            "summary": {
                "total_benchmarks": len(self.results),
                "passed": sum(1 for r in self.results if r.passed),
                "failed": sum(1 for r in self.results if not r.passed),
                "pass_rate": self.pass_rate,
                "total_time_sec": self.total_time_sec,
            }
        }
    
    def __str__(self) -> str:
        lines = [
            "=" * 60,
            "VLM MEMORY BENCHMARK SUITE RESULTS",
            "=" * 60,
        ]
        
        for result in self.results:
            lines.append(str(result))
        
        lines.extend([
            "=" * 60,
            f"SUMMARY: {sum(1 for r in self.results if r.passed)}/{len(self.results)} passed ({self.pass_rate*100:.1f}%)",
            f"Total Time: {self.total_time_sec:.2f}s",
            "=" * 60,
        ])
        
        return "\n".join(lines)


class VLMBenchmarkRunner:
    """
    Runner for VLM-native benchmarks.
    
    Targets from Implementation Plan:
    - Cross-Modal Recall@10: >95%
    - Scene Graph F1: >92%
    - Spatial Reasoning: >88%
    - Visual Similarity P99: <80ms
    - Video Frame Retrieval P99: <120ms
    - Attention Pattern Matching: >90%
    """
    
    # Target thresholds from implementation plan
    TARGETS = {
        "cross_modal_recall_10": 0.95,
        "scene_graph_f1": 0.92,
        "spatial_reasoning_accuracy": 0.88,
        "attention_matching": 0.90,
        "visual_similarity_p99_ms": 80,
        "video_retrieval_p99_ms": 120,
        "scale_latency_p99_ms": 100,  # At 10B vectors
    }
    
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        user_id: str = "vlm_benchmark_user",
        data_dir: Optional[Path] = None,
    ):
        self.base_url = base_url
        self.user_id = user_id
        self.data_dir = data_dir or Path("benchmark_data")
        self.client = httpx.Client(
            base_url=base_url,
            timeout=120.0,
            headers={"X-User-ID": user_id},
        )
    
    def run_all(self) -> VLMBenchmarkSuite:
        """Run all VLM benchmarks."""
        start_time = time.time()
        suite = VLMBenchmarkSuite()
        
        # Run each benchmark
        suite.results.append(self.benchmark_cross_modal_recall())
        suite.results.append(self.benchmark_scene_graph_f1())
        suite.results.append(self.benchmark_spatial_reasoning())
        suite.results.append(self.benchmark_attention_matching())
        suite.results.append(self.benchmark_video_retrieval())
        suite.results.append(self.benchmark_visual_similarity_latency())
        
        suite.total_time_sec = time.time() - start_time
        return suite
    
    def benchmark_cross_modal_recall(
        self,
        k: int = 10,
        iterations: int = 100,
    ) -> VLMBenchmarkResult:
        """
        Benchmark cross-modal recall@k.
        
        Tests: Given a text query, can we retrieve the correct visual memory?
        """
        recalls = []
        latencies = []
        
        # Create test data: image-caption pairs
        test_pairs = self._generate_cross_modal_test_data(iterations)
        
        # Store memories
        memory_ids = []
        for image_b64, caption in test_pairs:
            resp = self.client.post(
                "/v1/memories",
                json={
                    "user_id": self.user_id,
                    "image_base64": image_b64,
                    "content": caption,
                    "generate_scene_graph": True,
                },
            )
            if resp.status_code == 200:
                memory_ids.append(resp.json().get("id"))
        
        # Query with text and check recall
        for i, (_, caption) in enumerate(test_pairs):
            expected_id = memory_ids[i] if i < len(memory_ids) else None
            if not expected_id:
                continue
            
            start = time.perf_counter()
            resp = self.client.post(
                "/v1/query/text",
                json={
                    "user_id": self.user_id,
                    "query": caption,
                    "limit": k,
                },
            )
            latencies.append(time.perf_counter() - start)
            
            if resp.status_code == 200:
                results = resp.json().get("results", [])
                result_ids = [r.get("memory_id") for r in results]
                if expected_id in result_ids:
                    recalls.append(1.0)
                else:
                    recalls.append(0.0)
        
        recall_at_k = np.mean(recalls) if recalls else 0.0
        p99_latency = np.percentile(latencies, 99) * 1000 if latencies else 0.0
        
        return VLMBenchmarkResult(
            benchmark_type=BenchmarkType.CROSS_MODAL_RECALL,
            metric_name=f"Recall@{k}",
            value=recall_at_k,
            target=self.TARGETS["cross_modal_recall_10"],
            passed=recall_at_k >= self.TARGETS["cross_modal_recall_10"],
            iterations=len(recalls),
            latency_p99_ms=p99_latency,
            details={
                "k": k,
                "total_queries": len(recalls),
                "successful_recalls": sum(recalls),
            }
        )
    
    def benchmark_scene_graph_f1(
        self,
        iterations: int = 50,
    ) -> VLMBenchmarkResult:
        """
        Benchmark scene graph generation F1 score.
        
        Tests: How accurately can we detect objects and relationships?
        """
        f1_scores = []
        latencies = []
        
        # Use ground truth data if available, otherwise simulate
        test_images = self._generate_scene_graph_test_data(iterations)
        
        for image_b64, ground_truth in test_images:
            start = time.perf_counter()
            resp = self.client.post(
                "/v1/scene-graph/generate",
                json={
                    "image_base64": image_b64,
                    "include_text": True,
                },
            )
            latencies.append(time.perf_counter() - start)
            
            if resp.status_code == 200:
                predicted = resp.json()
                f1 = self._calculate_scene_graph_f1(ground_truth, predicted)
                f1_scores.append(f1)
        
        mean_f1 = np.mean(f1_scores) if f1_scores else 0.0
        p99_latency = np.percentile(latencies, 99) * 1000 if latencies else 0.0
        
        return VLMBenchmarkResult(
            benchmark_type=BenchmarkType.SCENE_GRAPH_F1,
            metric_name="F1 Score",
            value=mean_f1,
            target=self.TARGETS["scene_graph_f1"],
            passed=mean_f1 >= self.TARGETS["scene_graph_f1"],
            iterations=len(f1_scores),
            latency_p99_ms=p99_latency,
            details={
                "precision": np.mean([s for s in f1_scores]) if f1_scores else 0,
                "recall": np.mean([s for s in f1_scores]) if f1_scores else 0,
            }
        )
    
    def benchmark_spatial_reasoning(
        self,
        iterations: int = 100,
    ) -> VLMBenchmarkResult:
        """
        Benchmark spatial reasoning accuracy.
        
        Tests: Can we correctly answer "X left_of Y" type queries?
        """
        correct = []
        latencies = []
        
        # Generate spatial queries with known answers
        test_queries = self._generate_spatial_test_data(iterations)
        
        for query, expected_result in test_queries:
            start = time.perf_counter()
            resp = self.client.post(
                "/v1/query/spatial",
                json={
                    "user_id": self.user_id,
                    "subject": query["subject"],
                    "relation": query["relation"],
                    "target": query["target"],
                    "limit": 5,
                },
            )
            latencies.append(time.perf_counter() - start)
            
            if resp.status_code == 200:
                results = resp.json().get("results", [])
                if results and self._spatial_result_matches(results[0], expected_result):
                    correct.append(1.0)
                else:
                    correct.append(0.0)
        
        accuracy = np.mean(correct) if correct else 0.0
        p99_latency = np.percentile(latencies, 99) * 1000 if latencies else 0.0
        
        return VLMBenchmarkResult(
            benchmark_type=BenchmarkType.SPATIAL_REASONING,
            metric_name="Accuracy",
            value=accuracy,
            target=self.TARGETS["spatial_reasoning_accuracy"],
            passed=accuracy >= self.TARGETS["spatial_reasoning_accuracy"],
            iterations=len(correct),
            latency_p99_ms=p99_latency,
        )
    
    def benchmark_attention_matching(
        self,
        iterations: int = 50,
    ) -> VLMBenchmarkResult:
        """
        Benchmark attention pattern matching.
        
        Tests: Can we find memories with similar attention patterns?
        """
        matches = []
        latencies = []
        
        test_data = self._generate_attention_test_data(iterations)
        
        for attention_embedding, expected_match_id in test_data:
            start = time.perf_counter()
            resp = self.client.post(
                "/v1/attention/query",
                json={
                    "attention_embedding": attention_embedding,
                    "top_k": 5,
                },
            )
            latencies.append(time.perf_counter() - start)
            
            if resp.status_code == 200:
                results = resp.json().get("results", [])
                result_ids = [r.get("memory_id") for r in results]
                if expected_match_id in result_ids:
                    matches.append(1.0)
                else:
                    matches.append(0.0)
        
        match_rate = np.mean(matches) if matches else 0.0
        p99_latency = np.percentile(latencies, 99) * 1000 if latencies else 0.0
        
        return VLMBenchmarkResult(
            benchmark_type=BenchmarkType.ATTENTION_MATCHING,
            metric_name="Match Rate",
            value=match_rate,
            target=self.TARGETS["attention_matching"],
            passed=match_rate >= self.TARGETS["attention_matching"],
            iterations=len(matches),
            latency_p99_ms=p99_latency,
        )
    
    def benchmark_video_retrieval(
        self,
        iterations: int = 30,
    ) -> VLMBenchmarkResult:
        """
        Benchmark video frame retrieval latency.
        
        Tests: P99 latency for finding specific moments in videos.
        """
        latencies = []
        
        # Query video moments
        for _ in range(iterations):
            start = time.perf_counter()
            resp = self.client.post(
                "/v1/video/find-moments",
                json={
                    "user_id": self.user_id,
                    "query": "error message appeared",
                    "top_k": 5,
                },
            )
            latencies.append(time.perf_counter() - start)
        
        p99_latency = np.percentile(latencies, 99) * 1000 if latencies else 0.0
        target = self.TARGETS["video_retrieval_p99_ms"]
        
        return VLMBenchmarkResult(
            benchmark_type=BenchmarkType.VIDEO_RETRIEVAL,
            metric_name="P99 Latency (ms)",
            value=p99_latency,
            target=target,
            passed=p99_latency <= target,
            iterations=iterations,
            latency_p99_ms=p99_latency,
            details={
                "mean_latency_ms": np.mean(latencies) * 1000 if latencies else 0,
                "p50_latency_ms": np.percentile(latencies, 50) * 1000 if latencies else 0,
            }
        )
    
    def benchmark_visual_similarity_latency(
        self,
        iterations: int = 100,
    ) -> VLMBenchmarkResult:
        """
        Benchmark visual similarity search latency.
        
        Tests: P99 latency for image-to-image similarity search.
        """
        latencies = []
        
        # Generate test images
        test_images = self._generate_sample_images(min(10, iterations))
        
        for i in range(iterations):
            image_b64 = test_images[i % len(test_images)]
            
            start = time.perf_counter()
            resp = self.client.post(
                "/v1/query/image",
                json={
                    "user_id": self.user_id,
                    "image_base64": image_b64,
                    "limit": 10,
                },
            )
            latencies.append(time.perf_counter() - start)
        
        p99_latency = np.percentile(latencies, 99) * 1000 if latencies else 0.0
        target = self.TARGETS["visual_similarity_p99_ms"]
        
        return VLMBenchmarkResult(
            benchmark_type=BenchmarkType.SCALE_LATENCY,
            metric_name="Visual Similarity P99 (ms)",
            value=p99_latency,
            target=target,
            passed=p99_latency <= target,
            iterations=iterations,
            latency_p99_ms=p99_latency,
            details={
                "mean_latency_ms": np.mean(latencies) * 1000 if latencies else 0,
                "p50_latency_ms": np.percentile(latencies, 50) * 1000 if latencies else 0,
                "p95_latency_ms": np.percentile(latencies, 95) * 1000 if latencies else 0,
            }
        )
    
    # ==========================================================================
    # Helper methods
    # ==========================================================================
    
    def _generate_cross_modal_test_data(self, count: int) -> list[tuple]:
        """Generate image-caption pairs for cross-modal testing."""
        pairs = []
        captions = [
            "A bar chart showing quarterly revenue growth",
            "A pie chart displaying market share distribution",
            "A line graph tracking monthly user engagement",
            "A dashboard with multiple KPI metrics",
            "A scatter plot showing correlation between variables",
            "A flowchart depicting the onboarding process",
            "An error message dialog in a web application",
            "A data table with sorted financial records",
            "A geographic heatmap of sales by region",
            "A Gantt chart showing project timeline",
        ]
        
        for i in range(count):
            caption = captions[i % len(captions)]
            image_b64 = self._generate_sample_images(1)[0]
            pairs.append((image_b64, caption))
        
        return pairs
    
    def _generate_scene_graph_test_data(self, count: int) -> list[tuple]:
        """Generate test data for scene graph evaluation."""
        # In production, this would use annotated datasets like Visual Genome
        test_data = []
        for _ in range(count):
            image_b64 = self._generate_sample_images(1)[0]
            # Simulated ground truth
            ground_truth = {
                "nodes": [
                    {"label": "person", "confidence": 0.9},
                    {"label": "laptop", "confidence": 0.85},
                ],
                "edges": [
                    {"source": "person", "relation": "using", "target": "laptop"},
                ],
            }
            test_data.append((image_b64, ground_truth))
        return test_data
    
    def _generate_spatial_test_data(self, count: int) -> list[tuple]:
        """Generate spatial query test data."""
        queries = [
            ({"subject": "button", "relation": "left_of", "target": "text_field"}, True),
            ({"subject": "chart", "relation": "above", "target": "table"}, True),
            ({"subject": "icon", "relation": "contains", "target": "label"}, True),
        ]
        
        return [queries[i % len(queries)] for i in range(count)]
    
    def _generate_attention_test_data(self, count: int) -> list[tuple]:
        """Generate attention matching test data."""
        # Simulated attention embeddings
        return [
            (np.random.randn(256).tolist(), f"memory_{i}")
            for i in range(count)
        ]
    
    def _generate_sample_images(self, count: int) -> list[str]:
        """Generate sample images for benchmarking."""
        import base64
        from PIL import Image, ImageDraw
        import io
        
        images = []
        for i in range(count):
            img = Image.new("RGB", (640, 480), color=(i * 25 % 256, 100, 150))
            draw = ImageDraw.Draw(img)
            draw.rectangle([50 + i*10, 50, 200, 150], fill="red")
            draw.ellipse([300, 100 + i*5, 500, 300], fill="green")
            
            buffer = io.BytesIO()
            img.save(buffer, format="JPEG", quality=85)
            images.append(base64.b64encode(buffer.getvalue()).decode())
        
        return images
    
    def _calculate_scene_graph_f1(self, ground_truth: dict, predicted: dict) -> float:
        """Calculate F1 score for scene graph."""
        gt_nodes = set(n.get("label", "") for n in ground_truth.get("nodes", []))
        pred_nodes = set(n.get("label", "") for n in predicted.get("nodes", []))
        
        if not gt_nodes and not pred_nodes:
            return 1.0
        
        if not gt_nodes or not pred_nodes:
            return 0.0
        
        true_positives = len(gt_nodes & pred_nodes)
        precision = true_positives / len(pred_nodes) if pred_nodes else 0
        recall = true_positives / len(gt_nodes) if gt_nodes else 0
        
        if precision + recall == 0:
            return 0.0
        
        return 2 * (precision * recall) / (precision + recall)
    
    def _spatial_result_matches(self, result: dict, expected: bool) -> bool:
        """Check if spatial result matches expectation."""
        return result.get("confidence", 0) > 0.5 == expected


def main():
    """Run the VLM benchmark suite."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Run VLM Memory Benchmarks")
    parser.add_argument("--url", default="http://localhost:8000", help="API base URL")
    parser.add_argument("--user", default="benchmark_user", help="User ID")
    parser.add_argument("--output", help="Output file for results (JSON)")
    args = parser.parse_args()
    
    runner = VLMBenchmarkRunner(base_url=args.url, user_id=args.user)
    suite = runner.run_all()
    
    print(suite)
    
    if args.output:
        with open(args.output, "w") as f:
            json.dump(suite.to_dict(), f, indent=2)
        print(f"\nResults saved to {args.output}")
    
    # Exit with error code if any benchmark failed
    exit(0 if suite.all_passed else 1)


if __name__ == "__main__":
    main()
