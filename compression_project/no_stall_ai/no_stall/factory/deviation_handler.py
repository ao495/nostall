"""
deviation_handler.py
ズレ設計（Deviation Design）実装

想定どおり進まないこと自体を前提にする設計
- ズレ検出 → ログ
- 自動修正 ❌
- ズレた事実を固定して次の分岐へ
"""
from __future__ import annotations

import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone
from enum import Enum

logger = logging.getLogger("deviation_handler")


class DeviationType(Enum):
    """ズレの種類"""
    DESIGN_IMPLEMENTATION = "design_implementation"  # 設計と実装のズレ
    MODEL_RESPONSE = "model_response"  # モデルの回答が想定外
    GOAL_INTERPRETATION = "goal_interpretation"  # ゴールの解釈がブレ
    EXECUTION_PATH = "execution_path"  # 実行パスのズレ
    EXPECTED_OUTCOME = "expected_outcome"  # 期待結果とのズレ


class DeviationHandler:
    """
    ズレ設計ハンドラー
    
    ズレは失敗じゃなく「イベント」として扱う
    """
    
    def __init__(self, base_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        base_dir : Optional[Path]
            ベースディレクトリ
        """
        if base_dir is None:
            base_dir = Path(__file__).resolve().parents[2]
        
        self.base_dir = Path(base_dir)
        self.deviations_dir = self.base_dir / "logs" / "deviations"
        self.deviations_dir.mkdir(parents=True, exist_ok=True)
        
        # ズレ統計
        self.deviation_stats: Dict[str, int] = {}
    
    def detect_deviation(
        self,
        deviation_type: DeviationType,
        expected: Any,
        actual: Any,
        context: Optional[Dict[str, Any]] = None,
        next_branch: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        ズレを検出してログに記録
        
        Parameters
        ----------
        deviation_type : DeviationType
            ズレの種類
        expected : Any
            期待値
        actual : Any
            実際の値
        context : Optional[Dict[str, Any]]
            コンテキスト情報
        next_branch : Optional[str]
            次の分岐先（指定がある場合）
        
        Returns
        -------
        Dict[str, Any]
            ズレ記録と次の分岐情報
        """
        timestamp = datetime.now(timezone.utc)
        deviation_id = f"{deviation_type.value}_{timestamp.strftime('%Y%m%d_%H%M%S_%f')}"
        
        deviation_record = {
            "id": deviation_id,
            "type": deviation_type.value,
            "timestamp": timestamp.isoformat(),
            "expected": str(expected),
            "actual": str(actual),
            "context": context or {},
            "next_branch": next_branch,
            "status": "recorded"  # 記録済み（失敗ではない）
        }
        
        # ファイルに保存
        deviation_file = self.deviations_dir / f"{deviation_id}.json"
        with open(deviation_file, "w", encoding="utf-8") as f:
            json.dump(deviation_record, f, indent=2, ensure_ascii=False)
        
        # 統計を更新
        self.deviation_stats[deviation_type.value] = self.deviation_stats.get(deviation_type.value, 0) + 1
        
        # ログ出力
        logger.info(
            f"[Deviation] {deviation_type.value}: expected={expected}, actual={actual}, "
            f"next_branch={next_branch}"
        )
        
        return {
            "status": "ok",
            "deviation_id": deviation_id,
            "deviation_type": deviation_type.value,
            "next_branch": next_branch or "default_continue",
            "message": f"Deviation recorded: {deviation_type.value}"
        }
    
    def get_deviation_stats(self) -> Dict[str, Any]:
        """
        ズレ統計を取得
        
        Returns
        -------
        Dict[str, Any]
            ズレ統計
        """
        return {
            "total_deviations": sum(self.deviation_stats.values()),
            "by_type": self.deviation_stats.copy(),
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    def get_recent_deviations(self, limit: int = 10) -> List[Dict[str, Any]]:
        """
        最近のズレを取得
        
        Parameters
        ----------
        limit : int
            取得件数
        
        Returns
        -------
        List[Dict[str, Any]]
            ズレ記録のリスト
        """
        deviation_files = sorted(
            self.deviations_dir.glob("*.json"),
            key=lambda p: p.stat().st_mtime,
            reverse=True
        )[:limit]
        
        deviations = []
        for dev_file in deviation_files:
            try:
                with open(dev_file, "r", encoding="utf-8") as f:
                    deviations.append(json.load(f))
            except Exception as e:
                logger.warning(f"[DeviationHandler] Failed to load {dev_file}: {e}")
        
        return deviations




