"""
Backtrack Load Testing Suite

Comprehensive load testing for production readiness validation.
Tests system behavior under various load conditions.
"""

import asyncio
import json
import random
import statistics
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Optional, Callable, Any
from concurrent.futures import ThreadPoolExecutor
import logging

import httpx
import numpy as np

logger = logging.getLogger(__name__)


# =============================================================================
# Configuration
# =============================================================================

@dataclass
class LoadTestConfig:
    """Load test configuration."""
    
    # Target API
    base_url: str = "http://localhost:8000"
    
    # Load parameters
    concurrent_users: int = 100
    requests_per_user: int = 50
    ramp_up_seconds: float = 10.0
    
    # Timeouts
    request_timeout: float = 30.0
    
    # Test duration
    duration_seconds: float = 60.0
    
    # Think time between requests (simulates user behavior)
    think_time_min: float = 0.1
    think_time_max: float = 0.5
    
    # Target metrics
    target_p99_latency_ms: float = 500.0
    target_error_rate: float = 0.01  # 1%
    target_throughput_rps: float = 1000.0


# =============================================================================
# Result Types
# =============================================================================

@dataclass
class RequestResult:
    """Result of a single request."""
    endpoint: str
    method: str
    status_code: int
    latency_ms: float
    success: bool
    error: Optional[str] = None
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))


@dataclass
class LoadTestResult:
    """Aggregated load test results."""
    test_name: str
    start_time: datetime
    end_time: datetime
    duration_seconds: float
    
    # Request counts
    total_requests: int
    successful_requests: int
    failed_requests: int
    
    # Latency stats (ms)
    latency_min: float
    latency_max: float
    latency_mean: float
    latency_median: float
    latency_p90: float
    latency_p95: float
    latency_p99: float
    
    # Throughput
    requests_per_second: float
    
    # Error rate
    error_rate: float
    
    # Status code distribution
    status_code_distribution: dict[int, int] = field(default_factory=dict)
    
    # Per-endpoint stats
    endpoint_stats: dict[str, dict] = field(default_factory=dict)
    
    def passed(self, config: LoadTestConfig) -> bool:
        """Check if test passed all targets."""
        return (
            self.latency_p99 <= config.target_p99_latency_ms and
            self.error_rate <= config.target_error_rate and
            self.requests_per_second >= config.target_throughput_rps * 0.8  # 80% of target
        )
    
    def to_dict(self) -> dict:
        """Convert to dictionary for reporting."""
        return {
            "test_name": self.test_name,
            "start_time": self.start_time.isoformat(),
            "end_time": self.end_time.isoformat(),
            "duration_seconds": self.duration_seconds,
            "total_requests": self.total_requests,
            "successful_requests": self.successful_requests,
            "failed_requests": self.failed_requests,
            "latency": {
                "min_ms": self.latency_min,
                "max_ms": self.latency_max,
                "mean_ms": self.latency_mean,
                "median_ms": self.latency_median,
                "p90_ms": self.latency_p90,
                "p95_ms": self.latency_p95,
                "p99_ms": self.latency_p99,
            },
            "requests_per_second": self.requests_per_second,
            "error_rate": self.error_rate,
            "status_code_distribution": self.status_code_distribution,
            "endpoint_stats": self.endpoint_stats,
        }
    
    def summary(self) -> str:
        """Generate summary report."""
        return f"""
Load Test Results: {self.test_name}
{'=' * 60}

Duration: {self.duration_seconds:.2f}s
Total Requests: {self.total_requests}
Successful: {self.successful_requests}
Failed: {self.failed_requests}

Latency (ms):
  Min: {self.latency_min:.2f}
  Max: {self.latency_max:.2f}
  Mean: {self.latency_mean:.2f}
  Median: {self.latency_median:.2f}
  P90: {self.latency_p90:.2f}
  P95: {self.latency_p95:.2f}
  P99: {self.latency_p99:.2f}

Throughput: {self.requests_per_second:.2f} req/s
Error Rate: {self.error_rate * 100:.2f}%

Status Codes:
{chr(10).join(f'  {code}: {count}' for code, count in sorted(self.status_code_distribution.items()))}
"""


# =============================================================================
# Load Test Scenarios
# =============================================================================

