"""
mini_variation_manager.py
Mini変異管理システム

各Miniにランダムで微差を注入して、個体差を生み出す
- heuristic_weight を微調整
- retry回数を1〜3でランダム化
- timeoutを微妙に変える
- probing_frequency に偏差をつける
"""

import json
import random
import hashlib
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime


class MiniVariationManager:
    """
    Mini変異管理クラス
    
    各Miniにランダムで微差を注入して、個体差を生み出す
    """
    
    def __init__(self, base_dir: Optional[Path] = None):
        """
        初期化
        
        Parameters
        ----------
        base_dir : Path, optional
            Miniディレクトリのベースパス
        """
        if base_dir is None:
            base_dir = Path(__file__).parent / "minis"
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        # 変異設定ファイルのパス
        self.variations_file = self.base_dir / "variations.json"
        self.variations: Dict[str, Dict[str, Any]] = {}
        self._load_variations()
    
    def _load_variations(self):
        """変異設定を読み込む"""
        try:
            if self.variations_file.exists():
                with open(self.variations_file, "r", encoding="utf-8") as f:
                    self.variations = json.load(f)
        except Exception:
            self.variations = {}
    
    def _save_variations(self):
        """変異設定を保存"""
        try:
            with open(self.variations_file, "w", encoding="utf-8") as f:
                json.dump(self.variations, f, indent=2, ensure_ascii=False)
        except Exception as e:
            print(f"[VariationManager] Failed to save variations: {e}")
    
    def _generate_variation_seed(self, mini_id: str) -> int:
        """
        Mini IDから変異シードを生成
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        
        Returns
        -------
        int
            変異シード（0-999）
        """
        # Mini IDをハッシュ化してシードを生成
        hash_obj = hashlib.md5(mini_id.encode())
        seed = int(hash_obj.hexdigest(), 16) % 1000
        return seed
    
    def inject_variations(self, mini_id: str, base_config: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        役割のズレを起こす（ランダム変異シード注入）
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        base_config : Dict[str, Any], optional
            ベース設定
        
        Returns
        -------
        Dict[str, Any]
            変異を注入した設定
        """
        if base_config is None:
            base_config = {}
        
        # 既存の変異がある場合はそれを使用、なければ新規生成
        if mini_id in self.variations:
            variations = self.variations[mini_id]
        else:
            # 変異シードを生成
            seed = self._generate_variation_seed(mini_id)
            random.seed(seed)
            
            # 変異を生成
            variations = {
                "heuristic_weight": base_config.get("heuristic_weight", 1.0) * random.uniform(0.8, 1.2),
                "retry_count": random.randint(1, 3),
                "timeout_ms": base_config.get("timeout_ms", 5000) * random.uniform(0.7, 1.3),
                "probing_frequency": max(1, base_config.get("probing_frequency", 10) + random.randint(-3, 3)),
                "variation_seed": seed,
                "created_at": datetime.now().isoformat(),
            }
            
            # 変異を保存
            self.variations[mini_id] = variations
            self._save_variations()
        
        # ベース設定に変異をマージ
        result = {**base_config, **variations}
        
        return result
    
    def get_variation(self, mini_id: str) -> Optional[Dict[str, Any]]:
        """
        Miniの変異設定を取得
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        
        Returns
        -------
        Optional[Dict[str, Any]]
            変異設定（存在しない場合None）
        """
        return self.variations.get(mini_id)
    
    def reset_variation(self, mini_id: str):
        """
        Miniの変異をリセット
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        """
        if mini_id in self.variations:
            del self.variations[mini_id]
            self._save_variations()
    
    def reset_all_variations(self):
        """すべての変異をリセット"""
        self.variations = {}
        self._save_variations()
    
    def apply_variations_to_mini(self, mini_id: str, mini_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Mini情報に変異を適用
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        mini_info : Dict[str, Any]
            Mini情報
        
        Returns
        -------
        Dict[str, Any]
            変異を適用したMini情報
        """
        variations = self.inject_variations(mini_id)
        
        # Mini情報に変異をマージ
        result = {**mini_info}
        
        # 変異パラメータを追加
        if "variation_params" not in result:
            result["variation_params"] = {}
        
        result["variation_params"].update({
            "heuristic_weight": variations.get("heuristic_weight", 1.0),
            "retry_count": variations.get("retry_count", 1),
            "timeout_ms": variations.get("timeout_ms", 5000),
            "probing_frequency": variations.get("probing_frequency", 10),
        })
        
        return result


# グローバルインスタンス
_variation_manager: Optional[MiniVariationManager] = None


def get_variation_manager() -> MiniVariationManager:
    """変異管理マネージャーのシングルトンインスタンスを取得"""
    global _variation_manager
    if _variation_manager is None:
        _variation_manager = MiniVariationManager()
    return _variation_manager












