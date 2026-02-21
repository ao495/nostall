from __future__ import annotations

from no_stall_ai.no_stall.codegen.fusion_cluster_detection import detect_fusion_clusters


def test_fusion_cluster_detection_basic() -> None:
    points = [
        {"mode": "m1", "cause": "c1", "terms": "t", "x": 0.0, "y": 0.0, "count": 5, "success_rate": 0.8},
        {"mode": "m1", "cause": "c1", "terms": "t", "x": 0.05, "y": 0.03, "count": 4, "success_rate": 0.7},
        {"mode": "m1", "cause": "c2", "terms": "t", "x": 0.08, "y": 0.01, "count": 3, "success_rate": 0.75},
        {"mode": "m2", "cause": "c3", "terms": "t", "x": 2.0, "y": 2.0, "count": 5, "success_rate": 0.6},
    ]
    out = detect_fusion_clusters(points, min_samples=3, eps=0.2)
    assert "clusters" in out
    assert out["clusters"]


def test_fusion_cluster_detection_all_noise() -> None:
    points = [
        {"mode": "m1", "cause": "c1", "terms": "t", "x": 0.0, "y": 0.0, "count": 1, "success_rate": 0.5},
        {"mode": "m2", "cause": "c2", "terms": "t", "x": 1.0, "y": 1.0, "count": 1, "success_rate": 0.5},
    ]
    out = detect_fusion_clusters(points, min_samples=3, eps=0.1)
    assert out["clusters"] == []