class LoadTestScenario:
    """Base class for load test scenarios."""
    
    def __init__(self, config: LoadTestConfig):
        self.config = config
        self.results: list[RequestResult] = []
        self._stop = False
    
    async def setup(self):
        """Setup before test."""
        pass
    
    async def teardown(self):
        """Cleanup after test."""
        pass
    
    async def make_request(self, client: httpx.AsyncClient) -> RequestResult:
        """Make a single request. Override in subclasses."""
        raise NotImplementedError
    
    async def run_user(self, user_id: int, client: httpx.AsyncClient):
        """Simulate a single user's behavior."""
        while not self._stop:
            try:
                result = await self.make_request(client)
                self.results.append(result)
            except Exception as e:
                self.results.append(RequestResult(
                    endpoint="unknown",
                    method="GET",
                    status_code=0,
                    latency_ms=0,
                    success=False,
                    error=str(e),
                ))
            
            # Think time
            await asyncio.sleep(random.uniform(
                self.config.think_time_min,
                self.config.think_time_max
            ))
    
    async def run(self) -> LoadTestResult:
        """Run the load test."""
        await self.setup()
        
        start_time = datetime.now(timezone.utc)
        start = time.time()
        
        # Create async client
        async with httpx.AsyncClient(
            timeout=self.config.request_timeout,
            limits=httpx.Limits(
                max_connections=self.config.concurrent_users * 2,
                max_keepalive_connections=self.config.concurrent_users,
            )
        ) as client:
            # Create user tasks with ramp-up
            tasks = []
            for i in range(self.config.concurrent_users):
                await asyncio.sleep(self.config.ramp_up_seconds / self.config.concurrent_users)
                task = asyncio.create_task(self.run_user(i, client))
                tasks.append(task)
            
            # Run for duration
            await asyncio.sleep(self.config.duration_seconds - self.config.ramp_up_seconds)
            
            # Stop users
            self._stop = True
            
            # Wait for completion
            await asyncio.gather(*tasks, return_exceptions=True)
        
        end_time = datetime.now(timezone.utc)
        duration = time.time() - start
        
        await self.teardown()
        
        # Calculate results
        return self._calculate_results(start_time, end_time, duration)
    
    def _calculate_results(
        self,
        start_time: datetime,
        end_time: datetime,
        duration: float
    ) -> LoadTestResult:
        """Calculate aggregated results."""
        if not self.results:
            return LoadTestResult(
                test_name=self.__class__.__name__,
                start_time=start_time,
                end_time=end_time,
                duration_seconds=duration,
                total_requests=0,
                successful_requests=0,
                failed_requests=0,
                latency_min=0,
                latency_max=0,
                latency_mean=0,
                latency_median=0,
                latency_p90=0,
                latency_p95=0,
                latency_p99=0,
                requests_per_second=0,
                error_rate=1.0,
            )
        
        # Filter successful requests for latency stats
        successful = [r for r in self.results if r.success]
        failed = [r for r in self.results if not r.success]
        
        latencies = [r.latency_ms for r in successful] if successful else [0]
        
        # Status code distribution
        status_codes: dict[int, int] = {}
        for r in self.results:
            status_codes[r.status_code] = status_codes.get(r.status_code, 0) + 1
        
        # Per-endpoint stats
        endpoint_stats: dict[str, dict] = {}
        for r in self.results:
            if r.endpoint not in endpoint_stats:
                endpoint_stats[r.endpoint] = {
                    "total": 0,
                    "success": 0,
                    "failed": 0,
                    "latencies": [],
                }
            endpoint_stats[r.endpoint]["total"] += 1
            if r.success:
                endpoint_stats[r.endpoint]["success"] += 1
                endpoint_stats[r.endpoint]["latencies"].append(r.latency_ms)
            else:
                endpoint_stats[r.endpoint]["failed"] += 1
        
        # Calculate per-endpoint percentiles
        for endpoint, stats in endpoint_stats.items():
            lats = stats["latencies"]
            if lats:
                stats["latency_mean"] = statistics.mean(lats)
                stats["latency_p99"] = np.percentile(lats, 99)
            del stats["latencies"]
        
        return LoadTestResult(
            test_name=self.__class__.__name__,
            start_time=start_time,
            end_time=end_time,
            duration_seconds=duration,
            total_requests=len(self.results),
            successful_requests=len(successful),
            failed_requests=len(failed),
            latency_min=min(latencies),
            latency_max=max(latencies),
            latency_mean=statistics.mean(latencies),
            latency_median=statistics.median(latencies),
            latency_p90=np.percentile(latencies, 90),
            latency_p95=np.percentile(latencies, 95),
            latency_p99=np.percentile(latencies, 99),
            requests_per_second=len(self.results) / duration,
            error_rate=len(failed) / len(self.results) if self.results else 1.0,
            status_code_distribution=status_codes,
            endpoint_stats=endpoint_stats,
        )


# =============================================================================
# Specific Test Scenarios
# =============================================================================

