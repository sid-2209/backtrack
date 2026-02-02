"""
Benchmarks for Backtrack

Performance testing for embedding generation, query latency, and throughput.
"""

import asyncio
import base64
import os
import statistics
import time
from dataclasses import dataclass
from typing import Any

import httpx
from PIL import Image
import io


@dataclass
class BenchmarkResult:
    """Result from a benchmark run."""
    name: str
    iterations: int
    total_time: float
    mean_latency: float
    p50_latency: float
    p95_latency: float
    p99_latency: float
    min_latency: float
    max_latency: float
    throughput: float
    errors: int
    
    def __str__(self) -> str:
        return f"""
Benchmark: {self.name}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
  Iterations:  {self.iterations}
  Total Time:  {self.total_time:.2f}s
  Throughput:  {self.throughput:.2f} ops/sec
  
  Latency (ms):
    Mean:      {self.mean_latency * 1000:.2f}
    P50:       {self.p50_latency * 1000:.2f}
    P95:       {self.p95_latency * 1000:.2f}
    P99:       {self.p99_latency * 1000:.2f}
    Min:       {self.min_latency * 1000:.2f}
    Max:       {self.max_latency * 1000:.2f}
  
  Errors:      {self.errors}
━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━
"""


def calculate_percentile(data: list[float], percentile: float) -> float:
    """Calculate percentile of sorted data."""
    if not data:
        return 0.0
    sorted_data = sorted(data)
    index = int(len(sorted_data) * percentile / 100)
    return sorted_data[min(index, len(sorted_data) - 1)]


