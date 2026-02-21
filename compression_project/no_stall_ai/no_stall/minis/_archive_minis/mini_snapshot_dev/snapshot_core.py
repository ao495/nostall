"""
snapshot_core.py
DevSnapshotMini の心臓部 - スナップショット生成ロジック
"""
import json
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List, Optional
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[4]  # mini_snapshot_dev/ -> minis/ -> no_stall/ -> no_stall_ai/ -> compression_project/
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))


class SnapshotCollector:
    """
    スナップショットデータを収集するクラス
    """
    
    def __init__(self):
        self.base_dir = BASE
        self.minis_dir = BASE / "no_stall_ai" / "no_stall" / "minis"
        self.output_dir = BASE / "no_stall_ai" / "no_stall" / "output" / "snapshot"
        self.evo_report_dir = BASE / "no_stall_ai" / "no_stall" / "output" / "evo_report"
        
        # 出力ディレクトリを作成
        self.output_dir.mkdir(parents=True, exist_ok=True)
    
    def collect_world_state(self) -> Dict[str, Any]:
        """
        A: 世界状態を収集
        
        Returns
        -------
        Dict[str, Any]
            世界状態データ
        """
        world_state = {
            "phase": "implementation",  # TODO: 実際のphaseを検出
            "scope": "router",  # TODO: 実際のscopeを検出
            "intent": "AIの自律開発インフラ完成",
            "facts": []
        }
        
        # TODO: 実際のworld_stateを検出するロジックを追加
        # 例: world_state.jsonから読み込む、またはChatGPT対話から抽出
        
        return world_state
    
    def collect_progress_info(self) -> Dict[str, Any]:
        """
        B: 進捗情報を収集
        
        Returns
        -------
        Dict[str, Any]
            進捗情報データ
        """
        progress = {
            "router": self._get_router_state(),
            "evolution": self._get_evolution_summary(),
            "predictor": self._get_predictor_output(),
            "drift": self._get_drift_status(),
            "synergy": self._get_synergy_top_pairs(),
            "elite_retired": self._get_elite_retired_changes()
        }
        
        return progress
    
    def _get_router_state(self) -> Dict[str, Any]:
        """Routerの最新状態を取得"""
        # TODO: Hub APIから取得、またはログから集計
        return {
            "total_minis": 0,
            "active_minis": 0,
            "last_selection": None
        }
    
    def _get_evolution_summary(self) -> Dict[str, Any]:
        """Evolutionの最新サマリを取得"""
        try:
            evolution_file = self.evo_report_dir / "evolution_summary.json"
            if evolution_file.exists():
                with evolution_file.open("r", encoding="utf-8") as f:
                    return json.load(f)
        except Exception:
            pass
        
        # デフォルト値
        return {
            "elite_count": 0,
            "retired_count": 0,
            "total_minis": 0
        }
    
    def _get_predictor_output(self) -> Dict[str, Any]:
        """Predictorの最新出力を取得"""
        try:
            prediction_file = self.evo_report_dir / "prediction.json"
            if prediction_file.exists():
                with prediction_file.open("r", encoding="utf-8") as f:
                    data = json.load(f)
                    return {
                        "summary": data.get("summary", {}),
                        "per_mini_count": len(data.get("per_mini", {}))
                    }
        except Exception:
            pass
        
        return {"summary": {}, "per_mini_count": 0}
    
    def _get_drift_status(self) -> Dict[str, Any]:
        """Drift状況を取得"""
        # TODO: 実際のdrift計算結果を取得
        return {
            "avg_drift": 0.0,
            "status": "Stable",
            "high_drift_minis": []
        }
    
    def _get_synergy_top_pairs(self) -> List[Dict[str, Any]]:
        """Synergyトップペアを取得"""
        # TODO: Hub APIから取得、またはログから集計
        return []
    
    def _get_elite_retired_changes(self) -> Dict[str, Any]:
        """Elite/Retiredの直近の変動を取得"""
        # TODO: evolution_timelineから取得
        return {
            "recent_elite": [],
            "recent_retired": []
        }
    
    def collect_file_structure(self) -> Dict[str, Any]:
        """
        C: フォルダ構造 & モジュール一覧を収集
        
        Returns
        -------
        Dict[str, Any]
            ファイル構造データ
        """
        structure = {
            "minis": self._get_minis_structure(),
            "modules": self._get_modules_list()
        }
        
        return structure
    
    def _get_minis_structure(self) -> List[str]:
        """Minisフォルダの構造を取得（軽量化したTree形式）"""
        minis_list = []
        
        if not self.minis_dir.exists():
            return minis_list
        
        for mini_dir in sorted(self.minis_dir.iterdir()):
            if mini_dir.is_dir() and not mini_dir.name.startswith("__"):
                minis_list.append(mini_dir.name)
        
        return minis_list
    
    def _get_modules_list(self) -> List[str]:
        """モジュール一覧を取得"""
        modules = []
        
        # no_stall/配下の主要モジュールを取得
        no_stall_dir = BASE / "no_stall_ai" / "no_stall"
        if no_stall_dir.exists():
            for py_file in sorted(no_stall_dir.glob("*.py")):
                if not py_file.name.startswith("__"):
                    modules.append(py_file.stem)
        
        return modules
    
    def collect_next_will(self) -> List[str]:
        """
        D: 次に進むべき"Will"を収集
        
        Returns
        -------
        List[str]
            Willのリスト
        """
        will_list = []
        
        # AutoMaintainerから拾う（TODO: 実際の実装）
        # 直近のChatGPT対話から抽出（TODO: 実際の実装）
        
        # デフォルトのWill
        will_list.extend([
            "Router × Future scoreの動作検証",
            "predictor → evolution連動の最終チューニング",
            "年末調整アプリに戻る前にsnapshotを取る習慣を整備"
        ])
        
        return will_list
    
    def generate_snapshot(self) -> Dict[str, Any]:
        """
        スナップショットを生成
        
        Returns
        -------
        Dict[str, Any]
            スナップショットデータ
        """
        now = datetime.now(timezone.utc)
        timestamp = now.strftime("%Y-%m-%d_%H-%M")
        
        snapshot = {
            "timestamp": now.isoformat(),
            "timestamp_readable": timestamp,
            "world_state": self.collect_world_state(),
            "progress": self.collect_progress_info(),
            "file_structure": self.collect_file_structure(),
            "next_will": self.collect_next_will()
        }
        
        return snapshot
    
    def save_snapshot(self, snapshot: Dict[str, Any]) -> Dict[str, str]:
        """
        スナップショットを保存
        
        Parameters
        ----------
        snapshot : Dict[str, Any]
            スナップショットデータ
            
        Returns
        -------
        Dict[str, str]
            保存されたファイルのパス
        """
        timestamp = snapshot["timestamp_readable"]
        
        # JSONファイルを保存
        json_path = self.output_dir / f"snapshot_{timestamp}.json"
        with json_path.open("w", encoding="utf-8") as f:
            json.dump(snapshot, f, ensure_ascii=False, indent=2)
        
        # 最新版を上書き保存
        last_snapshot_path = self.output_dir / "last_snapshot.json"
        with last_snapshot_path.open("w", encoding="utf-8") as f:
            json.dump(snapshot, f, ensure_ascii=False, indent=2)
        
        return {
            "json": str(json_path.relative_to(self.base_dir)),
            "last_snapshot": str(last_snapshot_path.relative_to(self.base_dir))
        }







