from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


class SnapshotRuntimeEvaluatorV01:
    """
    Snapshot runtime evaluator (v0.1).
    Computes per-snapshot and aggregate stability/drift/risk signals.
    """

    REQUIRED_SCOPE_KEYS = ("read_only", "write_only")
    REQUIRED_META_KEYS = (
        "snapshot_id",
        "type",
        "parent",
        "timestamp",
        "sandbox_path",
        "scope",
        "version",
    )

    def __init__(self, out_dir: str = "no_stall/parallel_decision/output") -> None:
        self.out_dir = Path(out_dir)
        self.out_dir.mkdir(parents=True, exist_ok=True)

    def evaluate(self, snapshots: Dict[str, Dict[str, Any]]) -> Dict[str, Any]:
        rows: List[Dict[str, Any]] = []
        for snapshot_type in ("design", "implement", "test"):
            snap = snapshots.get(snapshot_type, {})
            rows.append(self._evaluate_one(snapshot_type, snap))

        avg_stability = self._avg([r["stability_score"] for r in rows])
        avg_drift = self._avg([r["drift_score"] for r in rows])
        avg_risk = self._avg([r["risk_score"] for r in rows])

        result = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "version": "v0.1",
            "summary": {
                "count": len(rows),
                "avg_stability": round(avg_stability, 6),
                "avg_drift": round(avg_drift, 6),
                "avg_risk": round(avg_risk, 6),
            },
            "snapshots": rows,
        }

        out_path = self.out_dir / "snapshot_runtime_eval_v01.json"
        out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        result["output_path"] = str(out_path)
        return result

    def _evaluate_one(self, snapshot_type: str, snap: Dict[str, Any]) -> Dict[str, Any]:
        snapshot_path = Path(str(snap.get("path", "")))
        metadata = snap.get("metadata", {}) if isinstance(snap.get("metadata"), dict) else {}
        metadata_path = snapshot_path / "metadata.json"
        sandbox_path = Path(str(metadata.get("sandbox_path", "")))

        penalty = 0.0
        notes: List[str] = []

        if not snapshot_path.exists():
            penalty += 0.35
            notes.append("snapshot_path_missing")
        if not metadata_path.exists():
            penalty += 0.25
            notes.append("metadata_file_missing")
        if not sandbox_path.exists():
            penalty += 0.25
            notes.append("sandbox_path_missing")

        missing_meta = [k for k in self.REQUIRED_META_KEYS if k not in metadata]
        if missing_meta:
            penalty += min(0.20, 0.03 * len(missing_meta))
            notes.append(f"metadata_keys_missing:{','.join(missing_meta)}")

        scope = metadata.get("scope", {}) if isinstance(metadata.get("scope"), dict) else {}
        for key in self.REQUIRED_SCOPE_KEYS:
            if key not in scope:
                penalty += 0.08
                notes.append(f"scope_{key}_missing")

        write_only = scope.get("write_only", []) if isinstance(scope.get("write_only"), list) else []
        sandbox_in_scope = any(str(sandbox_path) == str(x) for x in write_only) if sandbox_path else False
        if not sandbox_in_scope:
            penalty += 0.12
            notes.append("sandbox_not_in_write_scope")

        stability = max(0.0, min(1.0, 1.0 - penalty))
        drift = max(0.0, min(1.0, penalty))
        risk = max(0.0, min(1.0, 0.25 + 0.75 * drift))

        return {
            "type": snapshot_type,
            "snapshot_id": str(metadata.get("snapshot_id", "")),
            "path": str(snapshot_path),
            "stability_score": round(stability, 6),
            "drift_score": round(drift, 6),
            "risk_score": round(risk, 6),
            "issues": notes,
        }

    @staticmethod
    def _avg(values: List[float]) -> float:
        if not values:
            return 0.0
        return sum(values) / float(len(values))

