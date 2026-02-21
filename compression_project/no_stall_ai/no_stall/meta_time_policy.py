from __future__ import annotations

"""
meta_time_policy.py

Time-aware Meta Policy Layer
----------------------------

Commander / Aggregator / MetaFluxRouter の上に「時間軸」を乗せるための
軽量な時系列ポリシーレイヤー。

- commander_policy.jsonl（LLM呼び出しログ）と
  AggregatorMini の state_buffer.json を読み込み、
  Miniごとの「時間依存安定度スコア」を計算する。

主な公開API:
    - TimeAwarePolicy.get_time_aware_priority(mini_name, now=None) -> float
      0.0〜1.0 のスコア（高いほど安定＆信頼）
"""

from datetime import datetime, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional
import json
import math


class TimeAwarePolicy:
    """
    過去ログにもとづいて Mini ごとの時間依存安定度スコアを計算するクラス。

    - Commander Policy ログ（成功率・レイテンシ・モードなど）
    - Aggregator の状態（信頼度・成功率・平均レイテンシ）
    を統合して、Mini ごとの「今この時間帯での安定度」を推定する。
    """

    def __init__(
        self,
        base_dir: Optional[Path] = None,
        lookback_minutes: int = 60,
    ) -> None:
        """
        Parameters
        ----------
        base_dir : Optional[Path]
            プロジェクトルート（compression_project）。None の場合は自動推定。
        lookback_minutes : int
            解析対象とする過去の時間幅（分）。
        """
        if base_dir is None:
            # .../no_stall_ai/no_stall/meta_time_policy.py -> parents[3] が compression_project
            base_dir = Path(__file__).resolve().parents[3]
        self.base_dir = Path(base_dir)
        self.lookback_minutes = lookback_minutes

        # Commander Policy ログ
        self.policy_log_path = (
            self.base_dir / "logs" / "dashboard" / "commander_policy.jsonl"
        )
        # Aggregator の state_buffer（場所はミニ側に置いてある想定）
        self.aggregator_state_paths = [
            self.base_dir
            / "no_stall_ai"
            / "no_stall"
            / "minis"
            / "aggregator_mini"
            / "state_buffer.json",
            self.base_dir / "logs" / "state_buffer.json",  # 将来の移動も考慮
        ]

        # キャッシュ
        self._last_loaded_at: Optional[datetime] = None
        self._mini_scores: Dict[str, float] = {}

    # ------------------------------------------------------------------
    # ログ読み込み系
    # ------------------------------------------------------------------

    def _load_commander_history(self) -> List[Dict[str, Any]]:
        """commander_policy.jsonl から直近 lookback_minutes 分のレコードを読み込み。"""
        if not self.policy_log_path.exists():
            return []

        now = datetime.utcnow()
        cutoff = now - timedelta(minutes=self.lookback_minutes)

        records: List[Dict[str, Any]] = []
        try:
            with self.policy_log_path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        rec = json.loads(line)
                    except Exception:
                        continue

                    data = rec.get("data", rec)
                    ts_str = data.get("time") or rec.get("time")
                    if not ts_str:
                        continue
                    try:
                        ts = datetime.fromisoformat(ts_str)
                    except Exception:
                        continue

                    # UTC 前提 / ずれていても大勢に影響しない簡易実装
                    if ts < cutoff:
                        continue

                    records.append(data)
        except Exception:
            return []

        return records

    def _load_aggregator_state(self) -> Dict[str, Any]:
        """AggregatorMini の state_buffer.json を読み込み。"""
        for p in self.aggregator_state_paths:
            if p.exists():
                try:
                    return json.loads(p.read_text(encoding="utf-8"))
                except Exception:
                    continue
        return {}

    # ------------------------------------------------------------------
    # スコア計算
    # ------------------------------------------------------------------

    def _compute_mini_scores(self) -> Dict[str, float]:
        """
        Commander Policy + Aggregator 状態から Mini ごとの安定度スコアを計算。

        ざっくりした指標:
            score = 0.5 * policy_success_norm
                  + 0.3 * (1 - latency_penalty)
                  + 0.2 * agg_trust
        """
        commander_records = self._load_commander_history()
        agg_state = self._load_aggregator_state()

        # Commander 側の集計
        per_mini_calls: Dict[str, List[Dict[str, Any]]] = {}
        for rec in commander_records:
            mini_name = rec.get("mini_name") or rec.get("role") or "unknown"
            per_mini_calls.setdefault(mini_name, []).append(rec)

        mini_scores: Dict[str, float] = {}

        for mini_name, calls in per_mini_calls.items():
            if not calls:
                continue

            # 成功率
            successes = sum(1 for c in calls if c.get("success", False))
            total = len(calls)
            policy_success = successes / total if total > 0 else 0.0

            # レイテンシ平均（秒→ms換算済みを期待）
            latencies = [float(c.get("latency_ms", 0.0)) for c in calls if "latency_ms" in c]
            avg_latency = sum(latencies) / len(latencies) if latencies else 1000.0
            latency_penalty = min(1.0, avg_latency / 5000.0)  # 5秒で最大ペナルティ

            # Aggregator 側の trust_score を取得（あれば）
            agg_metrics = (
                agg_state.get("mini_metrics", {}).get(mini_name, {})
                if isinstance(agg_state, dict)
                else {}
            )
            agg_trust = float(agg_metrics.get("trust_score", 0.5))

            # スコア計算
            score = (
                0.5 * policy_success
                + 0.3 * (1.0 - latency_penalty)
                + 0.2 * agg_trust
            )

            # 0〜1 にクリップ
            score = max(0.0, min(1.0, score))
            mini_scores[mini_name] = score

        # Aggregator にしかいない Mini もスコア付け（Commander ログがない場合）
        if isinstance(agg_state, dict):
            for mini_name, metrics in agg_state.get("mini_metrics", {}).items():
                if mini_name in mini_scores:
                    continue
                trust = float(metrics.get("trust_score", 0.5))
                success_rate = float(metrics.get("success_rate", 0.5))
                avg_latency_ms = float(metrics.get("avg_latency_ms", 1000.0))
                latency_penalty = min(1.0, avg_latency_ms / 5000.0)

                score = (
                    0.4 * success_rate
                    + 0.4 * trust
                    + 0.2 * (1.0 - latency_penalty)
                )
                score = max(0.0, min(1.0, score))
                mini_scores[mini_name] = score

        return mini_scores

    # ------------------------------------------------------------------

    def refresh(self, force: bool = False) -> None:
        """
        内部スコアキャッシュを更新。
        """
        now = datetime.utcnow()
        if not force and self._last_loaded_at is not None:
            # 30秒以内ならキャッシュを使う簡易実装
            if (now - self._last_loaded_at) < timedelta(seconds=30):
                return

        self._mini_scores = self._compute_mini_scores()
        self._last_loaded_at = now

    def get_time_aware_priority(
        self,
        mini_name: str,
        now: Optional[datetime] = None,
    ) -> float:
        """
        指定 Mini の「時間依存安定度スコア」を 0.0〜1.0 で返す。

        - 1.0 に近いほど「最近安定して成功している」
        - 0.0 に近いほど「最近不安定 or データ不足」
        """
        self.refresh()

        base = self._mini_scores.get(mini_name)
        if base is None:
            # データが無い場合は中立的な 0.5 を返す
            return 0.5

        # 将来拡張用に時間帯依存の補正を入れられるようにしておく
        if now is None:
            now = datetime.utcnow()

        # 例: 深夜帯は全体的にスコアを少し下げる等も可能（今はそのまま）
        hour = now.hour
        time_factor = 1.0
        # 例として 2〜5時は少しだけ慎重（-10%）にする
        if 2 <= hour <= 5:
            time_factor = 0.9

        score = base * time_factor
        return max(0.0, min(1.0, score))