class BacktrackBenchmark:
    """Benchmark runner for Backtrack."""
    
    def __init__(
        self,
        base_url: str = "http://localhost:8000",
        user_id: str = "benchmark_user",
    ):
        self.base_url = base_url
        self.user_id = user_id
        self.client = httpx.Client(
            base_url=base_url,
            timeout=60.0,
            headers={"X-User-ID": user_id},
        )
        self._sample_images: list[str] = []
    
    def _generate_sample_images(self, count: int = 10, size: tuple = (640, 480)) -> list[str]:
        """Generate sample images for benchmarking."""
        images = []
        for i in range(count):
            img = Image.new("RGB", size, color=(i * 25 % 256, 100, 150))
            from PIL import ImageDraw
            draw = ImageDraw.Draw(img)
            draw.rectangle([50 + i*10, 50, 200, 150], fill="red")
            draw.ellipse([300, 100 + i*5, 500, 300], fill="green")
            draw.text((100, 400), f"Benchmark Image {i}", fill="white")
            
            buffer = io.BytesIO()
            img.save(buffer, format="JPEG", quality=85)
            images.append(base64.b64encode(buffer.getvalue()).decode())
        
        return images
    
    def benchmark_embedding_generation(
        self,
        iterations: int = 100,
        image_size: tuple = (640, 480),
    ) -> BenchmarkResult:
        """Benchmark embedding generation latency."""
        images = self._generate_sample_images(min(iterations, 10), image_size)
        latencies = []
        errors = 0
        
        start_total = time.perf_counter()
        
        for i in range(iterations):
            image = images[i % len(images)]
            
            start = time.perf_counter()
            try:
                response = self.client.post(
                    "/v1/embeddings/generate",
                    json={
                        "image_base64": image,
                        "include_detection": False,
                    },
                )
                if response.status_code != 200:
                    errors += 1
            except Exception:
                errors += 1
                continue
            
            latencies.append(time.perf_counter() - start)
        
        total_time = time.perf_counter() - start_total
        
        return BenchmarkResult(
            name="Embedding Generation",
            iterations=iterations,
            total_time=total_time,
            mean_latency=statistics.mean(latencies) if latencies else 0,
            p50_latency=calculate_percentile(latencies, 50),
            p95_latency=calculate_percentile(latencies, 95),
            p99_latency=calculate_percentile(latencies, 99),
            min_latency=min(latencies) if latencies else 0,
            max_latency=max(latencies) if latencies else 0,
            throughput=iterations / total_time if total_time > 0 else 0,
            errors=errors,
        )
    
    def benchmark_visual_store(
        self,
        iterations: int = 100,
        with_scene_graph: bool = True,
    ) -> BenchmarkResult:
        """Benchmark visual memory store operations."""
        images = self._generate_sample_images(min(iterations, 10))
        latencies = []
        errors = 0
        
        start_total = time.perf_counter()
        
        for i in range(iterations):
            image = images[i % len(images)]
            
            start = time.perf_counter()
            try:
                response = self.client.post(
                    "/v1/visual/store",
                    json={
                        "user_id": self.user_id,
                        "content": f"Benchmark memory {i}",
                        "image_base64": image,
                        "generate_scene_graph": with_scene_graph,
                    },
                )
                if response.status_code != 200:
                    errors += 1
            except Exception:
                errors += 1
                continue
            
            latencies.append(time.perf_counter() - start)
        
        total_time = time.perf_counter() - start_total
        
        return BenchmarkResult(
            name=f"Visual Store {'(+SceneGraph)' if with_scene_graph else ''}",
            iterations=iterations,
            total_time=total_time,
            mean_latency=statistics.mean(latencies) if latencies else 0,
            p50_latency=calculate_percentile(latencies, 50),
            p95_latency=calculate_percentile(latencies, 95),
            p99_latency=calculate_percentile(latencies, 99),
            min_latency=min(latencies) if latencies else 0,
            max_latency=max(latencies) if latencies else 0,
            throughput=iterations / total_time if total_time > 0 else 0,
            errors=errors,
        )
    
    def benchmark_visual_query(
        self,
        iterations: int = 100,
        top_k: int = 10,
    ) -> BenchmarkResult:
        """Benchmark visual query operations."""
        queries = [
            "charts and graphs",
            "dashboard metrics",
            "data visualization",
            "screenshots",
            "documents",
        ]
        latencies = []
        errors = 0
        
        start_total = time.perf_counter()
        
        for i in range(iterations):
            query = queries[i % len(queries)]
            
            start = time.perf_counter()
            try:
                response = self.client.post(
                    "/v1/visual/query",
                    json={
                        "user_id": self.user_id,
                        "query": query,
                        "limit": top_k,
                    },
                )
                if response.status_code != 200:
                    errors += 1
            except Exception:
                errors += 1
                continue
            
            latencies.append(time.perf_counter() - start)
        
        total_time = time.perf_counter() - start_total
        
        return BenchmarkResult(
            name=f"Visual Query (top-{top_k})",
            iterations=iterations,
            total_time=total_time,
            mean_latency=statistics.mean(latencies) if latencies else 0,
            p50_latency=calculate_percentile(latencies, 50),
            p95_latency=calculate_percentile(latencies, 95),
            p99_latency=calculate_percentile(latencies, 99),
            min_latency=min(latencies) if latencies else 0,
            max_latency=max(latencies) if latencies else 0,
            throughput=iterations / total_time if total_time > 0 else 0,
            errors=errors,
        )
    
    def benchmark_spatial_query(
        self,
        iterations: int = 100,
    ) -> BenchmarkResult:
        """Benchmark spatial/scene graph queries."""
        queries = [
            ("chart", "left_of", "table"),
            ("button", "below", "header"),
            ("image", "contains", "text"),
            ("sidebar", "right_of", "content"),
        ]
        latencies = []
        errors = 0
        
        start_total = time.perf_counter()
        
        for i in range(iterations):
            subject, relation, target = queries[i % len(queries)]
            
            start = time.perf_counter()
            try:
                response = self.client.post(
                    "/v1/visual/spatial-query",
                    json={
                        "user_id": self.user_id,
                        "subject": subject,
                        "relation": relation,
                        "target": target,
                        "limit": 10,
                    },
                )
                if response.status_code != 200:
                    errors += 1
            except Exception:
                errors += 1
                continue
            
            latencies.append(time.perf_counter() - start)
        
        total_time = time.perf_counter() - start_total
        
        return BenchmarkResult(
            name="Spatial Query",
            iterations=iterations,
            total_time=total_time,
            mean_latency=statistics.mean(latencies) if latencies else 0,
            p50_latency=calculate_percentile(latencies, 50),
            p95_latency=calculate_percentile(latencies, 95),
            p99_latency=calculate_percentile(latencies, 99),
            min_latency=min(latencies) if latencies else 0,
            max_latency=max(latencies) if latencies else 0,
            throughput=iterations / total_time if total_time > 0 else 0,
            errors=errors,
        )
    
    async def benchmark_concurrent_operations(
        self,
        concurrent_requests: int = 10,
        total_requests: int = 100,
    ) -> BenchmarkResult:
        """Benchmark concurrent request handling."""
        images = self._generate_sample_images(5)
        latencies = []
        errors = 0
        
        async with httpx.AsyncClient(
            base_url=self.base_url,
            timeout=60.0,
            headers={"X-User-ID": self.user_id},
        ) as client:
            
            semaphore = asyncio.Semaphore(concurrent_requests)
            
            async def make_request(i: int) -> float:
                nonlocal errors
                async with semaphore:
                    image = images[i % len(images)]
                    start = time.perf_counter()
                    try:
                        response = await client.post(
                            "/v1/visual/query",
                            json={
                                "user_id": self.user_id,
                                "query": "benchmark test",
                                "limit": 5,
                            },
                        )
                        if response.status_code != 200:
                            errors += 1
                    except Exception:
                        errors += 1
                        return 0.0
                    return time.perf_counter() - start
            
            start_total = time.perf_counter()
            results = await asyncio.gather(
                *[make_request(i) for i in range(total_requests)]
            )
            total_time = time.perf_counter() - start_total
            
            latencies = [r for r in results if r > 0]
        
        return BenchmarkResult(
            name=f"Concurrent ({concurrent_requests} parallel)",
            iterations=total_requests,
            total_time=total_time,
            mean_latency=statistics.mean(latencies) if latencies else 0,
            p50_latency=calculate_percentile(latencies, 50),
            p95_latency=calculate_percentile(latencies, 95),
            p99_latency=calculate_percentile(latencies, 99),
            min_latency=min(latencies) if latencies else 0,
            max_latency=max(latencies) if latencies else 0,
            throughput=total_requests / total_time if total_time > 0 else 0,
            errors=errors,
        )
    
    def run_all_benchmarks(
        self,
        iterations: int = 50,
    ) -> list[BenchmarkResult]:
        """Run all benchmarks."""
        results = []
        
        print("Running Backtrack Benchmarks...")
        print("=" * 50)
        
        # Embedding generation
        print("\n[1/6] Embedding Generation...")
        results.append(self.benchmark_embedding_generation(iterations))
        print(results[-1])
        
        # Visual store without scene graph
        print("[2/6] Visual Store (no scene graph)...")
        results.append(self.benchmark_visual_store(iterations, with_scene_graph=False))
        print(results[-1])
        
        # Visual store with scene graph
        print("[3/6] Visual Store (with scene graph)...")
        results.append(self.benchmark_visual_store(iterations, with_scene_graph=True))
        print(results[-1])
        
        # Visual query
        print("[4/6] Visual Query...")
        results.append(self.benchmark_visual_query(iterations))
        print(results[-1])
        
        # Spatial query
        print("[5/6] Spatial Query...")
        results.append(self.benchmark_spatial_query(iterations))
        print(results[-1])
        
        # Concurrent operations
        print("[6/6] Concurrent Operations...")
        results.append(asyncio.run(
            self.benchmark_concurrent_operations(10, iterations)
        ))
        print(results[-1])
        
        return results
    
    def close(self):
        """Close the client."""
        self.client.close()


