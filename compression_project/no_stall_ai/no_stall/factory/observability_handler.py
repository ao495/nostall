"""
observability_handler.py
観測設計（Observability Design）実装

「動いているか」ではなく「どこが弱いか」を見る設計
- STOP理由の偏り
- 粒度再調整の頻度
- 同じCPでの停滞回数
- 役割×モデルの相性劣化

ログは監視じゃなく"進化材料"
"""
from __future__ import annotations

import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime, timezone, timedelta
from collections import defaultdict, Counter

logger = logging.getLogger("observability_handler")


class ObservabilityHandler:
    """
    観測設計ハンドラー
    
    ログを進化材料として使う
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
        self.observability_dir = self.base_dir / "logs" / "observability"
        self.observability_dir.mkdir(parents=True, exist_ok=True)
        
        # 観測データ
        self.stop_reasons: Counter = Counter()  # STOP理由の偏り
        self.granularity_adjustments: List[Dict[str, Any]] = []  # 粒度再調整の頻度
        self.checkpoint_stagnations: Dict[str, int] = defaultdict(int)  # 同じCPでの停滞回数
        self.role_model_compatibility: Dict[str, Dict[str, float]] = defaultdict(lambda: defaultdict(float))  # 役割×モデルの相性
    
    def record_stop_reason(self, reason: str, context: Optional[Dict[str, Any]] = None) -> None:
        """
        STOP理由を記録
        
        Parameters
        ----------
        reason : str
            STOP理由
        context : Optional[Dict[str, Any]]
            コンテキスト情報
        """
        self.stop_reasons[reason] += 1
        
        record = {
            "reason": reason,
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "context": context or {}
        }
        
        # ファイルに追記
        stop_reasons_file = self.observability_dir / "stop_reasons.jsonl"
        with open(stop_reasons_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        
        logger.debug(f"[Observability] Stop reason recorded: {reason}")
    
    def record_granularity_adjustment(
        self,
        from_granularity: str,
        to_granularity: str,
        reason: Optional[str] = None
    ) -> None:
        """
        粒度再調整を記録
        
        Parameters
        ----------
        from_granularity : str
            変更前の粒度
        to_granularity : str
            変更後の粒度
        reason : Optional[str]
            調整理由
        """
        adjustment = {
            "from": from_granularity,
            "to": to_granularity,
            "reason": reason,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        self.granularity_adjustments.append(adjustment)
        
        # ファイルに追記
        adjustments_file = self.observability_dir / "granularity_adjustments.jsonl"
        with open(adjustments_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(adjustment, ensure_ascii=False) + "\n")
        
        logger.debug(f"[Observability] Granularity adjustment: {from_granularity} -> {to_granularity}")
    
    def record_checkpoint_stagnation(self, checkpoint_id: str) -> None:
        """
        チェックポイントでの停滞を記録
        
        Parameters
        ----------
        checkpoint_id : str
            チェックポイントID
        """
        self.checkpoint_stagnations[checkpoint_id] += 1
        
        record = {
            "checkpoint_id": checkpoint_id,
            "stagnation_count": self.checkpoint_stagnations[checkpoint_id],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        # ファイルに追記
        stagnations_file = self.observability_dir / "checkpoint_stagnations.jsonl"
        with open(stagnations_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        
        logger.debug(f"[Observability] Checkpoint stagnation: {checkpoint_id} (count: {self.checkpoint_stagnations[checkpoint_id]})")
    
    def record_role_model_interaction(
        self,
        role: str,
        model: str,
        success: bool,
        execution_time_ms: Optional[float] = None
    ) -> None:
        """
        役割×モデルの相性を記録
        
        Parameters
        ----------
        role : str
            役割
        model : str
            モデル名
        success : bool
            成功したか
        execution_time_ms : Optional[float]
            実行時間（ミリ秒）
        """
        if role not in self.role_model_compatibility:
            self.role_model_compatibility[role] = {}
        
        if model not in self.role_model_compatibility[role]:
            self.role_model_compatibility[role][model] = {
                "total": 0,
                "success": 0,
                "total_time": 0.0
            }
        
        stats = self.role_model_compatibility[role][model]
        stats["total"] += 1
        if success:
            stats["success"] += 1
        if execution_time_ms:
            stats["total_time"] += execution_time_ms
        
        record = {
            "role": role,
            "model": model,
            "success": success,
            "execution_time_ms": execution_time_ms,
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
        
        # ファイルに追記
        interactions_file = self.observability_dir / "role_model_interactions.jsonl"
        with open(interactions_file, "a", encoding="utf-8") as f:
            f.write(json.dumps(record, ensure_ascii=False) + "\n")
        
        logger.debug(f"[Observability] Role-model interaction: {role}×{model} = {success}")
    
    def get_weak_points(self) -> Dict[str, Any]:
        """
        弱いポイントを分析
        
        Returns
        -------
        Dict[str, Any]
            弱いポイントの分析結果
        """
        # STOP理由の偏り（上位3つ）
        top_stop_reasons = self.stop_reasons.most_common(3)
        
        # 粒度再調整の頻度（最近7日間）
        recent_adjustments = [
            adj for adj in self.granularity_adjustments
            if datetime.fromisoformat(adj["timestamp"].replace("Z", "+00:00")) > 
               datetime.now(timezone.utc) - timedelta(days=7)
        ]
        
        # 停滞が多いチェックポイント（上位3つ）
        top_stagnations = sorted(
            self.checkpoint_stagnations.items(),
            key=lambda x: x[1],
            reverse=True
        )[:3]
        
        # 相性が悪い役割×モデル（成功率が低い）
        poor_compatibility = []
        for role, models in self.role_model_compatibility.items():
            for model, stats in models.items():
                if stats["total"] >= 3:  # 最低3回試行
                    success_rate = stats["success"] / stats["total"]
                    if success_rate < 0.5:  # 成功率50%未満
                        poor_compatibility.append({
                            "role": role,
                            "model": model,
                            "success_rate": success_rate,
                            "total": stats["total"]
                        })
        
        return {
            "top_stop_reasons": [
                {"reason": reason, "count": count}
                for reason, count in top_stop_reasons
            ],
            "granularity_adjustment_frequency": len(recent_adjustments),
            "top_stagnation_points": [
                {"checkpoint_id": cp_id, "stagnation_count": count}
                for cp_id, count in top_stagnations
            ],
            "poor_role_model_compatibility": sorted(
                poor_compatibility,
                key=lambda x: x["success_rate"]
            )[:5],
            "timestamp": datetime.now(timezone.utc).isoformat()
        }
    
    def export_evolution_materials(self) -> Path:
        """
        進化材料をエクスポート
        
        Returns
        -------
        Path
            エクスポートファイルのパス
        """
        materials = {
            "stop_reasons": dict(self.stop_reasons),
            "granularity_adjustments": self.granularity_adjustments[-100:],  # 最新100件
            "checkpoint_stagnations": dict(self.checkpoint_stagnations),
            "role_model_compatibility": {
                role: dict(models)
                for role, models in self.role_model_compatibility.items()
            },
            "weak_points": self.get_weak_points(),
            "exported_at": datetime.now(timezone.utc).isoformat()
        }
        
        export_file = self.observability_dir / f"evolution_materials_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}.json"
        with open(export_file, "w", encoding="utf-8") as f:
            json.dump(materials, f, indent=2, ensure_ascii=False)
        
        logger.info(f"[Observability] Evolution materials exported to {export_file}")
        return export_file



