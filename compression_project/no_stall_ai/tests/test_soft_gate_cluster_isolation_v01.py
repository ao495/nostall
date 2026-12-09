"""Soft Gate 監査ログのクラスタ分離テスト（PR #4 Codex レビュー指摘）。

Stage 4 → SoftGate → Stage 7 の経路で監査行から昇格元クラスタIDが落ち、
同じ監査ログを複数候補に使うと他クラスタの実行まで集計されていた。
"""

import dataclasses
import json

from no_stall.promotion.outcome_collector_v01 import load_audit_log
from no_stall.promotion.promotion_decision_v01 import (
    GOVERNANCE_UNVALIDATED_CEILING,
    PromotionDecision,
)
from no_stall.promotion.soft_gate_adapter_v01 import promotion_decision_to_decision_output
from no_stall.promotion.stage78_composable_runner_v01 import (
    Stage78ComposableRunnerV01,
    filter_labeled_records,
)
from no_stall.promotion.trust_signal_integration_v01 import SIGNAL_TOKEN_MAP
from no_stall.soft_gate.soft_gate_v01 import SoftGateV01Builder


class Signals:
    def __init__(self):
        for attr in SIGNAL_TOKEN_MAP:
            setattr(self, attr, False)


def _decision(cluster):
    return PromotionDecision(
        decision_id=f"promotion_{cluster}",
        cluster_id=cluster,
        source_theme="VALIDATION",
        promotion_type="SOFT",
        confidence=0.877, frequency=1.0, impact=0.865,
        governance=GOVERNANCE_UNVALIDATED_CEILING, risk=0.10, final_score=0.775,
        rationale=["SOFT decision"],
        required_actions=["Route through soft_gate_v01", "Collect outcomes"],
    )


def _write_audit(tmp_path, clusters):
    builder = SoftGateV01Builder(audit_dir=tmp_path)
    for c in clusters:
        res = builder.build(promotion_decision_to_decision_output(_decision(c)))
        assert res["success"], res
    return builder.audit_logger.audit_file


def test_audit_row_records_source_cluster(tmp_path):
    audit = _write_audit(tmp_path, ["cluster_00"])
    rows = [json.loads(l) for l in audit.read_text().splitlines()]
    assert rows[0]["cluster_id"] == "cluster_00"


def test_audit_row_prefers_explicit_ids(tmp_path):
    builder = SoftGateV01Builder(audit_dir=tmp_path)
    dout = promotion_decision_to_decision_output(_decision("cluster_00"))
    dout["cluster_id"] = "cluster_07"
    dout["decision_id"] = "promotion_custom"
    builder.build(dout)
    row = json.loads(builder.audit_logger.audit_file.read_text().splitlines()[0])
    assert row["cluster_id"] == "cluster_07"
    assert row["decision_id"] == "promotion_custom"


def test_audit_row_without_source_has_null_cluster(tmp_path):
    builder = SoftGateV01Builder(audit_dir=tmp_path)
    dout = promotion_decision_to_decision_output(_decision("cluster_00"))
    dout["monitoring"] = {"daily": []}
    builder.build(dout)
    row = json.loads(builder.audit_logger.audit_file.read_text().splitlines()[0])
    assert row["cluster_id"] is None


def test_shared_audit_log_is_aggregated_per_cluster(tmp_path):
    audit = _write_audit(tmp_path, ["cluster_00", "cluster_00", "cluster_01"])
    records = load_audit_log(audit)
    runner = Stage78ComposableRunnerV01()

    r0 = runner.run_from_audit(_decision("cluster_00"), records, Signals())
    r1 = runner.run_from_audit(_decision("cluster_01"), records, Signals())
    r2 = runner.run_from_audit(_decision("cluster_99"), records, Signals())

    assert len(r0.original_outcomes) == 2
    assert {o.cluster_id for o in r0.original_outcomes} == {"cluster_00"}
    assert len(r1.original_outcomes) == 1
    assert {o.cluster_id for o in r1.original_outcomes} == {"cluster_01"}
    # 無関係なクラスタには何も集計されない（修正前はここに3件入っていた）
    assert len(r2.original_outcomes) == 0


def test_unlabeled_rows_are_excluded_by_default():
    records = [
        {"audit_id": "a1", "cluster_id": "cluster_00", "action": "warn", "timestamp": "t1"},
        {"audit_id": "a2", "action": "warn", "timestamp": "t2"},  # 旧形式（IDなし）
    ]
    assert [r["audit_id"] for r in filter_labeled_records(records)] == ["a1"]

    runner = Stage78ComposableRunnerV01()
    strict = runner.run_from_audit(_decision("cluster_00"), records, Signals())
    assert [o.outcome_id for o in strict.original_outcomes] == ["a1"]

    legacy = runner.run_from_audit(
        _decision("cluster_00"), records, Signals(), include_unlabeled=True
    )
    assert sorted(o.outcome_id for o in legacy.original_outcomes) == ["a1", "a2"]