def main():
    """Run benchmarks from command line."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Backtrack Benchmarks")
    parser.add_argument(
        "--url",
        default=os.getenv("BACKTRACK_API_URL", "http://localhost:8000"),
        help="API base URL",
    )
    parser.add_argument(
        "--iterations",
        type=int,
        default=50,
        help="Number of iterations per benchmark",
    )
    parser.add_argument(
        "--output",
        default=None,
        help="Output file for results (JSON)",
    )
    
    args = parser.parse_args()
    
    benchmark = BacktrackBenchmark(base_url=args.url)
    
    try:
        results = benchmark.run_all_benchmarks(iterations=args.iterations)
        
        if args.output:
            import json
            with open(args.output, "w") as f:
                json.dump(
                    [
                        {
                            "name": r.name,
                            "iterations": r.iterations,
                            "total_time": r.total_time,
                            "mean_latency_ms": r.mean_latency * 1000,
                            "p50_latency_ms": r.p50_latency * 1000,
                            "p95_latency_ms": r.p95_latency * 1000,
                            "p99_latency_ms": r.p99_latency * 1000,
                            "throughput": r.throughput,
                            "errors": r.errors,
                        }
                        for r in results
                    ],
                    f,
                    indent=2,
                )
            print(f"\nResults saved to {args.output}")
    
    finally:
        benchmark.close()


if __name__ == "__main__":
    main()