class HealthCheckScenario(LoadTestScenario):
    """Simple health check scenario for baseline."""
    
    async def make_request(self, client: httpx.AsyncClient) -> RequestResult:
        endpoint = "/health"
        start = time.time()
        
        try:
            response = await client.get(f"{self.config.base_url}{endpoint}")
            latency_ms = (time.time() - start) * 1000
            
            return RequestResult(
                endpoint=endpoint,
                method="GET",
                status_code=response.status_code,
                latency_ms=latency_ms,
                success=response.status_code == 200,
            )
        except Exception as e:
            return RequestResult(
                endpoint=endpoint,
                method="GET",
                status_code=0,
                latency_ms=0,
                success=False,
                error=str(e),
            )


class TextQueryScenario(LoadTestScenario):
    """Text query load test scenario."""
    
    SAMPLE_QUERIES = [
        "dashboard with revenue metrics",
        "person standing near whiteboard",
        "laptop on desk",
        "chart showing monthly trends",
        "meeting room with participants",
        "document with signature",
        "map showing locations",
        "graph comparing products",
        "screenshot of mobile app",
        "presentation slide with bullet points",
    ]
    
    async def make_request(self, client: httpx.AsyncClient) -> RequestResult:
        endpoint = "/v1/query/text"
        start = time.time()
        
        try:
            payload = {
                "query": random.choice(self.SAMPLE_QUERIES),
                "user_id": f"load_test_user_{random.randint(1, 100)}",
                "limit": 10,
            }
            
            response = await client.post(
                f"{self.config.base_url}{endpoint}",
                json=payload
            )
            latency_ms = (time.time() - start) * 1000
            
            return RequestResult(
                endpoint=endpoint,
                method="POST",
                status_code=response.status_code,
                latency_ms=latency_ms,
                success=response.status_code in [200, 201],
            )
        except Exception as e:
            return RequestResult(
                endpoint=endpoint,
                method="POST",
                status_code=0,
                latency_ms=0,
                success=False,
                error=str(e),
            )


class MixedWorkloadScenario(LoadTestScenario):
    """Mixed workload simulating real usage patterns."""
    
    # Request distribution (should sum to 1.0)
    REQUEST_DISTRIBUTION = {
        "text_query": 0.50,
        "spatial_query": 0.15,
        "hybrid_query": 0.10,
        "get_memory": 0.15,
        "health": 0.10,
    }
    
    SAMPLE_QUERIES = [
        "chart with data",
        "person at desk",
        "document showing",
        "screenshot of app",
        "meeting room",
    ]
    
    async def make_request(self, client: httpx.AsyncClient) -> RequestResult:
        # Choose request type based on distribution
        r = random.random()
        cumulative = 0
        request_type = "health"
        
        for req_type, prob in self.REQUEST_DISTRIBUTION.items():
            cumulative += prob
            if r <= cumulative:
                request_type = req_type
                break
        
        # Execute appropriate request
        if request_type == "text_query":
            return await self._text_query(client)
        elif request_type == "spatial_query":
            return await self._spatial_query(client)
        elif request_type == "hybrid_query":
            return await self._hybrid_query(client)
        elif request_type == "get_memory":
            return await self._get_memory(client)
        else:
            return await self._health_check(client)
    
    async def _text_query(self, client: httpx.AsyncClient) -> RequestResult:
        endpoint = "/v1/query/text"
        start = time.time()
        
        try:
            response = await client.post(
                f"{self.config.base_url}{endpoint}",
                json={
                    "query": random.choice(self.SAMPLE_QUERIES),
                    "user_id": f"user_{random.randint(1, 100)}",
                    "limit": 10,
                }
            )
            latency_ms = (time.time() - start) * 1000
            
            return RequestResult(
                endpoint=endpoint,
                method="POST",
                status_code=response.status_code,
                latency_ms=latency_ms,
                success=response.status_code in [200, 201],
            )
        except Exception as e:
            return RequestResult(endpoint=endpoint, method="POST", status_code=0, latency_ms=0, success=False, error=str(e))
    
    async def _spatial_query(self, client: httpx.AsyncClient) -> RequestResult:
        endpoint = "/v1/query/spatial"
        start = time.time()
        
        try:
            response = await client.post(
                f"{self.config.base_url}{endpoint}",
                json={
                    "user_id": f"user_{random.randint(1, 100)}",
                    "constraints": [
                        {"subject": "laptop", "relation": "on", "object": "desk"}
                    ],
                    "limit": 10,
                }
            )
            latency_ms = (time.time() - start) * 1000
            
            return RequestResult(
                endpoint=endpoint,
                method="POST",
                status_code=response.status_code,
                latency_ms=latency_ms,
                success=response.status_code in [200, 201],
            )
        except Exception as e:
            return RequestResult(endpoint=endpoint, method="POST", status_code=0, latency_ms=0, success=False, error=str(e))
    
    async def _hybrid_query(self, client: httpx.AsyncClient) -> RequestResult:
        endpoint = "/v1/query/hybrid"
        start = time.time()
        
        try:
            response = await client.post(
                f"{self.config.base_url}{endpoint}",
                json={
                    "user_id": f"user_{random.randint(1, 100)}",
                    "text_query": random.choice(self.SAMPLE_QUERIES),
                    "spatial_constraints": [
                        {"subject": "button", "relation": "inside", "object": "dialog"}
                    ],
                    "limit": 10,
                }
            )
            latency_ms = (time.time() - start) * 1000
            
            return RequestResult(
                endpoint=endpoint,
                method="POST",
                status_code=response.status_code,
                latency_ms=latency_ms,
                success=response.status_code in [200, 201],
            )
        except Exception as e:
            return RequestResult(endpoint=endpoint, method="POST", status_code=0, latency_ms=0, success=False, error=str(e))
    
    async def _get_memory(self, client: httpx.AsyncClient) -> RequestResult:
        endpoint = f"/v1/memories/mem_{random.randint(1, 1000)}"
        start = time.time()
        
        try:
            response = await client.get(
                f"{self.config.base_url}{endpoint}",
                params={"user_id": f"user_{random.randint(1, 100)}"}
            )
            latency_ms = (time.time() - start) * 1000
            
            return RequestResult(
                endpoint="/v1/memories/{id}",
                method="GET",
                status_code=response.status_code,
                latency_ms=latency_ms,
                success=response.status_code in [200, 404],  # 404 is expected
            )
        except Exception as e:
            return RequestResult(endpoint=endpoint, method="GET", status_code=0, latency_ms=0, success=False, error=str(e))
    
    async def _health_check(self, client: httpx.AsyncClient) -> RequestResult:
        endpoint = "/health"
        start = time.time()
        
        try:
            response = await client.get(f"{self.config.base_url}{endpoint}")
            latency_ms = (time.time() - start) * 1000
            
            return RequestResult(
                endpoint=endpoint,
                method="GET",
                status_code=response.status_code,
                latency_ms=latency_ms,
                success=response.status_code == 200,
            )
        except Exception as e:
            return RequestResult(endpoint=endpoint, method="GET", status_code=0, latency_ms=0, success=False, error=str(e))


