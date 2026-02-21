<!--
Day-5 Adaptive Evolution Kernel architecture and config schema.
Each section maps to the four pillars requested by the master agent and ensures the follow-up can proceed without guessing dependencies.
-->

# Day-5 Adaptive Evolution Kernel (Predictive, Adaptive, Self-Protecting)

The Day-5 layer extends Day-4 by turning NoStall from a self-improving loop into an **adaptive evolution kernel**. It continuously predicts future drift, tunes learning rates, simulates contextualized law clusters, and schedules evolution phases. The flow is:

**Predictive Drift → Adaptive SyncField LR → Law Clustering → Evolution-Phase Scheduler → Driver OS feedback**

## 1. Predictive Drift

### Inputs

* Recent `Day2LoopResult` deltas (`quality`, `pattern`, `rule`)
* SyncField deltas (`stability`, `coherence`, `sync_sigma`)
* Rollback and damping history from `day3_supervisor.json`
* Law cluster metrics (variance, drift rate, freshness)

### Mechanics

1. Compute a short-term EMA of stability drift and sync_sigma change.
2. Weight the EMA by law quality and rollback count.
3. Detect spikes using expansion beyond phase-specific thresholds.

### Outputs

| Field | Type | Description |
| --- | --- | --- |
| `predicted_drift` | float | Expected normalized drift (0.0–1.0). |
| `risk_band` | enum | `[low, medium, high, critical]` derived from configured cutoffs. |
| `suggested_lr` | float | Learning-rate recommendation for SyncField updates. |

## 2. Adaptive Learning Rate + SyncField Controller

Extend `SyncFieldState` with:

```python
class SyncFieldState:
    ...
    def apply_with_lr(self, quality: float, lr: float) -> Dict[str, float]:
        base_update = self._compute_update(quality)
        scaled = {k: v * lr for k, v in base_update.items()}
        self.metrics = {k: min(1.0, max(0.0, self.metrics.get(k, 0.0) + scaled.get(k, 0.0))) for k in scaled}
        self.persist()
        return self.metrics
```

`Day3Supervisor` consumes the scheduler’s LR policy:

```python
lr = scheduler.lr_policy(predicted_drift, current_phase)
sync_metrics = sync_state.apply_with_lr(delta_quality, lr)
```

## 3. Law Clustering / Phase Context

New module `no_stall/law_cluster.py`:

### Responsibilities

* Ingest `law_history.json` entries and extract features (`mini`, `delta.pattern`, `meta.parallel.winner`, `sync_metrics`).
* Cluster entries via cosine similarity or set overlap.
* Emit per-cluster metadata: `cluster_id`, `dominant_phase_tag`, `drift_score`, `volatility`, `support`.
* Tag each law entry with `cluster_id`, `phase_hint`, `stability_score`.

Clustering output influences scheduler phase selection and drives risk analysis.

## 4. Evolution-Phase Scheduler

New module `no_stall/evolution_scheduler.py` orchestrates phases:

Phases: `exploration`, `validation`, `consolidation`.

| Metric | exploration | validation | consolidation |
| --- | --- | --- | --- |
| focus | Mini discovery | evaluation | law stability |
| drift threshold | high | medium | low |
| LR multiplier | 1.2 | 1.0 | 0.6 |
| rollback tolerance | lenient | moderate | strict |
| snapshot cadence | wide | normal | frequent |

Scheduler monitors supervisor events:

* `predicted_drift` high → enter `consolidation`.
* Cluster variance high + low drift → enter `exploration`.
* Phase durations and transitions are driven by config (see schema).
* Scheduler emits driver notifications (`phase_shift`, `high_rollbacks`, etc.).

## Configuration Schema (`config/day5_adaptive.yaml`)

```yaml
drift:
  ema_alpha: 0.4
  risk_bands:
    low: 0.10
    medium: 0.25
    high: 0.40
    critical: 0.55

lr_policy:
  low: 1.0
  medium: 0.5
  high: 0.25
  critical: 0.1

clusters:
  similarity_threshold: 0.65
  min_cluster_size: 3
  decay_factor: 0.85

phases:
  exploration:
    duration: 20
    lr_level: low
    rollback_tolerance: lenient
    drift_threshold: 0.35
  validation:
    duration: 15
    lr_level: medium
    rollback_tolerance: moderate
    drift_threshold: 0.20
  consolidation:
    duration: 10
    lr_level: critical
    rollback_tolerance: strict
    drift_threshold: 0.12
```

## Data Flow

1. Day-2 loops emit law + sync metrics → law_cluster ingests new entry.  
2. Predictor weights the latest drift and law cluster stats → outputs risk band & suggested LR.  
3. Scheduler decides phase based on risk band + cluster variance → returns LR multiplier + phase tag.  
4. Supervisor applies LR when updating SyncField and records phase info in `day3_supervisor.json`.  
5. Driver OS and UI show predicted drift, current phase, and allow manual overrides (e.g., `nostall evolve pause`).

## Driver Integrations

* Expose REST/CLI commands detailing phase/risk.  
* Allow manual overrides: `nostall evolve phase validation`, `nostall evolve lr 0.3`, etc.  
* Notify when scheduler desires consolidation due to sustained critical drift.

This doc now serves as the blueprint for the Day-5 implementation phase. Let me know if you want me to generate stub modules (`law_cluster.py`, `evolution_scheduler.py`) next or expand the config reference into the repo’s JSON schema. 
