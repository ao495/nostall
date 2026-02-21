"""
aggregator_core.py - Aggregator Mini の中核ロジック

状態バッファ管理、Mini出力の整合性確認、矛盾スコア算出、
成功スコア/信頼度/レイテンシ蓄積、次ステップ生成ロジックを提供します。
"""

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional, Tuple
from collections import defaultdict
import statistics

from .transition_tracker import TransitionTracker


class AggregatorCore:
    """
    Aggregator Mini の中核ロジック
    
    各Miniの出力を統合し、状態を管理し、次のMini候補を提案します。
    """

    def __init__(self, state_buffer_path: Optional[Path] = None):
        """
        初期化
        
        Args:
            state_buffer_path: 状態バッファファイルのパス（Noneの場合はデフォルト）
        """
        if state_buffer_path is None:
            base_dir = Path(__file__).parent
            state_buffer_path = base_dir / "state_buffer.json"
        
        self.state_buffer_path = Path(state_buffer_path)
        self.state_buffer_path.parent.mkdir(parents=True, exist_ok=True)

        # 状態バッファの初期化
        self._init_state_buffer()

        # Mini遷移トラッカー（A -> B の経路学習用）
        self.transition_tracker = TransitionTracker()
        # 直近の Mini を記録しておき、次の aggregate/log_score で経路として使う
        self._last_mini: Optional[str] = None

    def _init_state_buffer(self) -> None:
        """状態バッファを初期化（存在しない場合は空のJSONを作成）"""
        if not self.state_buffer_path.exists():
            initial_state = {
                "mini_outputs": {},  # {mini_name: [output1, output2, ...]}
                "mini_metrics": {},  # {mini_name: {success_rate, trust_score, avg_latency, ...}}
                "contradictions": [],  # 矛盾検出履歴
                "current_context": {},  # 現在のコンテキスト情報
                "last_updated": datetime.now().isoformat(),
            }
            self._save_state(initial_state)

    def _load_state(self) -> Dict[str, Any]:
        """状態バッファを読み込む"""
        if not self.state_buffer_path.exists():
            self._init_state_buffer()
        
        try:
            with open(self.state_buffer_path, "r", encoding="utf-8") as f:
                return json.load(f)
        except (json.JSONDecodeError, FileNotFoundError):
            self._init_state_buffer()
            return self._load_state()

    def _save_state(self, state: Dict[str, Any]) -> None:
        """状態バッファを保存"""
        state["last_updated"] = datetime.now().isoformat()
        with open(self.state_buffer_path, "w", encoding="utf-8") as f:
            json.dump(state, f, ensure_ascii=False, indent=2)

    def aggregate(
        self,
        mini_name: str,
        output: Any,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Miniの出力を蓄積・更新
        
        Args:
            mini_name: Mini名
            output: Miniの出力（任意の型）
            metadata: メタデータ（success, latency_ms, cost_score など）
        
        Returns:
            更新後の状態サマリー
        """
        state = self._load_state()
        
        # Mini出力を蓄積
        if mini_name not in state["mini_outputs"]:
            state["mini_outputs"][mini_name] = []
        
        output_entry = {
            "output": output,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {},
        }
        state["mini_outputs"][mini_name].append(output_entry)
        
        # 最新N件のみ保持（メモリ節約）
        max_outputs = 50
        if len(state["mini_outputs"][mini_name]) > max_outputs:
            state["mini_outputs"][mini_name] = state["mini_outputs"][mini_name][-max_outputs:]
        
        # 整合性確認（他のMiniとの矛盾検出）
        contradiction_score = self._check_consistency(mini_name, output, state)
        if contradiction_score > 0.5:  # 閾値
            state["contradictions"].append({
                "mini_name": mini_name,
                "output": str(output)[:200],  # 長すぎる場合は切り詰め
                "contradiction_score": contradiction_score,
                "timestamp": datetime.now().isoformat(),
            })
            # 矛盾履歴も最新N件のみ保持
            if len(state["contradictions"]) > 100:
                state["contradictions"] = state["contradictions"][-100:]
        
        # メトリクス更新
        if metadata:
            self._update_metrics(mini_name, metadata, state)

        # 直前の Mini との遷移を記録（output 時点では成功/失敗はまだ不明なので count のみ）
        # 成功フラグは log_score 側で反映される想定。
        if self._last_mini and self._last_mini != mini_name:
            # success は仮で True にしておき、log_score 側で上書きされる経路もある想定。
            # ここでは「経路が存在した」ことを先に記録する。
            self.transition_tracker.record(self._last_mini, mini_name, success=True)

        # この Mini を「最後に実行された Mini」として記録
        self._last_mini = mini_name

        # 状態保存
        self._save_state(state)
        
        return {
            "status": "ok",
            "mini_name": mini_name,
            "contradiction_score": contradiction_score,
            "total_outputs": len(state["mini_outputs"][mini_name]),
            "state_summary": {
                "total_minis": len(state["mini_outputs"]),
                "total_contradictions": len(state["contradictions"]),
            },
        }

    def _check_consistency(
        self,
        mini_name: str,
        output: Any,
        state: Dict[str, Any],
    ) -> float:
        """
        Mini出力の整合性を確認（他のMiniとの矛盾を検出）
        
        Args:
            mini_name: Mini名
            output: Miniの出力
            state: 現在の状態
        
        Returns:
            矛盾スコア（0.0-1.0、高いほど矛盾が大きい）
        """
        # 簡易的な矛盾検出（v1プロトタイプ）
        # 実際の実装では、より高度な意味解析が必要
        
        output_str = str(output).lower()
        
        # 他のMiniの最新出力と比較
        contradiction_score = 0.0
        contradiction_count = 0
        
        for other_mini, outputs in state["mini_outputs"].items():
            if other_mini == mini_name or not outputs:
                continue
            
            # 最新の出力を取得
            latest_output = outputs[-1].get("output", "")
            latest_str = str(latest_output).lower()
            
            # 簡易的なキーワードベースの矛盾検出
            # 例: "成功" vs "失敗"、"エラー" vs "正常" など
            negative_keywords = ["失敗", "エラー", "error", "fail", "不正", "異常"]
            positive_keywords = ["成功", "正常", "success", "ok", "完了", "完成"]
            
            has_negative = any(kw in output_str for kw in negative_keywords)
            has_positive = any(kw in output_str for kw in positive_keywords)
            
            other_has_negative = any(kw in latest_str for kw in negative_keywords)
            other_has_positive = any(kw in latest_str for kw in positive_keywords)
            
            # 矛盾検出: 一方が成功、他方が失敗を示している場合
            if (has_positive and other_has_negative) or (has_negative and other_has_positive):
                contradiction_score += 0.3
                contradiction_count += 1
        
        # 矛盾スコアを正規化（0.0-1.0）
        if contradiction_count > 0:
            contradiction_score = min(1.0, contradiction_score / max(1, contradiction_count))
        
        return round(contradiction_score, 3)

    def _update_metrics(
        self,
        mini_name: str,
        metadata: Dict[str, Any],
        state: Dict[str, Any],
    ) -> None:
        """
        Miniのメトリクスを更新
        
        Args:
            mini_name: Mini名
            metadata: メタデータ（success, latency_ms, cost_score など）
            state: 現在の状態
        """
        if mini_name not in state["mini_metrics"]:
            state["mini_metrics"][mini_name] = {
                "success_count": 0,
                "failure_count": 0,
                "success_rate": 0.0,
                "trust_score": 0.5,  # 初期信頼度
                "avg_latency_ms": 0.0,
                "total_calls": 0,
                "last_updated": datetime.now().isoformat(),
            }
        
        metrics = state["mini_metrics"][mini_name]
        
        # 成功/失敗カウント
        success = metadata.get("success", False)
        if success:
            metrics["success_count"] += 1
        else:
            metrics["failure_count"] += 1
        
        # 成功率計算
        total = metrics["success_count"] + metrics["failure_count"]
        metrics["success_rate"] = metrics["success_count"] / total if total > 0 else 0.0
        
        # レイテンシ更新（移動平均）
        latency_ms = metadata.get("latency_ms", 0.0)
        if latency_ms > 0:
            if metrics["avg_latency_ms"] == 0.0:
                metrics["avg_latency_ms"] = latency_ms
            else:
                # EMA (Exponential Moving Average) で更新
                alpha = 0.3
                metrics["avg_latency_ms"] = (
                    alpha * latency_ms + (1 - alpha) * metrics["avg_latency_ms"]
                )
        
        # 信頼度更新（成功率と矛盾スコアに基づく）
        # 信頼度 = 成功率 * (1 - 平均矛盾スコア)
        contradiction_scores = [
            c.get("contradiction_score", 0.0)
            for c in state["contradictions"]
            if c.get("mini_name") == mini_name
        ]
        avg_contradiction = (
            statistics.mean(contradiction_scores) if contradiction_scores else 0.0
        )
        metrics["trust_score"] = metrics["success_rate"] * (1.0 - avg_contradiction)
        metrics["trust_score"] = max(0.0, min(1.0, metrics["trust_score"]))  # 0-1にクリップ
        
        metrics["total_calls"] += 1
        metrics["last_updated"] = datetime.now().isoformat()

    def get_next_step(
        self,
        current_task: Optional[str] = None,
        context: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        状態から次のMini候補を返す
        
        Args:
            current_task: 現在のタスク（オプション）
            context: 追加コンテキスト（オプション）
        
        Returns:
            次のMini候補とその理由
        """
        state = self._load_state()
        
        # コンテキスト更新
        if context:
            state["current_context"].update(context)
        
        # 利用可能なMini一覧（メトリクスがあるもの）
        available_minis = list(state["mini_metrics"].keys())
        
        if not available_minis:
            return {
                "status": "no_minis",
                "message": "利用可能なMiniがありません",
                "recommended_mini": None,
            }
        
        # スコアリング: 信頼度 × 成功率 × (1 / 平均レイテンシ正規化)
        scored_minis = []
        for mini_name in available_minis:
            metrics = state["mini_metrics"][mini_name]
            trust_score = metrics.get("trust_score", 0.5)
            success_rate = metrics.get("success_rate", 0.5)
            avg_latency = metrics.get("avg_latency_ms", 1000.0)
            
            # レイテンシペナルティ（低いほど良い）
            latency_penalty = min(1.0, avg_latency / 5000.0)  # 5秒を上限とする
            
            # 総合スコア
            score = trust_score * success_rate * (1.0 - latency_penalty * 0.3)
            
            scored_minis.append({
                "mini_name": mini_name,
                "score": round(score, 3),
                "trust_score": round(trust_score, 3),
                "success_rate": round(success_rate, 3),
                "avg_latency_ms": round(avg_latency, 1),
            })
        
        # スコアでソート（高い順）
        scored_minis.sort(key=lambda x: x["score"], reverse=True)
        
        # 推奨Mini
        recommended = scored_minis[0] if scored_minis else None
        
        return {
            "status": "ok",
            "recommended_mini": recommended["mini_name"] if recommended else None,
            "recommendation_reason": {
                "score": recommended["score"] if recommended else 0.0,
                "trust_score": recommended["trust_score"] if recommended else 0.0,
                "success_rate": recommended["success_rate"] if recommended else 0.0,
            },
            "all_candidates": scored_minis[:5],  # 上位5件
            "current_context": state["current_context"],
        }

    def log_score(
        self,
        mini_name: str,
        success: bool,
        score: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """
        Mini結果を受けて信頼度を更新
        
        Args:
            mini_name: Mini名
            success: 成功/失敗
            score: 追加スコア（オプション）
            metadata: 追加メタデータ（オプション）
        
        Returns:
            更新結果
        """
        state = self._load_state()
        
        # メトリクス更新用のメタデータを構築
        update_metadata = {
            "success": success,
            **(metadata or {}),
        }
        if score is not None:
            update_metadata["score"] = score

        # メトリクス更新
        self._update_metrics(mini_name, update_metadata, state)

        # 直前 Mini から現在 Mini への経路成功/失敗を記録
        if self._last_mini and self._last_mini != mini_name:
            try:
                self.transition_tracker.record(self._last_mini, mini_name, bool(success))
            except Exception:
                # 経路記録の失敗は致命的ではないので握りつぶす
                pass

        # 次の遷移用に、この Mini を last_mini として記録し直す
        self._last_mini = mini_name
        
        # 状態保存
        self._save_state(state)
        
        updated_metrics = state["mini_metrics"].get(mini_name, {})
        
        return {
            "status": "ok",
            "mini_name": mini_name,
            "updated_metrics": {
                "trust_score": updated_metrics.get("trust_score", 0.0),
                "success_rate": updated_metrics.get("success_rate", 0.0),
                "avg_latency_ms": updated_metrics.get("avg_latency_ms", 0.0),
            },
        }

    def get_state_summary(self) -> Dict[str, Any]:
        """
        状態サマリーを取得
        
        Returns:
            状態サマリー
        """
        state = self._load_state()
        
        return {
            "total_minis": len(state["mini_outputs"]),
            "total_outputs": sum(
                len(outputs) for outputs in state["mini_outputs"].values()
            ),
            "total_contradictions": len(state["contradictions"]),
            "mini_metrics": {
                name: {
                    "trust_score": metrics.get("trust_score", 0.0),
                    "success_rate": metrics.get("success_rate", 0.0),
                    "avg_latency_ms": metrics.get("avg_latency_ms", 0.0),
                    "total_calls": metrics.get("total_calls", 0),
                }
                for name, metrics in state["mini_metrics"].items()
            },
            "last_updated": state.get("last_updated"),
        }

