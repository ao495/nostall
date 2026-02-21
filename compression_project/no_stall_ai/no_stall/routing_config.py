"""
Routing Configuration Loader

routing_profiles.json を読み込み、Commander で使用する設定を提供する。
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict, Optional


class RoutingConfig:
    """
    NoStall Commander 用のルーティング設定読み込みクラス。

    - プロファイル単位の設定（default / speed / stable など）
    - Miniごとの weight override
    - clarify_threshold の取得
    """

    def __init__(self, config_path: Path) -> None:
        self.config_path = config_path
        self._config: Dict[str, Any] = {}
        self.load()

    def load(self) -> None:
        if not self.config_path.exists():
            # 初期値。auto_tuner 側があとで上書きする前提
            self._config = {
                "profiles": {
                    "default": {
                        "clarify_threshold": 0.5,
                        "retry_limit": 3,
                        "mini_weights": {}
                    }
                }
            }
            return

        try:
            with self.config_path.open("r", encoding="utf-8") as f:
                self._config = json.load(f)
        except Exception as e:
            print(f"[WARNING] Failed to load routing config: {e}, using default")
            self._config = {
                "profiles": {
                    "default": {
                        "clarify_threshold": 0.5,
                        "retry_limit": 3,
                        "mini_weights": {}
                    }
                }
            }

    def reload(self) -> None:
        """設定ファイルを再読み込み"""
        self.load()

    def _get_profile(self, profile: str) -> Dict[str, Any]:
        profiles = self._config.get("profiles", {})
        return profiles.get(profile, profiles.get("default", {}))

    def get_clarify_threshold(self, profile: str = "default") -> float:
        prof = self._get_profile(profile)
        value = prof.get("clarify_threshold", 0.5)
        try:
            return float(value)
        except Exception:
            return 0.5

    def get_retry_limit(self, profile: str = "default") -> int:
        prof = self._get_profile(profile)
        value = prof.get("retry_limit", 3)
        try:
            return int(value)
        except Exception:
            return 3

    def get_mini_weight(
        self,
        mini_id: str,
        profile: str = "default",
        default: float = 1.0,
        role: Optional[str] = None,
        depth: Optional[int] = None,
    ) -> float:
        """
        Miniのweightを取得（ロール別・深度別ネスト構造対応）
        
        STEP2: depth-aware対応
        - clarify_depth0, clarify_depth1, clarify_depth3 を個別に管理
        - depthが指定されている場合は、depth別のweightを優先的に取得
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        profile : str
            プロファイル名
        default : float
            デフォルト値
        role : Optional[str]
            ロール名（指定されている場合はロール別のweightを取得）
        depth : Optional[int]
            深度（0, 1, 3）。clarifyロールの場合に使用
        
        Returns
        -------
        float
            Miniのweight
        """
        prof = self._get_profile(profile)
        weights = prof.get("mini_weights", {}) or {}
        
        # STEP2: depth-aware対応
        # clarifyロールでdepthが指定されている場合、depth別のweightを優先
        if role == "clarify" and depth is not None:
            depth_role_key = f"clarify_depth{depth}"
            if depth_role_key in weights:
                depth_weights = weights[depth_role_key]
                if isinstance(depth_weights, dict):
                    value = depth_weights.get(mini_id, default)
                    try:
                        return float(value)
                    except Exception:
                        pass  # フォールバック
        
        # ロール別ネスト構造の場合
        if role and role in weights:
            role_weights = weights[role]
            if isinstance(role_weights, dict):
                value = role_weights.get(mini_id, default)
                try:
                    return float(value)
                except Exception:
                    pass  # フォールバック
        
        # 旧形式（フラット構造）の互換性
        value = weights.get(mini_id, default)
        try:
            return float(value)
        except Exception:
            return default

