from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional


@dataclass
class ClusterSummary:
    cluster_id: str
    laws: List[str] = field(default_factory=list)
    phase_hint: str = "exploration"
    drift_score: float = 0.0
    stability: float = 0.0


class LawClusterService:
    """Minimal law clustering stub for Day-5."""

    def __init__(self, config: Optional[Dict[str, float]] = None) -> None:
        self.config = config or {}
        self.clusters: Dict[str, ClusterSummary] = {}
        self.index: Dict[str, str] = {}

    def ingest(self, law_entry: Dict[str, Any]) -> None:
        law_id = law_entry.get("law_id", "unknown")
        phase_hint = law_entry.get("phase", "exploration")
        cluster_id = self._choose_cluster(law_id, phase_hint)
        summary = self.clusters.setdefault(cluster_id, ClusterSummary(cluster_id=cluster_id))
        summary.laws.append(law_id)
        summary.phase_hint = phase_hint
        summary.drift_score = law_entry.get("quality", 0.0)
        summary.stability = law_entry.get("syncfield_metrics", {}).get("stability", 0.0)
        self.index[law_id] = cluster_id

    def _choose_cluster(self, law_id: str, phase_hint: str) -> str:
        key = f"{phase_hint}-{len(self.clusters)}"
        return key

    def cluster(self) -> List[ClusterSummary]:
        return list(self.clusters.values())

    def get_phase_hint(self, law_id: str) -> str:
        cluster_id = self.index.get(law_id)
        if not cluster_id:
            return "exploration"
        return self.clusters.get(cluster_id, ClusterSummary(cluster_id=cluster_id)).phase_hint
