"""
Phase 7B/7C Analysis Tools Suite

Five primary analysis tools for operational telemetry:
1. Pressure Histogram - distribution visualization
2. WATCH Frequency Detector - threshold sensitivity
3. Trust Transition Graph - state flow analysis
4. Rollback Timeline - failure pattern tracking
5. Pressure Trajectory Viewer - degradation velocity
"""

from typing import List, Dict, Tuple
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).parent))
from load_phase7_execution_records_v01 import ExecutionRecordLoader


class PressureHistogram:
    """Tool 1: Analyze pressure score distribution."""

    def __init__(self, bin_width: float = 0.1):
        self.bin_width = bin_width
        self.bins = {}

    def compute(self, records: List[Dict]) -> Dict:
        """Generate pressure histogram."""
        if not records:
            return {"error": "No records"}

        pressures = [r["pressure_score"] for r in records]

        # Create bins
        bins = {}
        for p in pressures:
            bin_key = round(p // self.bin_width * self.bin_width, 2)
            bins[bin_key] = bins.get(bin_key, 0) + 1

        sorted_bins = sorted(bins.items())

        return {
            "total": len(pressures),
            "bins": dict(sorted_bins),
            "min": min(pressures),
            "max": max(pressures),
            "avg": sum(pressures) / len(pressures),
            "std": (sum((x - sum(pressures)/len(pressures))**2 for x in pressures) / len(pressures))**0.5,
            "critical_zone": {
                "count": sum(1 for p in pressures if p > 0.5),
                "percentage": 100 * sum(1 for p in pressures if p > 0.5) / len(pressures)
            }
        }

    def ascii_histogram(self, hist: Dict, width: int = 50) -> str:
        """Generate ASCII histogram."""
        if "error" in hist:
            return hist["error"]

        output = []
        output.append("Pressure Histogram")
        output.append("-" * width)

        max_count = max(hist["bins"].values()) if hist["bins"] else 1

        for bin_val, count in hist["bins"].items():
            bar = "*" * int((count / max_count) * width)
            output.append(f"{bin_val:>5.1f} | {bar} ({count})")

        output.append("-" * width)
        output.append(f"Avg: {hist['avg']:.3f} | Std: {hist['std']:.3f}")
        output.append(f"Critical zone (>0.5): {hist['critical_zone']['percentage']:.1f}%")

        return "\n".join(output)


class WATCHFrequencyDetector:
    """Tool 2: Detect WATCH state frequency and threshold sensitivity."""

    def compute(self, records: List[Dict]) -> Dict:
        """Analyze WATCH frequency and patterns."""
        if not records:
            return {"error": "No records"}

        watch_records = [r for r in records if r["trust_state"] == "WATCH"]
        watch_enters = [r for r in records if r["watch_entered"]]
        watch_exits = [r for r in records if r["trust_state"] != "WATCH" and r["previous_trust_state"] == "WATCH"]

        # Pressure at WATCH entry
        watch_enter_pressures = [r["pressure_score"] for r in watch_enters]

        return {
            "total_watch_states": len(watch_records),
            "watch_percentage": 100 * len(watch_records) / len(records),
            "watch_entries": len(watch_enters),
            "watch_exits": len(watch_exits),
            "watch_entry_pressure": {
                "min": min(watch_enter_pressures) if watch_enter_pressures else None,
                "max": max(watch_enter_pressures) if watch_enter_pressures else None,
                "avg": sum(watch_enter_pressures) / len(watch_enter_pressures) if watch_enter_pressures else None
            },
            "threshold_zone": "0.28-0.35 (observed entry range)" if watch_enter_pressures else "No data",
            "sensitivity_assessment": self._assess_sensitivity(len(watch_records), len(records))
        }

    def _assess_sensitivity(self, watch_count: int, total: int) -> str:
        """Assess threshold sensitivity."""
        pct = 100 * watch_count / total if total > 0 else 0
        if pct < 10:
            return "THRESHOLD_HIGH (few WATCH states)"
        elif pct < 25:
            return "THRESHOLD_NORMAL (healthy WATCH frequency)"
        elif pct < 40:
            return "THRESHOLD_MODERATE (moderate oscillation)"
        else:
            return "THRESHOLD_LOW (high WATCH frequency)"


class TrustTransitionGraph:
    """Tool 3: Track trust state transitions."""

    def compute(self, records: List[Dict]) -> Dict:
        """Analyze trust state transitions."""
        if not records:
            return {"error": "No records"}

        transitions = {}
        for record in records:
            from_state = record["previous_trust_state"]
            to_state = record["trust_state"]
            key = f"{from_state} -> {to_state}"
            transitions[key] = transitions.get(key, 0) + 1

        # Distribution by state
        state_dist = {}
        for record in records:
            state = record["trust_state"]
            state_dist[state] = state_dist.get(state, 0) + 1

        return {
            "total_transitions": len(records),
            "unique_transitions": len(transitions),
            "transitions": transitions,
            "state_distribution": state_dist,
            "most_common_transition": max(transitions.items(), key=lambda x: x[1]) if transitions else None
        }

    def ascii_graph(self, graph: Dict) -> str:
        """Generate ASCII representation of state graph."""
        if "error" in graph:
            return graph["error"]

        output = []
        output.append("Trust State Transitions")
        output.append("-" * 50)

        for trans, count in sorted(graph["transitions"].items(), key=lambda x: x[1], reverse=True):
            bar = "*" * count
            output.append(f"{trans:25} | {bar} ({count})")

        output.append("-" * 50)
        output.append("State Distribution:")
        for state, count in sorted(graph["state_distribution"].items()):
            pct = 100 * count / graph["total_transitions"]
            output.append(f"  {state:10} {count:3} ({pct:5.1f}%)")

        return "\n".join(output)


class RollbackTimeline:
    """Tool 4: Analyze rollback events and context."""

    def compute(self, records: List[Dict]) -> Dict:
        """Analyze rollback events."""
        if not records:
            return {"error": "No records"}

        rollbacks = [r for r in records if r["rollback_triggered"]]
        pre_rollback = self._get_pre_rollback_context(records)

        reasons = {}
        for r in rollbacks:
            reason = r.get("rollback_reason", "unknown")
            reasons[reason] = reasons.get(reason, 0) + 1

        return {
            "total_rollbacks": len(rollbacks),
            "rollback_rate": 100 * len(rollbacks) / len(records),
            "rollback_reasons": reasons,
            "pre_rollback_context": {
                "avg_pressure_before": pre_rollback["avg_pressure"],
                "avg_trust_state_before": pre_rollback["trust_dist"],
                "pressure_range": pre_rollback["pressure_range"]
            },
            "recovery_after_rollback": len([r for r in records if r["recovered"]])
        }

    def _get_pre_rollback_context(self, records: List[Dict]) -> Dict:
        """Get context of records leading to rollbacks."""
        rollback_indices = [i for i, r in enumerate(records) if r["rollback_triggered"]]

        if not rollback_indices:
            return {
                "avg_pressure": None,
                "trust_dist": None,
                "pressure_range": None
            }

        pre_pressures = []
        trust_states = []

        for idx in rollback_indices:
            if idx > 0:
                pre_pressures.append(records[idx - 1]["pressure_score"])
                trust_states.append(records[idx - 1]["trust_state"])

        return {
            "avg_pressure": sum(pre_pressures) / len(pre_pressures) if pre_pressures else None,
            "trust_dist": max(set(trust_states), key=trust_states.count) if trust_states else None,
            "pressure_range": (min(pre_pressures), max(pre_pressures)) if pre_pressures else None
        }


class PressureTrajectoryViewer:
    """Tool 5: Visualize pressure evolution and degradation velocity."""

    def compute(self, records: List[Dict]) -> Dict:
        """Analyze pressure trajectory."""
        if not records:
            return {"error": "No records"}

        sorted_records = sorted(records, key=lambda r: r["timestamp"])
        pressures = [r["pressure_score"] for r in sorted_records]

        velocities = []
        for i in range(1, len(pressures)):
            velocities.append(pressures[i] - pressures[i-1])

        return {
            "total_steps": len(pressures),
            "trajectory": pressures,
            "velocity": velocities,
            "degradation_events": len([v for v in velocities if v > 0.05]),
            "recovery_events": len([v for v in velocities if v < -0.05]),
            "avg_step_velocity": sum(velocities) / len(velocities) if velocities else 0,
            "max_single_jump": max(abs(v) for v in velocities) if velocities else 0,
            "critical_zone_time": sum(1 for p in pressures if p > 0.5)
        }

    def ascii_trajectory(self, traj: Dict, height: int = 15, width: int = 50) -> str:
        """Generate ASCII trajectory visualization."""
        if "error" in traj:
            return traj["error"]

        pressures = traj["trajectory"]
        if not pressures:
            return "No data"

        # Normalize to 0-height range
        min_p, max_p = min(pressures), max(pressures)
        range_p = max_p - min_p if max_p > min_p else 1

        output = []
        output.append("Pressure Trajectory")
        output.append("-" * width)

        # Downsample if too many points
        step = max(1, len(pressures) // width)
        sampled = pressures[::step]

        for p in sampled:
            normalized = int((p - min_p) / range_p * height) if range_p > 0 else height // 2
            bar = " " * normalized + "*"
            output.append(f"{p:>6.2f} | {bar}")

        output.append("-" * width)
        output.append(f"Degradation events: {traj['degradation_events']}")
        output.append(f"Recovery events: {traj['recovery_events']}")
        output.append(f"Max jump: {traj['max_single_jump']:.3f}")

        return "\n".join(output)


def run_full_analysis(records: List[Dict]) -> Dict:
    """Run all 5 analysis tools."""
    return {
        "pressure_histogram": PressureHistogram().compute(records),
        "watch_frequency": WATCHFrequencyDetector().compute(records),
        "trust_transitions": TrustTransitionGraph().compute(records),
        "rollback_timeline": RollbackTimeline().compute(records),
        "pressure_trajectory": PressureTrajectoryViewer().compute(records)
    }


if __name__ == "__main__":
    # Test with synthetic data
    import sys

    file_path = sys.argv[1] if len(sys.argv) > 1 else "data/synthetic/phase7c_execution_records_v01.jsonl"

    loader = ExecutionRecordLoader()
    records = loader.load_and_validate(file_path)

    print("=" * 60)
    print("PHASE 7B/7C ANALYSIS TOOLS - SYNTHETIC DATA CALIBRATION")
    print("=" * 60)

    # Tool 1: Pressure Histogram
    print("\n[TOOL 1] PRESSURE HISTOGRAM")
    print("-" * 60)
    hist_tool = PressureHistogram()
    hist = hist_tool.compute(records)
    print(hist_tool.ascii_histogram(hist))

    # Tool 2: WATCH Frequency
    print("\n[TOOL 2] WATCH FREQUENCY DETECTOR")
    print("-" * 60)
    watch_tool = WATCHFrequencyDetector()
    watch = watch_tool.compute(records)
    print(f"Total WATCH states: {watch['total_watch_states']} ({watch['watch_percentage']:.1f}%)")
    print(f"WATCH entries: {watch['watch_entries']}")
    print(f"Threshold zone: {watch['threshold_zone']}")
    print(f"Sensitivity: {watch['sensitivity_assessment']}")

    # Tool 3: Trust Transitions
    print("\n[TOOL 3] TRUST TRANSITION GRAPH")
    print("-" * 60)
    trans_tool = TrustTransitionGraph()
    trans = trans_tool.compute(records)
    print(trans_tool.ascii_graph(trans))

    # Tool 4: Rollback Timeline
    print("\n[TOOL 4] ROLLBACK TIMELINE")
    print("-" * 60)
    rb_tool = RollbackTimeline()
    rb = rb_tool.compute(records)
    print(f"Total rollbacks: {rb['total_rollbacks']} ({rb['rollback_rate']:.1f}%)")
    print(f"Rollback reasons: {rb['rollback_reasons']}")
    print(f"Recovery after rollback: {rb['recovery_after_rollback']} cases")
    if rb['pre_rollback_context']['avg_pressure_before']:
        print(f"Avg pressure before rollback: {rb['pre_rollback_context']['avg_pressure_before']:.3f}")

    # Tool 5: Trajectory
    print("\n[TOOL 5] PRESSURE TRAJECTORY VIEWER")
    print("-" * 60)
    traj_tool = PressureTrajectoryViewer()
    traj = traj_tool.compute(records)
    print(traj_tool.ascii_trajectory(traj))

    print("\n" + "=" * 60)
    print("CALIBRATION COMPLETE")
    print("=" * 60)
