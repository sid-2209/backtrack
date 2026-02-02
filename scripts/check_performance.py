#!/usr/bin/env python3
"""
Backtrack Performance Check

Validates performance metrics against SLA requirements.
"""

import argparse
import json
import sys
from dataclasses import dataclass
from typing import Optional


@dataclass
class PerformanceThreshold:
    """Performance threshold definition."""
    name: str
    metric_key: str
    threshold: float
    unit: str = "ms"


PERFORMANCE_THRESHOLDS = [
    PerformanceThreshold("Embedding Latency P99", "embedding_p99", 20.0),
    PerformanceThreshold("Query Latency P99 (10M)", "query_p99_10m", 50.0),
    PerformanceThreshold("Query Latency P99 (1B)", "query_p99_1b", 80.0),
    PerformanceThreshold("Query Latency P99 (10B)", "query_p99_10b", 100.0),
    PerformanceThreshold("Scene Graph Generation", "scene_graph_latency", 150.0),
    PerformanceThreshold("Visual Similarity P99", "similarity_p99", 80.0),
    PerformanceThreshold("Video Frame Retrieval P99", "video_frame_p99", 120.0),
    PerformanceThreshold("Cross-Modal Query P99", "cross_modal_p99", 100.0),
    PerformanceThreshold("Ingestion Throughput", "ingestion_throughput", 500.0, "img/s"),
]


def check_threshold(threshold: PerformanceThreshold, value: Optional[float]) -> tuple[bool, str]:
    """Check if a value meets performance threshold."""
    if value is None:
        return True, f"⚠️  {threshold.name}: Not measured"
    
    if threshold.unit == "img/s":
        # Higher is better for throughput
        passed = value >= threshold.threshold
        direction = ">="
    else:
        # Lower is better for latency
        passed = value <= threshold.threshold
        direction = "<="
    
    status = "✓" if passed else "❌"
    return passed, f"{status} {threshold.name}: {value:.1f}{threshold.unit} {direction} {threshold.threshold:.1f}{threshold.unit}"


def main():
    parser = argparse.ArgumentParser(
        description="Check performance metrics against thresholds"
    )
    parser.add_argument(
        "results_file",
        help="JSON file with benchmark results"
    )
    parser.add_argument(
        "--embedding-latency",
        type=float,
        default=20.0,
        help="Embedding latency P99 threshold in ms (default: 20)"
    )
    parser.add_argument(
        "--query-latency",
        type=float,
        default=100.0,
        help="Query latency P99 threshold in ms (default: 100)"
    )
    parser.add_argument(
        "--output",
        choices=["text", "json"],
        default="text",
        help="Output format"
    )
    
    args = parser.parse_args()
    
    # Load results
    try:
        with open(args.results_file) as f:
            results = json.load(f)
    except FileNotFoundError:
        print(f"Error: Results file not found: {args.results_file}")
        sys.exit(1)
    except json.JSONDecodeError as e:
        print(f"Error: Invalid JSON: {e}")
        sys.exit(1)
    
    # Update thresholds
    for t in PERFORMANCE_THRESHOLDS:
        if t.name == "Embedding Latency P99":
            t.threshold = args.embedding_latency
        elif "Query" in t.name and "10B" in t.name:
            t.threshold = args.query_latency
    
    # Check all thresholds
    threshold_results = []
    all_passed = True
    
    for t in PERFORMANCE_THRESHOLDS:
        value = results.get(t.metric_key)
        passed, message = check_threshold(t, value)
        
        threshold_results.append({
            "name": t.name,
            "metric": t.metric_key,
            "threshold": t.threshold,
            "value": value,
            "passed": passed,
            "message": message,
        })
        
        if value is not None and not passed:
            all_passed = False
    
    # Output
    if args.output == "json":
        print(json.dumps({
            "all_passed": all_passed,
            "thresholds": threshold_results,
        }, indent=2))
    else:
        print("\n" + "=" * 60)
        print("BACKTRACK PERFORMANCE CHECK")
        print("=" * 60 + "\n")
        
        for result in threshold_results:
            print(result["message"])
        
        print("\n" + "-" * 60)
        if all_passed:
            print("✓ ALL PERFORMANCE THRESHOLDS MET")
        else:
            print("❌ PERFORMANCE THRESHOLD VIOLATIONS")
        print("-" * 60 + "\n")
    
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
