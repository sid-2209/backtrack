#!/usr/bin/env python3
"""
Backtrack VLM Quality Gates

Validates VLM-specific quality metrics against defined thresholds.
Used in CI/CD pipelines to ensure accuracy standards.
"""

import argparse
import json
import sys
from dataclasses import dataclass
from typing import Optional


@dataclass
class QualityGate:
    """Quality gate definition."""
    name: str
    metric_key: str
    threshold: float
    comparison: str = "gte"  # gte, lte, gt, lt


# Define quality gates for VLM features
VLM_QUALITY_GATES = [
    QualityGate("Scene Graph Accuracy", "scene_graph_f1", 0.85),
    QualityGate("Cross-Modal Recall@10", "cross_modal_recall_10", 0.90),
    QualityGate("Spatial Reasoning Accuracy", "spatial_reasoning_accuracy", 0.88),
    QualityGate("Object Detection Recall", "object_detection_recall", 0.90),
    QualityGate("Visual Similarity P99", "visual_similarity_p99_ms", 80.0, "lte"),
    QualityGate("Video Frame Retrieval P99", "video_frame_p99_ms", 120.0, "lte"),
    QualityGate("Attention Pattern Match", "attention_match_accuracy", 0.90),
    QualityGate("Embedding Latency P99", "embedding_latency_p99_ms", 20.0, "lte"),
]


def check_gate(gate: QualityGate, value: Optional[float]) -> tuple[bool, str]:
    """
    Check if a value passes a quality gate.
    
    Returns:
        tuple of (passed, message)
    """
    if value is None:
        return False, f"❌ {gate.name}: Missing metric '{gate.metric_key}'"
    
    if gate.comparison == "gte":
        passed = value >= gate.threshold
        direction = ">="
    elif gate.comparison == "lte":
        passed = value <= gate.threshold
        direction = "<="
    elif gate.comparison == "gt":
        passed = value > gate.threshold
        direction = ">"
    else:  # lt
        passed = value < gate.threshold
        direction = "<"
    
    status = "✓" if passed else "❌"
    return passed, f"{status} {gate.name}: {value:.3f} {direction} {gate.threshold:.3f}"


def main():
    parser = argparse.ArgumentParser(
        description="Check VLM quality gates against benchmark results"
    )
    parser.add_argument(
        "results_file",
        help="JSON file with benchmark results"
    )
    parser.add_argument(
        "--scene-graph-accuracy",
        type=float,
        default=0.85,
        help="Scene graph F1 threshold (default: 0.85)"
    )
    parser.add_argument(
        "--cross-modal-recall",
        type=float,
        default=0.90,
        help="Cross-modal recall@10 threshold (default: 0.90)"
    )
    parser.add_argument(
        "--spatial-reasoning",
        type=float,
        default=0.88,
        help="Spatial reasoning accuracy threshold (default: 0.88)"
    )
    parser.add_argument(
        "--output",
        choices=["text", "json"],
        default="text",
        help="Output format"
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Fail on any missing metric"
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
        print(f"Error: Invalid JSON in results file: {e}")
        sys.exit(1)
    
    # Update thresholds from CLI args
    for gate in VLM_QUALITY_GATES:
        if gate.name == "Scene Graph Accuracy":
            gate.threshold = args.scene_graph_accuracy
        elif gate.name == "Cross-Modal Recall@10":
            gate.threshold = args.cross_modal_recall
        elif gate.name == "Spatial Reasoning Accuracy":
            gate.threshold = args.spatial_reasoning
    
    # Check all gates
    gate_results = []
    all_passed = True
    
    for gate in VLM_QUALITY_GATES:
        value = results.get(gate.metric_key)
        passed, message = check_gate(gate, value)
        
        gate_results.append({
            "name": gate.name,
            "metric": gate.metric_key,
            "threshold": gate.threshold,
            "value": value,
            "passed": passed,
            "message": message,
        })
        
        if not passed:
            if value is not None or args.strict:
                all_passed = False
    
    # Output results
    if args.output == "json":
        output = {
            "all_passed": all_passed,
            "gates": gate_results,
        }
        print(json.dumps(output, indent=2))
    else:
        print("\n" + "=" * 60)
        print("BACKTRACK VLM QUALITY GATES")
        print("=" * 60 + "\n")
        
        for result in gate_results:
            print(result["message"])
        
        print("\n" + "-" * 60)
        if all_passed:
            print("✓ ALL QUALITY GATES PASSED")
        else:
            print("❌ QUALITY GATE FAILURES DETECTED")
        print("-" * 60 + "\n")
    
    sys.exit(0 if all_passed else 1)


if __name__ == "__main__":
    main()
