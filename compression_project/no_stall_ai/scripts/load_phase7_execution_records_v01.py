"""
Normalized execution record loader for Phase 7B/7C analysis.

Ensures all analysis tools consume consistent schema regardless of source.
"""

import json
from pathlib import Path
from typing import List, Dict, Optional
from datetime import datetime


class ExecutionRecordLoader:
    """Load and normalize execution records from multiple sources."""

    REQUIRED_FIELDS = {
        "execution_id",
        "timestamp",
        "phase",
        "pressure_score",
        "trust_state",
        "previous_trust_state",
        "watch_entered",
        "rollback_triggered",
        "rollback_reason",
        "recovered",
        "source",
        "synthetic"
    }

    TRUST_STATES = {"TRUSTED", "WATCH", "REVIEW", "UNTRUST"}
    PRESSURE_RANGE = (0.0, 1.0)

    def __init__(self):
        self.records = []
        self.validation_errors = []

    def load_jsonl(self, file_path: str) -> List[Dict]:
        """Load execution records from JSONL file."""
        file_path = Path(file_path)
        if not file_path.exists():
            raise FileNotFoundError(f"File not found: {file_path}")

        records = []
        with open(file_path, 'r') as f:
            for line_num, line in enumerate(f, 1):
                try:
                    record = json.loads(line.strip())
                    if record:  # Skip empty lines
                        records.append(record)
                except json.JSONDecodeError as e:
                    self.validation_errors.append(
                        f"Line {line_num}: {e}"
                    )

        return records

    def validate_record(self, record: Dict, record_id: str = "") -> bool:
        """Validate single record has required fields and valid values."""
        if not isinstance(record, dict):
            self.validation_errors.append(f"{record_id}: Not a dict")
            return False

        # Check required fields
        missing = self.REQUIRED_FIELDS - set(record.keys())
        if missing:
            self.validation_errors.append(
                f"{record_id}: Missing fields {missing}"
            )
            return False

        # Validate trust_state
        if record["trust_state"] not in self.TRUST_STATES:
            self.validation_errors.append(
                f"{record_id}: Invalid trust_state '{record['trust_state']}'"
            )
            return False

        # Validate pressure range
        if not isinstance(record["pressure_score"], (int, float)):
            self.validation_errors.append(
                f"{record_id}: pressure_score not numeric"
            )
            return False

        p = record["pressure_score"]
        if not (self.PRESSURE_RANGE[0] <= p <= self.PRESSURE_RANGE[1]):
            self.validation_errors.append(
                f"{record_id}: pressure_score {p} out of range {self.PRESSURE_RANGE}"
            )
            return False

        # Validate boolean fields
        for field in ["watch_entered", "rollback_triggered", "recovered", "synthetic"]:
            if not isinstance(record[field], bool):
                self.validation_errors.append(
                    f"{record_id}: {field} not boolean"
                )
                return False

        return True

    def load_and_validate(self, file_path: str) -> List[Dict]:
        """Load JSONL and validate all records."""
        records = self.load_jsonl(file_path)

        valid_records = []
        for i, record in enumerate(records):
            exec_id = record.get("execution_id", f"record_{i}")
            if self.validate_record(record, exec_id):
                valid_records.append(record)

        self.records = valid_records
        return valid_records

    def get_validation_summary(self) -> Dict:
        """Return validation summary."""
        return {
            "total_loaded": len(self.records),
            "errors": len(self.validation_errors),
            "error_messages": self.validation_errors[:10]  # First 10 errors
        }

    def filter_by_synthetic(self, only_synthetic: bool = False) -> List[Dict]:
        """Filter records by synthetic flag."""
        if only_synthetic:
            return [r for r in self.records if r.get("synthetic", False)]
        else:
            return [r for r in self.records if not r.get("synthetic", False)]

    def get_pressure_distribution(self) -> Dict:
        """Calculate pressure score statistics."""
        if not self.records:
            return {}

        pressures = [r["pressure_score"] for r in self.records]
        return {
            "count": len(pressures),
            "min": min(pressures),
            "max": max(pressures),
            "avg": sum(pressures) / len(pressures),
            "std": (sum((x - sum(pressures)/len(pressures))**2 for x in pressures) / len(pressures))**0.5
        }

    def get_trust_distribution(self) -> Dict:
        """Calculate trust state distribution."""
        if not self.records:
            return {}

        dist = {}
        for record in self.records:
            state = record["trust_state"]
            dist[state] = dist.get(state, 0) + 1

        return dist

    def get_rollback_count(self) -> int:
        """Count rollback events."""
        return sum(1 for r in self.records if r["rollback_triggered"])

    def get_watch_entered_count(self) -> int:
        """Count WATCH enter events."""
        return sum(1 for r in self.records if r["watch_entered"])

    def get_recovery_count(self) -> int:
        """Count recovery events."""
        return sum(1 for r in self.records if r["recovered"])

    def get_pressure_trajectory(self) -> List[float]:
        """Get ordered pressure sequence."""
        sorted_records = sorted(self.records, key=lambda r: r["timestamp"])
        return [r["pressure_score"] for r in sorted_records]


def load_execution_records(file_path: str, validate: bool = True) -> tuple[List[Dict], Dict]:
    """
    Convenience function to load and optionally validate execution records.

    Returns:
        (records, validation_summary)
    """
    loader = ExecutionRecordLoader()

    if validate:
        records = loader.load_and_validate(file_path)
        summary = loader.get_validation_summary()
    else:
        records = loader.load_jsonl(file_path)
        summary = {"loaded": len(records), "validated": False}

    return records, summary


if __name__ == "__main__":
    # Test with synthetic data
    import sys

    if len(sys.argv) > 1:
        file_path = sys.argv[1]
    else:
        file_path = "data/synthetic/phase7c_execution_records_v01.jsonl"

    print(f"Loading: {file_path}")
    loader = ExecutionRecordLoader()
    records = loader.load_and_validate(file_path)

    print(f"\nLoaded {len(records)} records")
    print(f"Validation: {loader.get_validation_summary()}")
    print(f"\nPressure distribution: {loader.get_pressure_distribution()}")
    print(f"Trust distribution: {loader.get_trust_distribution()}")
    print(f"Rollbacks: {loader.get_rollback_count()}")
    print(f"Watch enters: {loader.get_watch_entered_count()}")
    print(f"Recoveries: {loader.get_recovery_count()}")
