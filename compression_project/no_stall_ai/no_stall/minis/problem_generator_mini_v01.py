from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, List


@dataclass
class ProblemGeneratorMiniV01:
    default_max_items: int = 5

    def generate(self, observation: Dict[str, Any], max_items: int | None = None) -> List[Dict[str, Any]]:
        limit = max_items if isinstance(max_items, int) and max_items > 0 else self.default_max_items
        return generate_problems_v01(observation, max_items=limit)


def _severity_from_drift(drift_likelihood: float) -> str:
    if drift_likelihood >= 0.7:
        return "high"
    if drift_likelihood >= 0.4:
        return "medium"
    return "low"


def generate_problems_v01(observation: Dict[str, Any], max_items: int = 5) -> List[Dict[str, Any]]:
    drift = float(observation.get("drift_likelihood", 0.0) or 0.0)
    contradiction_count = int(observation.get("contradiction_count", 0) or 0)
    unresolved = observation.get("unresolved_topics", [])
    anomaly_flags = observation.get("anomaly_flags", [])
    if not isinstance(unresolved, list):
        unresolved = []
    if not isinstance(anomaly_flags, list):
        anomaly_flags = []

    severity = _severity_from_drift(drift)
    problems: List[Dict[str, Any]] = []

    if drift > 0.0:
        problems.append(
            {
                "id": "P-DRIFT-001",
                "kind": "drift_control",
                "prompt": "現在のドリフトを下げるための最小変更案を作成せよ。",
                "severity": severity,
                "signals": {"drift_likelihood": drift},
            }
        )

    if contradiction_count > 0:
        problems.append(
            {
                "id": "P-CONTRA-001",
                "kind": "contradiction_resolution",
                "prompt": "矛盾を減らすため、ルールと回答方針の整合案を提示せよ。",
                "severity": "high" if contradiction_count >= 3 else "medium",
                "signals": {"contradiction_count": contradiction_count},
            }
        )

    for i, topic in enumerate(unresolved[:max(0, max_items - len(problems))], start=1):
        problems.append(
            {
                "id": f"P-TOPIC-{i:03d}",
                "kind": "topic_resolution",
                "prompt": f"未解決トピック '{topic}' を解決するための具体手順を作成せよ。",
                "severity": "medium",
                "signals": {"topic": str(topic)},
            }
        )

    for i, flag in enumerate(anomaly_flags[:max(0, max_items - len(problems))], start=1):
        problems.append(
            {
                "id": f"P-ANOM-{i:03d}",
                "kind": "anomaly_mitigation",
                "prompt": f"異常フラグ '{flag}' を抑制するガード条件を提案せよ。",
                "severity": "medium",
                "signals": {"flag": str(flag)},
            }
        )

    return problems[: max(1, max_items)]

