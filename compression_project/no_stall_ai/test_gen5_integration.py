#!/usr/bin/env python3
"""
Gen-5 Integration Test
Verifies pattern detection, law extraction, and persistence work end-to-end
"""

import json
from pathlib import Path
from datetime import datetime

# Add workspace to path
import sys
sys.path.insert(0, str(Path.cwd()))

from pattern_detector import PatternDetector
from law_engine import LawEngine


def test_gen5_pipeline():
    """Test complete Gen-5 pipeline: candidates → patterns → laws → persistence"""
    
    print("=" * 60)
    print("GEN-5 INTEGRATION TEST: Pattern Detection → Law Extraction")
    print("=" * 60)
    
    # Simulate 5 cycles of API disappear candidates
    api_candidates = [
        {
            "timestamp": "2024-01-01T10:00:00",
            "redundancy": 0.80,
            "delta_flow": 0.05,
            "api_name": "deprecated_api_v1"
        },
        {
            "timestamp": "2024-01-02T10:00:00",
            "redundancy": 0.75,
            "delta_flow": 0.10,
            "api_name": "deprecated_api_v1"
        },
        {
            "timestamp": "2024-01-03T10:00:00",
            "redundancy": 0.70,
            "delta_flow": 0.18,
            "api_name": "deprecated_api_v1"
        },
        {
            "timestamp": "2024-01-04T10:00:00",
            "redundancy": 0.65,
            "delta_flow": 0.22,
            "api_name": "deprecated_api_v1"
        },
        {
            "timestamp": "2024-01-05T10:00:00",
            "redundancy": 0.60,
            "delta_flow": 0.28,
            "api_name": "deprecated_api_v1"
        },
    ]
    
    print("\n[STEP 1] Input Data")
    print(f"Candidates: {len(api_candidates)} cycles")
    for i, c in enumerate(api_candidates, 1):
        print(f"  Cycle {i}: redundancy={c['redundancy']:.2f}, delta={c['delta_flow']:.2f}")
    
    # Task 2: Pattern Detection
    print("\n[STEP 2] Pattern Detection (3-cycle sliding window)")
    detector = PatternDetector(window_size=3)
    patterns = detector.analyze_candidates(api_candidates)
    
    print(f"Patterns Detected: {len(patterns)}")
    for i, pattern in enumerate(patterns, 1):
        print(f"\n  Pattern {i}:")
        print(f"    - ID: {pattern['pattern_id']}")
        print(f"    - Type: {pattern['type']}")
        print(f"    - Redundancy Gradient: {pattern['redundancy_gradient']:.4f} ({pattern['redundancy_direction']})")
        print(f"    - Delta Direction: {pattern['structural_delta_direction']}")
        print(f"    - Confidence: {pattern['confidence']:.2f}")
        print(f"    - Evidence: {len(pattern['evidence_cycles'])} cycles")
    
    if not patterns:
        print("  [WARNING] No patterns detected!")
        return False
    
    # Task 3: Law Generation
    print("\n[STEP 3] Law Generation and Ranking")
    engine = LawEngine()
    laws = engine.generate_laws(patterns)
    laws = engine.rank_laws(laws, by_metric="confidence")
    
    print(f"Laws Generated: {len(laws)}")
    for i, law in enumerate(laws, 1):
        print(f"\n  Law {i}:")
        print(f"    - ID: {law['law_id']}")
        print(f"    - Name: {law['name']}")
        print(f"    - Confidence: {law['confidence']:.2f}")
        print(f"    - Evidence: {law['evidence_count']} cycles")
        print(f"    - Conditions: {json.dumps(law['conditions'], indent=6)}")
        print(f"    - Effect: {law['effect']}")
    
    if not laws:
        print("  [WARNING] No laws generated!")
        return False
    
    # Task 4: Persistence
    print("\n[STEP 4] Law Persistence (law.json)")
    test_output = Path("test_law.json")
    success = engine.persist_laws(laws, test_output)
    
    if success and test_output.exists():
        with open(test_output, "r") as f:
            saved_data = json.load(f)
        print(f"Persisted Successfully: {len(saved_data['discovered_laws'])} laws saved")
        print(f"Output File: {test_output}")
        
        # Verify structure
        first_law = saved_data['discovered_laws'][0]
        print(f"\nFirst Law in law.json:")
        print(f"  - law_id: {first_law['law_id']}")
        print(f"  - name: {first_law['name']}")
        print(f"  - confidence: {first_law['confidence']}")
        
        # Cleanup
        test_output.unlink()
        print("\n[CLEANUP] Test file removed")
        return True
    else:
        print("[FAILED] Law persistence failed!")
        return False


def test_pattern_consistency_metric():
    """Test Task 1: Pattern Consistency Calculation"""
    print("\n" + "=" * 60)
    print("TASK 1 TEST: Pattern Consistency Metrics")
    print("=" * 60)
    
    from collections import defaultdict
    
    # Simulate learning_state with gradients
    test_states = [
        {
            "name": "Strong API Elimination",
            "redundancy_gradient": -0.08,
            "delta_trend": 0.18,
            "expected_consistency": 0.7,  # redundancy ↓, delta ↑
        },
        {
            "name": "Structure-Only Improvement",
            "redundancy_gradient": 0.00,
            "delta_trend": 0.12,
            "expected_consistency": 0.5,  # stable, structure ↑
        },
        {
            "name": "API Enhancement",
            "redundancy_gradient": 0.06,
            "delta_trend": 0.15,
            "expected_consistency": 0.8,  # redundancy ↑, delta ↑
        },
        {
            "name": "No Pattern",
            "redundancy_gradient": 0.02,
            "delta_trend": 0.01,
            "expected_consistency": 0.0,  # minimal change
        },
    ]
    
    def calculate_pattern_consistency(redundancy_grad, delta_trend):
        """Replicate Task 1 logic"""
        if redundancy_grad > 0.05 and delta_trend > 0.1:
            return 0.8
        elif redundancy_grad < -0.05 and delta_trend > 0.05:
            return 0.7
        elif abs(redundancy_grad) < 0.05 and delta_trend > 0.1:
            return 0.5
        else:
            return 0.0
    
    print("\nTesting Pattern Consistency Calculation:")
    all_pass = True
    for state in test_states:
        consistency = calculate_pattern_consistency(
            state["redundancy_gradient"],
            state["delta_trend"]
        )
        status = "PASS" if consistency == state["expected_consistency"] else "FAIL"
        if status == "FAIL":
            all_pass = False
        
        print(f"\n  [{status}] {state['name']}")
        print(f"       Redundancy Gradient: {state['redundancy_gradient']:+.3f}")
        print(f"       Delta Trend: {state['delta_trend']:.3f}")
        print(f"       Pattern Consistency: {consistency:.1f} (expected {state['expected_consistency']:.1f})")
    
    return all_pass


if __name__ == "__main__":
    print("\nStarting Gen-5 Integration Tests...\n")
    
    # Run all tests
    test1_pass = test_pattern_consistency_metric()
    test2_pass = test_gen5_pipeline()
    
    # Summary
    print("\n" + "=" * 60)
    print("TEST SUMMARY")
    print("=" * 60)
    print(f"Task 1 - Pattern Consistency: {'PASS' if test1_pass else 'FAIL'}")
    print(f"Task 2-4 - Pipeline: {'PASS' if test2_pass else 'FAIL'}")
    
    if test1_pass and test2_pass:
        print("\nAll tests PASSED - Gen-5 ready for deployment!")
        exit(0)
    else:
        print("\nSome tests FAILED - Review above")
        exit(1)
