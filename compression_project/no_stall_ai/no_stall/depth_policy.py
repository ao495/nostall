from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Optional


@dataclass
class DepthContext:
    """
    Commander / Shadow / LogCurator などから渡せる補助情報。
    必須ではない（全部 None でも動く）。
    """
    recent_error_rate: float = 0.0
    recent_latency_avg: float = 0.0
    shadow_queue_size: int = 0
    operation: str = ""
    model_hint: Optional[str] = None


class DepthPolicy:
    """
    Auto Depth Loop の中枢。
    - 入力テキスト & operation から推奨深度を決める
    - 将来的にログベースで自己学習させるときもここを拡張
    """

    def __init__(self, min_depth: int = 2, max_depth: int = 16) -> None:
        self.min_depth = min_depth
        self.max_depth = max_depth

    # -------------------------------
    # メイン: 深度推定
    # -------------------------------
    def estimate_depth(
        self,
        text: str,
        operation: str,
        ctx: Optional[DepthContext] = None,
    ) -> int:
        op = (operation or "").lower()
        t = (text or "").strip()

        base = 2

        length = len(t)
        # 長さでざっくり
        if length > 800:
            base += 4
        elif length > 400:
            base += 2
        elif length > 200:
            base += 1

        # 質問・曖昧さ
        if "?" in t or "？" in t:
            base += 1

        # 日本語キーワードで重め案件を検知
        heavy_keywords = [
            "設計", "アーキテクチャ", "戦略", "ロードマップ", "リファクタ",
            "設計図", "研究", "検証", "改善案", "仕様書"
        ]
        if any(k in t for k in heavy_keywords):
            base += 2

        # operation 種類で調整
        if op in ("summarize", "summary"):
            base += 0  # 要約は浅めでOK
        elif op in ("edit", "refactor", "design", "analyze", "research"):
            base += 2
        elif op in ("plan", "roadmap", "architecture"):
            base += 3

        # コンテキスト側の状況（負荷・エラー）で微調整
        if ctx is not None:
            # エラー率が高い → 深度少し上げて安定化を狙う
            if ctx.recent_error_rate > 0.2:
                base += 2
            elif ctx.recent_error_rate > 0.1:
                base += 1

            # レイテンシが高い or Shadow queue が多い → 深度を抑制（スピード優先）
            if ctx.recent_latency_avg > 3.0 or ctx.shadow_queue_size > 10:
                base -= 2
            elif ctx.recent_latency_avg > 1.5 or ctx.shadow_queue_size > 5:
                base -= 1

        depth = max(self.min_depth, min(self.max_depth, base))
        return depth

    # -------------------------------
    # 将来用: フィードバックで調整
    # -------------------------------
    def update_from_feedback(
        self,
        used_depth: int,
        success: bool,
        meta: Optional[Dict[str, Any]] = None,
    ) -> None:
        """
        ここに「成功した/失敗した」「重かった/軽かった」などを渡して、
        自己学習のロジックを載せていける。
        いまはノーオペでOK（後で拡張前提）。
        """
        return

