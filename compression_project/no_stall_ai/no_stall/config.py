"""Configuration and recovery services for NoStall AI."""

# PyYAML is required for this module: pip install PyYAML
import os
import shutil
import time
from pathlib import Path
from string import Template

import yaml


class ConfigManager:
    """Manages configuration with a priority of Env > YAML > Defaults."""

    def __init__(self, config_path="config.yaml"):
        self.config = self._load(config_path)

    def _load(self, config_path: str) -> dict:
        """Loads configuration with priority: Env > YAML > Defaults."""
        defaults = {
            "thresholds": {
                "sim_thr": 0.9,
                "score_floor": 0.5,
            },
            "log": {
                "path": "nostall_log.enc",
                "backup_interval": 100,
            },
            "notify": {
                "webhook": None,
            },
            "server": {
                "host": "127.0.0.1",
                "port": 8000,
            },
            "pdca": {
                "state_path": ".pdca_state.json",
            },
            "license": {
                "path": "license.json",
            },
            "watchdog": {
                "interval": 15,
                "timeout": 60,
                "max_failures": 3,
            },
            "updates": {
                "repo": None,
                "timeout": 5,
                "auto_check": False,
            },
        }

        yaml_config = {}
        if os.path.exists(config_path):
            try:
                with open(config_path, "r", encoding="utf-8") as f:
                    yaml_content_str = f.read()
                    yaml_content_str = Template(yaml_content_str).safe_substitute(os.environ)
                    yaml_config = yaml.safe_load(yaml_content_str) or {}
            except Exception as e:  # pylint: disable=broad-except
                print(f"Warning: Could not load or parse {config_path}. Error: {e}")

        config = self._merge_configs(defaults, yaml_config)
        self._override_with_env(config)
        return config

    def _merge_configs(self, base: dict, override: dict) -> dict:
        """Recursively merge two dictionaries."""
        for key, value in override.items():
            if isinstance(value, dict) and key in base and isinstance(base[key], dict):
                base[key] = self._merge_configs(base[key], value)
            else:
                base[key] = value
        return base

    def _override_with_env(self, config: dict, prefix="NOSTALL"):
        """Recursively override config with environment variables."""
        for key, value in config.items():
            env_key = f"{prefix}_{key.upper()}"
            if isinstance(value, dict):
                self._override_with_env(value, prefix=env_key)
            else:
                if env_key in os.environ:
                    config[key] = type(value)(os.environ[env_key]) if value is not None else os.environ[env_key]

    def get(self, key_path: str, default=None):
        """Get a value from the config using a dot-separated path."""
        keys = key_path.split(".")
        value = self.config
        try:
            for key in keys:
                value = value[key]
            return value
        except (KeyError, TypeError):
            return default


class RecoveryHandler:
    """Handles log backups and retries."""

    def __init__(self, logger, watchdog=None):
        self.logger = logger
        self.watchdog = watchdog

    def create_backup(self, log_path: str):
        """Creates a timestamped backup of the log file."""
        if not os.path.exists(log_path):
            return
        timestamp = time.strftime("%Y%m%d-%H%M%S")
        backup_path = f"{log_path}.{timestamp}.bak"
        try:
            shutil.copyfile(log_path, backup_path)
            if self.logger:
                self.logger.write("backup_created", {"path": backup_path})
        except Exception as e:  # pylint: disable=broad-except
            print(f"Error creating log backup: {e}")

    def restore_backup(self, log_path: str):
        """Restores the most recent log file from a backup."""
        backups = sorted([p for p in Path(log_path).parent.glob(f"{Path(log_path).name}.*.bak")])
        if not backups:
            return
        latest_backup = backups[-1]
        try:
            shutil.copyfile(latest_backup, log_path)
            if self.logger:
                self.logger.write("log_restored", {"path": str(latest_backup)})
        except Exception as e:  # pylint: disable=broad-except
            print(f"Error restoring log backup: {e}")

    def run_with_retry(self, func, retries=3, *args, **kwargs):
        """Runs a function with a fixed number of retries on failure."""
        for attempt in range(retries):
            try:
                result = func(*args, **kwargs)
                if self.watchdog:
                    self.watchdog.heartbeat()
                return result
            except KeyError as e:
                # recovery_hintなどのKeyErrorを安全に処理
                error_key = str(e).strip("'\"")
                if "recovery_hint" in error_key.lower() or "hint" in error_key.lower():
                    print(f"[RecoveryHandler] Missing key '{error_key}', using default recovery_hint")
                    error_info = {
                        "attempt": attempt + 1,
                        "retries": retries,
                        "error": str(e),
                        "recovery_hint": "Retry with default parameters",
                        "missing_key": error_key
                    }
                    if self.logger:
                        self.logger.write("recovery_keyerror", error_info)
                    # 再試行可能な場合は続行
                    if attempt + 1 < retries:
                        print(f"[RecoveryHandler] Retrying with default recovery_hint...")
                        continue
                    print(f"[RecoveryHandler] KeyError after {retries} attempts: {e}")
                    # 最後の試行でも失敗した場合は、デフォルト値で処理を続行
                    # ただし、呼び出し元でrecovery_hintが必要な場合は適切に処理される
                    raise
                else:
                    # その他のKeyErrorは通常の例外処理へ
                    raise
            except Exception as e:  # pylint: disable=broad-except
                error_info = {"attempt": attempt + 1, "retries": retries, "error": str(e)}
                # recovery_hintを安全に取得（存在しない場合はデフォルト値を使用）
                if isinstance(e, dict):
                    recovery_hint = e.get("recovery_hint", "Retry with default parameters")
                    error_info["recovery_hint"] = recovery_hint
                else:
                    error_info["recovery_hint"] = "Retry with default parameters"
                print(f"Attempt {attempt + 1}/{retries} failed: {e}")
                if self.logger:
                    self.logger.write("fail_safe", error_info)
                if self.watchdog:
                    self.watchdog.failure("recovery_failure", error_info)
                if attempt + 1 == retries:
                    print("All retries failed.")
                    raise
