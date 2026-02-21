"""
config_manager.py
Config Manager - Factory Layer 設定管理システム

設定ファイルの読み込み・再読み込み・動的更新を実行
"""
from __future__ import annotations

import logging
import json
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime, timezone

try:
    import yaml
    YAML_AVAILABLE = True
except ImportError:
    YAML_AVAILABLE = False
    yaml = None

logger = logging.getLogger("config_manager")


class ConfigManager:
    """
    Factory Layer 設定管理システム
    
    設定ファイルを読み込み、WatchDog / LoopHeal / Scheduler などの
    パラメータを動的に更新できるようにする
    """
    
    def __init__(
        self,
        base_dir: Path,
        config_file: Optional[Path] = None
    ):
        """
        Parameters
        ----------
        base_dir : Path
            プロジェクトルートディレクトリ
        config_file : Optional[Path]
            設定ファイルパス（Noneの場合は config.yaml を探す）
        """
        self.base_dir = Path(base_dir)
        
        # 設定ファイルの検索
        if config_file is None:
            # config.yaml を優先（YAML利用可能な場合）、なければ config.json
            yaml_path = self.base_dir / "config.yaml"
            json_path = self.base_dir / "config.json"
            
            if YAML_AVAILABLE and yaml_path.exists():
                self.config_file = yaml_path
                self.config_format = "yaml"
            elif json_path.exists():
                self.config_file = json_path
                self.config_format = "json"
            else:
                # デフォルトで config.yaml を作成（YAML利用可能な場合）
                if YAML_AVAILABLE:
                    self.config_file = yaml_path
                    self.config_format = "yaml"
                else:
                    self.config_file = json_path
                    self.config_format = "json"
        else:
            self.config_file = Path(config_file)
            if self.config_file.suffix == ".yaml" or self.config_file.suffix == ".yml":
                self.config_format = "yaml"
            else:
                self.config_format = "json"
        
        # 現在の設定
        self.current_config: Dict[str, Any] = {}
        self.config_loaded_at: Optional[datetime] = None
        
        # デフォルト設定
        self.default_config = self._get_default_config()
        
        # 初回読み込み
        self.reload_config()
    
    def _get_default_config(self) -> Dict[str, Any]:
        """
        デフォルト設定を取得
        
        Returns
        -------
        Dict[str, Any]
            デフォルト設定
        """
        return {
            "factory": {
                "watchdog": {
                    "enabled": True,
                    "check_interval_seconds": 60.0,
                    "consecutive_failures_threshold": 3,
                    "enable_auto_recovery": True
                },
                "loop_heal": {
                    "auto_enabled": False,
                    "interval_seconds": 300,  # 5分
                    "max_iterations": 3,
                    "skip_tests": False
                },
                "scheduler": {
                    "loop_heal_auto": {
                        "enabled": False,
                        "interval_seconds": 300
                    },
                    "log_rotation": {
                        "enabled": True,
                        "hour": 3,
                        "minute": 0,
                        "timezone": "UTC"
                    }
                },
            "log_rotation": {
                "days_before_compress": 1,
                "days_before_delete": None  # None = 削除しない
            },
            "exploration_mode": {
                "current_mode": "safe"  # safe | aggressive | hybrid
            }
        }
        }
    
    def load_config(self) -> Dict[str, Any]:
        """
        設定ファイルを読み込む
        
        Returns
        -------
        Dict[str, Any]
            読み込んだ設定（デフォルトとマージ済み）
        """
        config = self.default_config.copy()
        
        if not self.config_file.exists():
            logger.warning(f"[ConfigManager] Config file not found: {self.config_file}, using defaults")
            return config
        
        try:
            with open(self.config_file, "r", encoding="utf-8") as f:
                if self.config_format == "yaml":
                    if not YAML_AVAILABLE:
                        logger.warning("[ConfigManager] YAML not available, cannot load YAML config")
                        return config
                    file_config = yaml.safe_load(f) or {}
                else:
                    file_config = json.load(f)
            
            # デフォルト設定とマージ（ファイルの設定が優先）
            config = self._deep_merge(config, file_config)
            
            logger.info(f"[ConfigManager] Config loaded from {self.config_file}")
            return config
            
        except Exception as e:
            logger.error(f"[ConfigManager] Failed to load config: {e}", exc_info=True)
            return config
    
    def _deep_merge(self, base: Dict[str, Any], update: Dict[str, Any]) -> Dict[str, Any]:
        """
        辞書を再帰的にマージ
        
        Parameters
        ----------
        base : Dict[str, Any]
            ベース辞書
        update : Dict[str, Any]
            更新辞書
        
        Returns
        -------
        Dict[str, Any]
            マージ後の辞書
        """
        result = base.copy()
        
        for key, value in update.items():
            if key in result and isinstance(result[key], dict) and isinstance(value, dict):
                result[key] = self._deep_merge(result[key], value)
            else:
                result[key] = value
        
        return result
    
    def reload_config(self) -> Dict[str, Any]:
        """
        設定を再読み込み
        
        Returns
        -------
        Dict[str, Any]
            読み込んだ設定
        """
        self.current_config = self.load_config()
        self.config_loaded_at = datetime.now(timezone.utc)
        
        logger.info(f"[ConfigManager] Config reloaded at {self.config_loaded_at.isoformat()}")
        return self.current_config
    
    def get_config(self, key_path: Optional[str] = None) -> Any:
        """
        設定値を取得
        
        Parameters
        ----------
        key_path : Optional[str]
            設定キーのパス（例: "factory.watchdog.check_interval_seconds"）
            Noneの場合は全設定を返す
        
        Returns
        -------
        Any
            設定値
        """
        if key_path is None:
            return self.current_config
        
        keys = key_path.split(".")
        value = self.current_config
        
        for key in keys:
            if isinstance(value, dict) and key in value:
                value = value[key]
            else:
                return None
        
        return value
    
    def get_factory_config(self) -> Dict[str, Any]:
        """
        Factory Layer の設定を取得
        
        Returns
        -------
        Dict[str, Any]
            Factory Layer 設定
        """
        return self.get_config("factory") or {}
    
    def get_watchdog_config(self) -> Dict[str, Any]:
        """
        WatchDog の設定を取得
        
        Returns
        -------
        Dict[str, Any]
            WatchDog 設定
        """
        factory_config = self.get_factory_config()
        return factory_config.get("watchdog", {})
    
    def get_loop_heal_config(self) -> Dict[str, Any]:
        """
        LoopHeal の設定を取得
        
        Returns
        -------
        Dict[str, Any]
            LoopHeal 設定
        """
        factory_config = self.get_factory_config()
        return factory_config.get("loop_heal", {})
    
    def get_scheduler_config(self) -> Dict[str, Any]:
        """
        Scheduler の設定を取得
        
        Returns
        -------
        Dict[str, Any]
            Scheduler 設定
        """
        factory_config = self.get_factory_config()
        return factory_config.get("scheduler", {})
    
    def get_log_rotation_config(self) -> Dict[str, Any]:
        """
        Log Rotation の設定を取得
        
        Returns
        -------
        Dict[str, Any]
            Log Rotation 設定
        """
        factory_config = self.get_factory_config()
        return factory_config.get("log_rotation", {})
    
    def save_config(self, config: Optional[Dict[str, Any]] = None) -> bool:
        """
        設定をファイルに保存
        
        Parameters
        ----------
        config : Optional[Dict[str, Any]]
            保存する設定（Noneの場合は現在の設定を保存）
        
        Returns
        -------
        bool
            保存成功したかどうか
        """
        if config is None:
            config = self.current_config
        
        try:
            # 設定ファイルのディレクトリが存在することを確認
            self.config_file.parent.mkdir(parents=True, exist_ok=True)
            
            with open(self.config_file, "w", encoding="utf-8") as f:
                if self.config_format == "yaml":
                    if not YAML_AVAILABLE:
                        logger.error("[ConfigManager] YAML not available, cannot save YAML config")
                        return False
                    yaml.dump(config, f, default_flow_style=False, allow_unicode=True, indent=2)
                else:
                    json.dump(config, f, indent=2, ensure_ascii=False)
            
            logger.info(f"[ConfigManager] Config saved to {self.config_file}")
            return True
            
        except Exception as e:
            logger.error(f"[ConfigManager] Failed to save config: {e}", exc_info=True)
            return False
    
    def get_status(self) -> Dict[str, Any]:
        """
        設定管理の状態を取得
        
        Returns
        -------
        Dict[str, Any]
            状態情報
        """
        return {
            "status": "ok",
            "config_file": str(self.config_file),
            "config_format": self.config_format,
            "config_exists": self.config_file.exists(),
            "config_loaded_at": self.config_loaded_at.isoformat() if self.config_loaded_at else None,
            "factory_config": self.get_factory_config(),
            "checked_at": datetime.now(timezone.utc).isoformat()
        }

