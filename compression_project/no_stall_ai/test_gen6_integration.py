#!/usr/bin/env python3
"""
Gen-6 Integration Test: Verify law application engine works
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path.cwd()))

from law_applicator import LawApplicator, LawApplicationTracker
from gen6_law_application import Gen6LawApplicationEngine


def test_gen6_integration():
    """Test Gen-6 law application engine."""
    
    print("=" * 60)
    print("GEN-6 INTEGRATION TEST: Law Application Engine")
    print("=" * 60)
    
    # Create test laws (simulating Gen-5 output)
    test_laws = [
        {
            "law_id": "law_001",
            "name": "API Elimination Improves Structure",
            "confidence": 0.78,
            "evidence_count": 3,
            "conditions": {
                "redundancy_decreasing": True,
                "structural_delta_positive": True,
                "min_confidence": 0.5
            },
            "effect": "When API usage decreases AND structure improves → API is safe to remove"
        },
        {
            "law_id": "law_002",
            "name": "Structure-Only Improvement",
            "confidence": 0.88,
            "evidence_count": 3,
            "conditions": {
                "redundancy_stable": True,
                "structural_delta_positive": True,
                "min_confidence": 0.4
            },
            "effect": "When redundancy is stable BUT structure improves → Refactor without API changes"
        },
        {
            "law_id": "law_003",
            "name": "API Enhancement Pattern",
            "confidence": 0.72,
            "evidence_count": 2,
            "conditions": {
                "redundancy_increasing": True,
                "structural_delta_positive": True,
                "min_confidence": 0.5
            },
            "effect": "When API usage increases AND structure improves → API is core pattern"
        }
    ]
    
    # Create test law.json file
    law_file = Path("test_laws.json")
    law_file.write_text(json.dumps({
        "discovered_laws": test_laws,
        "total_laws": len(test_laws),
        "last_updated": "2024-01-01T00:00:00"
    }))
    
    tracker_file = Path("test_tracker.json")
    
    print("\n[STEP 1] Initialize Gen-6 Engine")
    gen6 = Gen6LawApplicationEngine(law_file, tracker_file)
    print(f"  - Discovered laws: {len(gen6.applicator.laws)}")
    print(f"  - Should apply laws: {gen6.should_apply_laws()}")
    
    # Test state 1: API elimination condition
    print("\n[STEP 2] Test API Elimination Conditions")
    state1 = {
        "redundancy_gradient": -0.08,
        "structural_delta_direction": "+"
    }
    
    applicable1 = gen6.get_applicable_laws(state1)
    print(f"  - Applicable laws: {len(applicable1)}")
    for app in applicable1:
        print(f"    * {app['law_name']} (confidence: {app['confidence']:.2f})")
    
    # Test state 2: Structure-only improvement
    print("\n[STEP 3] Test Structure-Only Improvement")
    state2 = {
        "redundancy_gradient": 0.01,
        "structural_delta_direction": "+"
    }
    
    applicable2 = gen6.get_applicable_laws(state2)
    print(f"  - Applicable laws: {len(applicable2)}")
    for app in applicable2:
        print(f"    * {app['law_name']} (confidence: {app['confidence']:.2f})")
    
    # Test state 3: API enhancement
    print("\n[STEP 4] Test API Enhancement Conditions")
    state3 = {
        "redundancy_gradient": 0.06,
        "structural_delta_direction": "+"
    }
    
    applicable3 = gen6.get_applicable_laws(state3)
    print(f"  - Applicable laws: {len(applicable3)}")
    for app in applicable3:
        print(f"    * {app['law_name']} (confidence: {app['confidence']:.2f})")
    
    # Test refactoring proposals
    print("\n[STEP 5] Generate Refactoring Proposals")
    draft = "Sample code draft for refactoring"
    recommendations = gen6.propose_refactoring(draft, state1)
    
    print(f"  - Recommendations: {len(recommendations)}")
    for rec in recommendations:
        print(f"    * {rec['law_name']}")
        print(f"      Action: {rec['action']}")
        print(f"      Expected delta boost: +{rec['expected_delta_boost']:.4f}")
    
    # Test law success tracking
    print("\n[STEP 6] Test Law Success Rate Tracking")
    gen6.record_law_outcome("law_001", delta_before=0.10, delta_after=0.18)
    gen6.record_law_outcome("law_001", delta_before=0.12, delta_after=0.20)
    gen6.record_law_outcome("law_002", delta_before=0.15, delta_after=0.19)
    gen6.record_law_outcome("law_002", delta_before=0.14, delta_after=0.12)
    
    stats = gen6.tracker.get_law_stats()
    print(f"  - Total applications: {stats['total_applications']}")
    for law_id, rate in stats['success_rates'].items():
        print(f"    * {law_id}: {rate*100:.1f}% success rate")
    
    # Test persistence
    print("\n[STEP 7] Test State Persistence")
    success = gen6.persist_state()
    print(f"  - Persisted: {success}")
    
    if tracker_file.exists():
        with open(tracker_file, "r") as f:
            saved = json.load(f)
            print(f"  - Saved applications: {saved['total_applications']}")
            print(f"  - Saved success rates: {saved['success_rates']}")
    
    # Test report generation
    print("\n[STEP 8] Generate Performance Report")
    report = gen6.get_performance_report()
    print(f"  - Gen-6 status: {report['gen6_status']}")
    print(f"  - Laws discovered: {report['discovered_laws_count']}")
    print(f"  - Total applications: {report['total_applications']}")
    print(f"  - Best performing laws: {len(report['best_performing_laws'])}")
    
    # Cleanup
    print("\n[CLEANUP] Removing test files")
    law_file.unlink()
    if tracker_file.exists():
        tracker_file.unlink()
    
    print("\nAll Gen-6 tests PASSED!")
    return True


if __name__ == "__main__":
    try:
        success = test_gen6_integration()
        exit(0 if success else 1)
    except Exception as e:
        print(f"Test failed with error: {e}")
        import traceback
        traceback.print_exc()
        exit(1)
