"""
synergy_updater.py
Synergy Updater - ペア相性のELO化更新

STEP4-B: シナジー学習強化
"""

import json
from dataclasses import dataclass
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, List, Optional, Any
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))


@dataclass
class PairRecord:
    """Miniペアの成功/失敗記録"""
    mini_a: str
    mini_b: str
    success: bool


class SynergyUpdater:
    """
    軽量ELO方式で pair_synergy を更新するクラス。
    
    - pipeline_metrics.jsonl から Mini間のペア情報を集計
    - routing_profiles.json の pair_synergy を更新
    """
    
    def __init__(
        self,
        pipeline_metrics_path: Optional[Path] = None,
        router_config_path: Optional[Path] = None,
        days: int = 3,
        k: float = 8.0,
    ) -> None:
        """
        Parameters
        ----------
        pipeline_metrics_path : Optional[Path]
            pipeline_metrics.jsonlのパス（Noneの場合は自動検出）
        router_config_path : Optional[Path]
            routing_profiles.jsonのパス（Noneの場合は自動検出）
        days : int
            集計対象の日数（デフォルト: 3日）
        k : float
            ELO更新の係数（デフォルト: 8.0）
        """
        if pipeline_metrics_path is None:
            pipeline_metrics_path = BASE / "no_stall_ai" / "logs" / "pipeline_metrics.jsonl"
        self.pipeline_metrics_path = Path(pipeline_metrics_path)
        
        if router_config_path is None:
            router_config_path = BASE / "config" / "routing_profiles.json"
        self.router_config_path = Path(router_config_path)
        
        self.days = days
        self.k = k
    
    # -----------------------------
    # pipeline_metrics.jsonl からペア（A→B）の成功/失敗を集計
    # -----------------------------
    def collect_pairs(self) -> List[PairRecord]:
        """
        pipeline_metrics.jsonlからMiniペアの成功/失敗を集計
        
        Returns
        -------
        List[PairRecord]
            Miniペアの記録リスト
        """
        pairs: List[PairRecord] = []
        
        if not self.pipeline_metrics_path.exists():
            return pairs
        
        # 期間の開始時刻
        cutoff = datetime.now(timezone.utc) - timedelta(days=self.days)
        
        try:
            with self.pipeline_metrics_path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    
                    try:
                        record = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    
                    # タイムスタンプをチェック
                    timestamp_str = record.get("timestamp", "")
                    if timestamp_str:
                        try:
                            # ISO形式のタイムスタンプをパース
                            if timestamp_str.endswith("Z"):
                                timestamp_str = timestamp_str[:-1] + "+00:00"
                            record_time = datetime.fromisoformat(timestamp_str.replace("Z", "+00:00"))
                            if record_time < cutoff:
                                continue
                        except Exception:
                            pass  # タイムスタンプパース失敗時は続行
                    
                    # Clarify → Commit のペアを取得
                    clarify_mini_id = record.get("clarify_mini_id")
                    commit_mini_id = record.get("commit_mini_id")
                    success = record.get("success", False)
                    
                    if clarify_mini_id and commit_mini_id:
                        pairs.append(PairRecord(
                            mini_a=clarify_mini_id,
                            mini_b=commit_mini_id,
                            success=success
                        ))
                    
                    # Depth1 → Commit のペア（多段Clarifyの場合）
                    depth1_mini_id = record.get("clarify_depth1_mini_id")
                    if depth1_mini_id and commit_mini_id:
                        pairs.append(PairRecord(
                            mini_a=depth1_mini_id,
                            mini_b=commit_mini_id,
                            success=success
                        ))
                    
                    # Depth3 → Commit のペア
                    depth3_mini_id = record.get("clarify_depth3_mini_id")
                    if depth3_mini_id and commit_mini_id:
                        pairs.append(PairRecord(
                            mini_a=depth3_mini_id,
                            mini_b=commit_mini_id,
                            success=success
                        ))
                    
                    # Commit → Role のペア
                    role_mini_id = record.get("role_mini_id")
                    if commit_mini_id and role_mini_id:
                        pairs.append(PairRecord(
                            mini_a=commit_mini_id,
                            mini_b=role_mini_id,
                            success=success
                        ))
        
        except Exception as e:
            print(f"[SynergyUpdater] Error reading pipeline metrics: {e}")
        
        return pairs
    
    # -----------------------------
    # Router設定の読み書き
    # -----------------------------
    def _load_router_config(self) -> Dict[str, Any]:
        """routing_profiles.jsonを読み込み"""
        if not self.router_config_path.exists():
            # デフォルト設定を作成
            default_config = {
                "profiles": {
                    "default": {
                        "clarify_threshold": 0.5,
                        "retry_limit": 3,
                        "mini_weights": {}
                    }
                },
                "pair_synergy": {}
            }
            return default_config
        
        try:
            with self.router_config_path.open("r", encoding="utf-8") as f:
                config = json.load(f)
            
            # pair_synergyが存在しない場合は初期化
            if "pair_synergy" not in config:
                config["pair_synergy"] = {}
            
            return config
        except Exception as e:
            print(f"[SynergyUpdater] Error loading router config: {e}")
            return {
                "profiles": {
                    "default": {
                        "clarify_threshold": 0.5,
                        "retry_limit": 3,
                        "mini_weights": {}
                    }
                },
                "pair_synergy": {}
            }
    
    def _save_router_config(self, cfg: Dict[str, Any]) -> None:
        """routing_profiles.jsonを保存"""
        # 一時ファイルに書き込んでから置き換え（アトミック操作）
        tmp = self.router_config_path.with_suffix(".tmp")
        try:
            with tmp.open("w", encoding="utf-8") as f:
                json.dump(cfg, f, ensure_ascii=False, indent=2)
            tmp.replace(self.router_config_path)
        except Exception as e:
            print(f"[SynergyUpdater] Error saving router config: {e}")
            if tmp.exists():
                tmp.unlink()
    
    # -----------------------------
    # ELO風にペアの相性を更新
    # -----------------------------
    def _elo_update(self, old_rating: float, success: bool) -> float:
        """
        ELO風のレーティング更新
        
        Parameters
        ----------
        old_rating : float
            現在のレーティング
        success : bool
            成功したかどうか
        
        Returns
        -------
        float
            新しいレーティング
        """
        expected = 0.5  # 期待値（中立）
        score = 1.0 if success else 0.0
        new_rating = old_rating + self.k * (score - expected)
        
        # レーティングを-10.0〜10.0の範囲に制限（オプション）
        return max(-10.0, min(10.0, new_rating))
    
    def update_synergy(self) -> int:
        """
        pair_synergy を更新し、更新したペア数を返す
        
        Returns
        -------
        int
            更新したペア数
        """
        pairs = self.collect_pairs()
        if not pairs:
            print(f"[SynergyUpdater] No pairs found in last {self.days} days")
            return 0
        
        cfg = self._load_router_config()
        pair_synergy: Dict[str, Dict[str, float]] = cfg.setdefault("pair_synergy", {})
        
        updated_pairs = 0
        
        for rec in pairs:
            if rec.mini_a == rec.mini_b:
                # 自分→自分はスキップ
                continue
            
            # mini_aのエントリを取得または作成
            m1 = pair_synergy.setdefault(rec.mini_a, {})
            
            # 現在のレーティングを取得（デフォルト: 0.0）
            current = float(m1.get(rec.mini_b, 0.0))
            
            # ELO更新
            new_rating = self._elo_update(current, rec.success)
            m1[rec.mini_b] = new_rating
            
            updated_pairs += 1
        
        # 設定を保存
        self._save_router_config(cfg)
        
        print(f"[SynergyUpdater] Updated {updated_pairs} pair synergy records")
        return updated_pairs


def main():
    """
    手動実行用:
    python -m no_stall.synergy_updater
    """
    base = BASE
    
    pipeline_metrics = base / "no_stall_ai" / "logs" / "pipeline_metrics.jsonl"
    router_config = base / "config" / "routing_profiles.json"
    
    updater = SynergyUpdater(
        pipeline_metrics_path=pipeline_metrics,
        router_config_path=router_config,
        days=3,
        k=8.0,
    )
    
    count = updater.update_synergy()
    print(f"Updated {count} pair synergy records.")


if __name__ == "__main__":
    main()


