"""
factory_batch_optimizer.py
Factory Batch System v2 - 自動最適化ロジック

成功率・平均処理時間・ELO揺らぎから
batch_size / interval_seconds を動的にチューニングする小さな「最適化脳」。
"""
from __future__ import annotations

from dataclasses import dataclass, asdict
from typing import List, Dict, Any
import time
import statistics


@dataclass
class BatchHistoryItem:
    """1バッチ分のメトリクス履歴"""
    timestamp: float
    success_rate: float  # 0.0 - 1.0
    avg_time: float  # 秒
    elo_variance: float  # 0.0 - 1.0 程度を想定


@dataclass
class BatchOptimizerState:
    """現在の最適化状態"""
    batch_size: int = 1
    interval_seconds: float = 60.0
    stability_factor: float = 1.0
    mean_success: float = 0.0
    mean_elo_variance: float = 0.0
    history_window: int = 5
    freeze_threshold: float = 0.01  # ELO変動1%以下で「安定」と判定


class BatchOptimizer:
    """
    Factory Batch System v2 用の自動最適化クラス。

    - 成功率が高い＆安定している → batch_size を増やす / interval を短めに
    - 失敗や揺らぎが増える       → batch_size を絞る / interval を長めに
    """

    def __init__(
        self,
        min_batch: int = 1,
        max_batch: int = 10,
        min_interval: float = 10.0,
        max_interval: float = 180.0,
        history_window: int = 5,
        freeze_threshold: float = 0.01,
    ) -> None:
        self.min_batch = min_batch
        self.max_batch = max_batch
        self.min_interval = min_interval
        self.max_interval = max_interval
        self.history_window = history_window
        self.freeze_threshold = freeze_threshold

        self._history: List[BatchHistoryItem] = []
        self._state = BatchOptimizerState(
            batch_size=min_batch,
            interval_seconds=60.0,
            history_window=history_window,
            freeze_threshold=freeze_threshold,
        )

    # ---- public API -----------------------------------------------------

    @property
    def state(self) -> BatchOptimizerState:
        return self._state

    def to_dict(self) -> Dict[str, Any]:
        data = asdict(self._state)
        data["history_length"] = len(self._history)
        return data

    def record_metrics(
        self,
        success_rate: float,
        avg_time: float,
        elo_variance: float = 0.0,
    ) -> BatchOptimizerState:
        """
        1バッチの結果メトリクスを記録し、新しい推奨パラメータを計算する。

        Parameters
        ----------
        success_rate : float
            バッチ全体の成功率（0.0-1.0）
        avg_time : float
            バッチ実行時間（秒）
        elo_variance : float
            ELOスコアの揺らぎ（0.0-1.0 程度を想定）
        """
        # 正規化（保険）
        success_rate = max(0.0, min(1.0, float(success_rate)))
        avg_time = max(0.0, float(avg_time))
        elo_variance = max(0.0, float(elo_variance))

        self._history.append(
            BatchHistoryItem(
                timestamp=time.time(),
                success_rate=success_rate,
                avg_time=avg_time,
                elo_variance=elo_variance,
            )
        )

        # 直近 history_window 件だけを対象にする
        recent = self._history[-self.history_window :]
        if not recent:
            return self._state

        # 平均値を計算
        mean_success = statistics.mean(h.success_rate for h in recent)
        mean_time = statistics.mean(h.avg_time for h in recent)
        mean_elo_var = statistics.mean(h.elo_variance for h in recent)

        # 成功率ベースで batch_size を調整（0.0〜1.0 → min_batch〜max_batch）
        scaled_batch = int(round(mean_success * self.max_batch))
        new_batch = max(self.min_batch, min(self.max_batch, scaled_batch))

        # 安定度（揺らぎ小さいほど stability_factor が大きい）
        stability_factor = max(0.1, 1.0 - mean_elo_var)

        # interval_seconds を「平均処理時間 × （安定度でスケーリング）」で調整
        base_interval = mean_time * 1.2 if mean_time > 0 else 60.0
        new_interval = base_interval / stability_factor
        new_interval = max(self.min_interval, min(self.max_interval, new_interval))

        # 状態更新
        self._state.batch_size = int(new_batch)
        self._state.interval_seconds = float(new_interval)
        self._state.stability_factor = float(stability_factor)
        self._state.mean_success = float(mean_success)
        self._state.mean_elo_variance = float(mean_elo_var)

        return self._state