class SpikeScenario(LoadTestScenario):
    """Spike test - sudden increase in load."""
    
    async def run(self) -> LoadTestResult:
        """Run spike test with varying load."""
        await self.setup()
        
        start_time = datetime.now(timezone.utc)
        start = time.time()
        
        async with httpx.AsyncClient(
            timeout=self.config.request_timeout,
            limits=httpx.Limits(max_connections=500)
        ) as client:
            # Normal load phase
            logger.info("Phase 1: Normal load")
            await self._run_phase(client, self.config.concurrent_users // 2, 15)
            
            # Spike phase
            logger.info("Phase 2: Spike load (5x)")
            await self._run_phase(client, self.config.concurrent_users * 5, 10)
            
            # Recovery phase
            logger.info("Phase 3: Recovery")
            await self._run_phase(client, self.config.concurrent_users // 2, 15)
        
        end_time = datetime.now(timezone.utc)
        duration = time.time() - start
        
        await self.teardown()
        
        return self._calculate_results(start_time, end_time, duration)
    
    async def _run_phase(self, client: httpx.AsyncClient, users: int, duration: float):
        """Run a load phase with specific number of users."""
        self._stop = False
        tasks = [
            asyncio.create_task(self.run_user(i, client))
            for i in range(users)
        ]
        
        await asyncio.sleep(duration)
        self._stop = True
        
        await asyncio.gather(*tasks, return_exceptions=True)
    
    async def make_request(self, client: httpx.AsyncClient) -> RequestResult:
        endpoint = "/v1/query/text"
        start = time.time()
        
        try:
            response = await client.post(
                f"{self.config.base_url}{endpoint}",
                json={
                    "query": "test query",
                    "user_id": f"spike_user_{random.randint(1, 1000)}",
                    "limit": 5,
                }
            )
            latency_ms = (time.time() - start) * 1000
            
            return RequestResult(
                endpoint=endpoint,
                method="POST",
                status_code=response.status_code,
                latency_ms=latency_ms,
                success=response.status_code in [200, 201],
            )
        except Exception as e:
            return RequestResult(endpoint=endpoint, method="POST", status_code=0, latency_ms=0, success=False, error=str(e))


# =============================================================================
# Load Test Runner
# =============================================================================

class LoadTestRunner:
    """Run and report on load tests."""
    
    def __init__(self, config: Optional[LoadTestConfig] = None):
        self.config = config or LoadTestConfig()
        self.results: list[LoadTestResult] = []
    
    async def run_scenario(self, scenario_class: type[LoadTestScenario]) -> LoadTestResult:
        """Run a single scenario."""
        scenario = scenario_class(self.config)
        result = await scenario.run()
        self.results.append(result)
        return result
    
    async def run_all(self) -> list[LoadTestResult]:
        """Run all standard scenarios."""
        scenarios = [
            HealthCheckScenario,
            TextQueryScenario,
            MixedWorkloadScenario,
        ]
        
        results = []
        for scenario_class in scenarios:
            logger.info(f"Running scenario: {scenario_class.__name__}")
            result = await self.run_scenario(scenario_class)
            results.append(result)
            logger.info(f"Completed: {result.requests_per_second:.2f} req/s, P99: {result.latency_p99:.2f}ms")
        
        return results
    
    def generate_report(self, output_path: Optional[str] = None) -> str:
        """Generate comprehensive report."""
        report = f"""
Backtrack Load Test Report
Generated: {datetime.now(timezone.utc).isoformat()}
{'=' * 70}

Configuration:
  Base URL: {self.config.base_url}
  Concurrent Users: {self.config.concurrent_users}
  Duration: {self.config.duration_seconds}s
  Target P99: {self.config.target_p99_latency_ms}ms
  Target Error Rate: {self.config.target_error_rate * 100}%
  Target Throughput: {self.config.target_throughput_rps} req/s

"""
        
        for result in self.results:
            report += result.summary()
            report += "\n"
            
            passed = result.passed(self.config)
            report += f"Status: {'✅ PASSED' if passed else '❌ FAILED'}\n"
            report += "-" * 70 + "\n"
        
        # Overall summary
        if self.results:
            total_requests = sum(r.total_requests for r in self.results)
            total_errors = sum(r.failed_requests for r in self.results)
            avg_throughput = statistics.mean(r.requests_per_second for r in self.results)
            max_p99 = max(r.latency_p99 for r in self.results)
            
            report += f"""
Overall Summary
{'=' * 70}
Total Requests: {total_requests}
Total Errors: {total_errors}
Average Throughput: {avg_throughput:.2f} req/s
Max P99 Latency: {max_p99:.2f}ms
All Tests Passed: {'✅' if all(r.passed(self.config) for r in self.results) else '❌'}
"""
        
        if output_path:
            with open(output_path, "w") as f:
                f.write(report)
            
            # Also write JSON results
            json_path = output_path.replace(".txt", ".json")
            with open(json_path, "w") as f:
                json.dump(
                    {
                        "config": {
                            "base_url": self.config.base_url,
                            "concurrent_users": self.config.concurrent_users,
                            "duration_seconds": self.config.duration_seconds,
                        },
                        "results": [r.to_dict() for r in self.results],
                    },
                    f,
                    indent=2
                )
        
        return report


# =============================================================================
# CLI Entry Point
# =============================================================================

async def main():
    """Main entry point for load testing."""
    import argparse
    
    parser = argparse.ArgumentParser(description="Backtrack Load Testing Suite")
    parser.add_argument("--url", default="http://localhost:8000", help="Base URL")
    parser.add_argument("--users", type=int, default=100, help="Concurrent users")
    parser.add_argument("--duration", type=float, default=60.0, help="Test duration (seconds)")
    parser.add_argument("--scenario", choices=["health", "text", "mixed", "spike", "all"], default="all")
    parser.add_argument("--output", default="load_test_report.txt", help="Output file")
    
    args = parser.parse_args()
    
    config = LoadTestConfig(
        base_url=args.url,
        concurrent_users=args.users,
        duration_seconds=args.duration,
    )
    
    runner = LoadTestRunner(config)
    
    logging.basicConfig(level=logging.INFO)
    
    if args.scenario == "all":
        await runner.run_all()
    elif args.scenario == "health":
        await runner.run_scenario(HealthCheckScenario)
    elif args.scenario == "text":
        await runner.run_scenario(TextQueryScenario)
    elif args.scenario == "mixed":
        await runner.run_scenario(MixedWorkloadScenario)
    elif args.scenario == "spike":
        await runner.run_scenario(SpikeScenario)
    
    report = runner.generate_report(args.output)
    print(report)


if __name__ == "__main__":
    asyncio.run(main())
