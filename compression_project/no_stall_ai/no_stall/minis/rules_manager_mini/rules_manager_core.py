"""
rules_manager_mini.py
ルール管理Mini（記憶係） - ルールJSONの読み書きとMiniごとの行動方針管理を担当

役割：
- ルールJSONの読み書き
- Miniごとの行動方針管理
- しきい値の自動更新
- 相性Map / ELOの保管
- 安全ルールの適用
"""

import json
import logging
from typing import Dict, Any, Optional, List
from datetime import datetime
from pathlib import Path
import requests
from ..mini_base import MiniBase

logger = logging.getLogger("rules_manager.mini")


class RulesManagerMini(MiniBase):
    """
    ルール管理Mini（記憶係）
    
    Miniネットワーク全体の「文化」や「法律」を管理する上位レイヤーMini。
    ルールJSONの読み書き、Miniごとの行動方針管理、相性Map/ELOの保管を行う。
    """
    
    # デフォルトのルールディレクトリ（絶対パスで設定）
    # __file__からプロジェクトルートを特定
    _current_file = Path(__file__).resolve()
    # no_stall_ai/no_stall/minis/rules_manager_mini.py -> no_stall_ai/no_stall/config
    _project_config_dir = (_current_file.parent.parent / "config").resolve()
    DEFAULT_RULES_DIR = _project_config_dir
    DEFAULT_RULES_FILE = _project_config_dir / "nostall_rules.yaml"
    DEFAULT_ELO_FILE = _project_config_dir / "mini_elo_ratings.json"
    DEFAULT_SYNERGY_FILE = _project_config_dir / "mini_synergy_map.json"
    
    def __init__(
        self,
        mini_id: Optional[str] = None,
        heartbeat_interval: int = 5,
        hub_api_url: Optional[str] = None,
        rules_dir: Optional[Path] = None,
        task_port: Optional[int] = None,
    ):
        """
        ルール管理Miniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        rules_dir : Path, optional
            ルールファイルの保存ディレクトリ
        task_port : int, optional
            タスクAPI用のポート番号。Noneの場合はデフォルト値（9002）を使用
        """
        super().__init__(
            mini_id=mini_id or "rules_manager_mini_001",
            capabilities=["heartbeat", "monitor", "task", "rules", "memory"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill="memory",
            task_port=task_port or 9002,  # デフォルト: 9002
        )
        
        # rules_dirが指定されていない場合、デフォルトのconfigディレクトリを使用
        if rules_dir is None:
            self.rules_dir = self.DEFAULT_RULES_DIR.resolve()
        else:
            self.rules_dir = Path(rules_dir).resolve()
        
        self.rules_dir.mkdir(parents=True, exist_ok=True)
        self.logger.info(f"RulesManagerMini config directory: {self.rules_dir}")
        
        # ルールのキャッシュ
        self.rules_cache: Dict[str, Any] = {}
        self.elo_ratings: Dict[str, float] = {}
        self.synergy_map: Dict[str, Dict[str, float]] = {}
        
        # ルールファイルを読み込む
        self._load_rules()
        self._load_elo_ratings()
        self._load_synergy_map()
        
        self.logger.info(
            f"RulesManagerMini initialized: mini_id={self.mini_id}, "
            f"rules_dir={self.rules_dir}, hub_api_url={self.hub_api_url}"
        )
    
    def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        タスクを実行
        
        Parameters
        ----------
        task : str
            タスク名（"read_rules", "write_rules", "get_mini_rules", "update_elo", "get_synergy"など）
        params : Dict[str, Any]
            タスクパラメータ
        
        Returns
        -------
        Dict[str, Any]
            タスク実行結果
        """
        if task == "read_rules":
            return self._read_rules(params)
        elif task == "write_rules":
            return self._write_rules(params)
        elif task == "get_mini_rules":
            return self._get_mini_rules(params)
        elif task == "update_elo":
            return self._update_elo(params)
        elif task == "get_elo":
            return self._get_elo(params)
        elif task == "update_synergy":
            return self._update_synergy(params)
        elif task == "get_synergy":
            return self._get_synergy(params)
        elif task == "update_threshold":
            return self._update_threshold(params)
        elif task == "apply_safety_rules":
            return self._apply_safety_rules(params)
        else:
            return super().execute_task(task, params)
    
    def _read_rules(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        ルールを読み込む
        
        Parameters
        ----------
        params : Dict[str, Any]
            - rule_type: str (ルールタイプ: "all", "mini", "threshold", "safety"など)
            - mini_id: str (Mini ID、miniタイプの場合に必要)
            - force_reload: bool (キャッシュを無視して再読み込み)
        
        Returns
        -------
        Dict[str, Any]
            ルールデータ
        """
        rule_type = params.get("rule_type", "all")
        force_reload = params.get("force_reload", False)
        
        if force_reload:
            self._load_rules()
        
        if rule_type == "all":
            return {
                "status": "ok",
                "rules": self.rules_cache
            }
        elif rule_type == "mini":
            mini_id = params.get("mini_id")
            if not mini_id:
                return {
                    "status": "error",
                    "message": "mini_id is required for mini rule type"
                }
            
            mini_rules = self.rules_cache.get("mini_rules", {}).get(mini_id, {})
            return {
                "status": "ok",
                "mini_id": mini_id,
                "rules": mini_rules
            }
        elif rule_type == "threshold":
            thresholds = self.rules_cache.get("thresholds", {})
            return {
                "status": "ok",
                "thresholds": thresholds
            }
        elif rule_type == "safety":
            safety_rules = self.rules_cache.get("safety_rules", {})
            return {
                "status": "ok",
                "safety_rules": safety_rules
            }
        else:
            return {
                "status": "error",
                "message": f"Unknown rule type: {rule_type}"
            }
    
    def _write_rules(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        ルールを書き込む
        
        Parameters
        ----------
        params : Dict[str, Any]
            - rule_type: str (ルールタイプ)
            - rules: Dict[str, Any] (ルールデータ)
            - mini_id: str (Mini ID、miniタイプの場合に必要)
        
        Returns
        -------
        Dict[str, Any]
            書き込み結果
        """
        rule_type = params.get("rule_type", "all")
        rules = params.get("rules", {})
        
        if rule_type == "all":
            self.rules_cache.update(rules)
        elif rule_type == "mini":
            mini_id = params.get("mini_id")
            if not mini_id:
                return {
                    "status": "error",
                    "message": "mini_id is required for mini rule type"
                }
            
            if "mini_rules" not in self.rules_cache:
                self.rules_cache["mini_rules"] = {}
            self.rules_cache["mini_rules"][mini_id] = rules
        elif rule_type == "threshold":
            if "thresholds" not in self.rules_cache:
                self.rules_cache["thresholds"] = {}
            self.rules_cache["thresholds"].update(rules)
        elif rule_type == "safety":
            if "safety_rules" not in self.rules_cache:
                self.rules_cache["safety_rules"] = {}
            self.rules_cache["safety_rules"].update(rules)
        else:
            return {
                "status": "error",
                "message": f"Unknown rule type: {rule_type}"
            }
        
        # ファイルに保存
        self._save_rules()
        
        return {
            "status": "ok",
            "message": f"Rules written successfully: {rule_type}"
        }
    
    def _get_mini_rules(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        Miniごとの行動方針を取得
        
        Parameters
        ----------
        params : Dict[str, Any]
            - mini_id: str (Mini ID)
        
        Returns
        -------
        Dict[str, Any]
            Miniの行動方針
        """
        mini_id = params.get("mini_id")
        if not mini_id:
            return {
                "status": "error",
                "message": "mini_id is required"
            }
        
        mini_rules = self.rules_cache.get("mini_rules", {}).get(mini_id, {})
        
        # デフォルトルールとマージ
        default_rules = self.rules_cache.get("default_mini_rules", {})
        
        merged_rules = {**default_rules, **mini_rules}
        
        return {
            "status": "ok",
            "mini_id": mini_id,
            "rules": merged_rules
        }
    
    def _update_elo(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        ELOレーティングを更新
        
        Parameters
        ----------
        params : Dict[str, Any]
            - mini_id: str (Mini ID)
            - elo: float (新しいELOレーティング)
            - delta: float (ELOの変化量、eloとdeltaのどちらかを指定)
        
        Returns
        -------
        Dict[str, Any]
            更新結果
        """
        mini_id = params.get("mini_id")
        if not mini_id:
            return {
                "status": "error",
                "message": "mini_id is required"
            }
        
        if "elo" in params:
            self.elo_ratings[mini_id] = params["elo"]
        elif "delta" in params:
            current_elo = self.elo_ratings.get(mini_id, 1000.0)
            self.elo_ratings[mini_id] = current_elo + params["delta"]
        else:
            return {
                "status": "error",
                "message": "Either 'elo' or 'delta' is required"
            }
        
        # ファイルに保存
        self._save_elo_ratings()
        
        # Hub APIに同期
        self._sync_elo_to_hub(mini_id, self.elo_ratings[mini_id])
        
        return {
            "status": "ok",
            "mini_id": mini_id,
            "elo": self.elo_ratings[mini_id]
        }
    
    def _get_elo(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        ELOレーティングを取得
        
        Parameters
        ----------
        params : Dict[str, Any]
            - mini_id: str (Mini ID、省略時は全Mini)
            - force_reload: bool (ファイルから再読み込み、デフォルト: False)
        
        Returns
        -------
        Dict[str, Any]
            ELOレーティング
        """
        # force_reloadが指定されている場合はファイルから再読み込み
        if params.get("force_reload", False):
            self._load_elo_ratings()
        
        mini_id = params.get("mini_id")
        
        if mini_id:
            elo = self.elo_ratings.get(mini_id, 1000.0)  # デフォルトELO
            return {
                "status": "ok",
                "mini_id": mini_id,
                "elo": elo
            }
        else:
            return {
                "status": "ok",
                "elo_ratings": self.elo_ratings
            }
    
    def _update_synergy(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        相性Mapを更新
        
        Parameters
        ----------
        params : Dict[str, Any]
            - mini_id_1: str (Mini ID 1)
            - mini_id_2: str (Mini ID 2)
            - synergy: float (相性スコア、0.0-1.0)
        
        Returns
        -------
        Dict[str, Any]
            更新結果
        """
        mini_id_1 = params.get("mini_id_1")
        mini_id_2 = params.get("mini_id_2")
        synergy = params.get("synergy", 0.5)
        
        if not mini_id_1 or not mini_id_2:
            return {
                "status": "error",
                "message": "mini_id_1 and mini_id_2 are required"
            }
        
        # 双方向の相性を設定
        if mini_id_1 not in self.synergy_map:
            self.synergy_map[mini_id_1] = {}
        if mini_id_2 not in self.synergy_map:
            self.synergy_map[mini_id_2] = {}
        
        self.synergy_map[mini_id_1][mini_id_2] = synergy
        self.synergy_map[mini_id_2][mini_id_1] = synergy
        
        # ファイルに保存
        self._save_synergy_map()
        
        # Hub APIに同期
        self._sync_synergy_to_hub(mini_id_1, mini_id_2, synergy)
        
        return {
            "status": "ok",
            "mini_id_1": mini_id_1,
            "mini_id_2": mini_id_2,
            "synergy": synergy
        }
    
    def _get_synergy(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        相性スコアを取得
        
        Parameters
        ----------
        params : Dict[str, Any]
            - mini_id_1: str (Mini ID 1)
            - mini_id_2: str (Mini ID 2)
            - force_reload: bool (ファイルから再読み込み、デフォルト: False)
        
        Returns
        -------
        Dict[str, Any]
            相性スコア
        """
        # force_reloadが指定されている場合はファイルから再読み込み
        if params.get("force_reload", False):
            self._load_synergy_map()
        
        mini_id_1 = params.get("mini_id_1")
        mini_id_2 = params.get("mini_id_2")
        
        if not mini_id_1 or not mini_id_2:
            return {
                "status": "error",
                "message": "mini_id_1 and mini_id_2 are required"
            }
        
        synergy = self.synergy_map.get(mini_id_1, {}).get(mini_id_2, 0.5)  # デフォルト相性
        
        return {
            "status": "ok",
            "mini_id_1": mini_id_1,
            "mini_id_2": mini_id_2,
            "synergy": synergy
        }
    
    def _update_threshold(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        しきい値を更新
        
        Parameters
        ----------
        params : Dict[str, Any]
            - threshold_name: str (しきい値名)
            - value: float (新しい値)
        
        Returns
        -------
        Dict[str, Any]
            更新結果
        """
        threshold_name = params.get("threshold_name")
        value = params.get("value")
        
        if not threshold_name:
            return {
                "status": "error",
                "message": "threshold_name is required"
            }
        
        if "thresholds" not in self.rules_cache:
            self.rules_cache["thresholds"] = {}
        
        old_value = self.rules_cache["thresholds"].get(threshold_name)
        self.rules_cache["thresholds"][threshold_name] = value
        
        # ファイルに保存
        self._save_rules()
        
        return {
            "status": "ok",
            "threshold_name": threshold_name,
            "old_value": old_value,
            "new_value": value
        }
    
    def _apply_safety_rules(self, params: Dict[str, Any]) -> Dict[str, Any]:
        """
        安全ルールを適用
        
        Parameters
        ----------
        params : Dict[str, Any]
            - action: str (実行しようとしているアクション)
            - mini_id: str (実行元Mini ID)
            - context: Dict[str, Any] (コンテキスト情報)
        
        Returns
        -------
        Dict[str, Any]
            安全ルール適用結果
        """
        action = params.get("action", "")
        mini_id = params.get("mini_id", "")
        context = params.get("context", {})
        
        safety_rules = self.rules_cache.get("safety_rules", {})
        
        # 危険なアクションをチェック
        dangerous_actions = safety_rules.get("dangerous_actions", [])
        blocked_actions = safety_rules.get("blocked_actions", [])
        
        if action in blocked_actions:
            return {
                "status": "blocked",
                "message": f"Action '{action}' is blocked by safety rules",
                "allowed": False
            }
        
        if action in dangerous_actions:
            return {
                "status": "warning",
                "message": f"Action '{action}' is dangerous, proceed with caution",
                "allowed": True,
                "requires_confirmation": True
            }
        
        # Miniごとの制限をチェック
        mini_rules = self._get_mini_rules({"mini_id": mini_id}).get("rules", {})
        mini_restrictions = mini_rules.get("restrictions", [])
        
        if action in mini_restrictions:
            return {
                "status": "blocked",
                "message": f"Action '{action}' is restricted for Mini '{mini_id}'",
                "allowed": False
            }
        
        return {
            "status": "ok",
            "message": "Action allowed",
            "allowed": True
        }
    
    def _load_rules(self):
        """ルールファイルを読み込む"""
        rules_file = self.rules_dir / "nostall_rules.json"
        
        if rules_file.exists():
            try:
                self.rules_cache = json.loads(rules_file.read_text(encoding="utf-8"))
                self.logger.info(f"Rules loaded from {rules_file}")
            except Exception as e:
                self.logger.warning(f"Failed to load rules: {e}")
                self.rules_cache = {}
        else:
            # デフォルトルールを設定
            self.rules_cache = {
                "default_mini_rules": {
                    "max_concurrent_tasks": 3,
                    "timeout_seconds": 30,
                    "retry_count": 2
                },
                "thresholds": {
                    "error_rate": 0.3,
                    "consecutive_failures": 5,
                    "execution_time_ms": 30000
                },
                "safety_rules": {
                    "dangerous_actions": ["delete_file", "network_request"],
                    "blocked_actions": ["format_disk", "shutdown_system"]
                },
                "mini_rules": {}
            }
            self._save_rules()
    
    def _save_rules(self):
        """ルールファイルに保存"""
        rules_file = self.rules_dir / "nostall_rules.json"
        try:
            rules_file.write_text(
                json.dumps(self.rules_cache, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            self.logger.debug(f"Rules saved to {rules_file}")
        except Exception as e:
            self.logger.error(f"Failed to save rules: {e}")
    
    def _load_elo_ratings(self):
        """ELOレーティングを読み込む（初期値付き）"""
        elo_file = self.rules_dir / "mini_elo_ratings.json"
        
        if elo_file.exists():
            try:
                self.elo_ratings = json.loads(elo_file.read_text(encoding="utf-8"))
                self.logger.info(f"ELO ratings loaded from {elo_file}")
            except Exception as e:
                self.logger.warning(f"Failed to load ELO ratings: {e}")
                self.elo_ratings = {}
        else:
            # ファイルが存在しない場合、上位3Miniの初期ELOを設定
            self.elo_ratings = {
                "messenger_mini_001": 1000.0,
                "metaprompt_mini_001": 1000.0,
                "rules_manager_mini_001": 1000.0,
            }
            self.logger.info("ELO ratings initialized with default values (1000.0)")
            # 初期値をファイルに保存
            self._save_elo_ratings()
    
    def _save_elo_ratings(self):
        """ELOレーティングを保存"""
        elo_file = self.rules_dir / "mini_elo_ratings.json"
        try:
            elo_file.write_text(
                json.dumps(self.elo_ratings, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            self.logger.debug(f"ELO ratings saved to {elo_file}")
        except Exception as e:
            self.logger.error(f"Failed to save ELO ratings: {e}")
    
    def _load_synergy_map(self):
        """相性Mapを読み込む（初期値付き）"""
        synergy_file = self.rules_dir / "mini_synergy_map.json"
        
        if synergy_file.exists():
            try:
                self.synergy_map = json.loads(synergy_file.read_text(encoding="utf-8"))
                self.logger.info(f"Synergy map loaded from {synergy_file}")
            except Exception as e:
                self.logger.warning(f"Failed to load synergy map: {e}")
                self.synergy_map = {}
        else:
            # ファイルが存在しない場合、上位3Mini間の初期相性を設定
            default_synergy = 0.8
            self.synergy_map = {
                "messenger_mini_001": {
                    "metaprompt_mini_001": default_synergy,
                    "rules_manager_mini_001": default_synergy,
                },
                "metaprompt_mini_001": {
                    "messenger_mini_001": default_synergy,
                    "rules_manager_mini_001": default_synergy,
                },
                "rules_manager_mini_001": {
                    "messenger_mini_001": default_synergy,
                    "metaprompt_mini_001": default_synergy,
                },
            }
            self.logger.info(f"Synergy map initialized with default values ({default_synergy})")
            # 初期値をファイルに保存
            self._save_synergy_map()
    
    def _save_synergy_map(self):
        """相性Mapを保存"""
        synergy_file = self.rules_dir / "mini_synergy_map.json"
        try:
            synergy_file.write_text(
                json.dumps(self.synergy_map, ensure_ascii=False, indent=2),
                encoding="utf-8"
            )
            self.logger.debug(f"Synergy map saved to {synergy_file}")
        except Exception as e:
            self.logger.error(f"Failed to save synergy map: {e}")
    
    def _sync_elo_to_hub(self, mini_id: str, elo_value: float):
        """
        Hub APIにELOレーティングを同期
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        elo_value : float
            ELOレーティング値
        """
        # 診断用: hub_api_urlの状態を確認
        self.logger.info(f"[RulesManagerMini] _sync_elo_to_hub called: mini_id={mini_id}, elo_value={elo_value}, hub_api_url={self.hub_api_url}")
        
        if not self.hub_api_url:
            self.logger.warning(f"[RulesManagerMini] Hub API URL not set, skipping ELO sync for {mini_id}")
            return
        
        try:
            url = f"{self.hub_api_url}/api/minis/elo/update"
            data = {"mini_id": mini_id, "elo": elo_value}
            self.logger.info(f"[RulesManagerMini] Syncing ELO to Hub: {url} with data {data}")
            # タイムアウトを10秒に延長（ネットワーク遅延やHub APIの処理時間を考慮）
            response = requests.put(url, json=data, timeout=10)
            self.logger.info(f"[RulesManagerMini] Hub response status: {response.status_code}")
            response.raise_for_status()
            result = response.json()
            self.logger.info(f"[RulesManagerMini] Hub ELO updated successfully: {result}")
        except requests.exceptions.ConnectionError as e:
            self.logger.error(f"[RulesManagerMini] Hub ELO sync failed (ConnectionError): {e}")
            self.logger.error(f"[RulesManagerMini] Failed to connect to {url}. Is Hub API running?")
        except requests.exceptions.Timeout as e:
            self.logger.error(f"[RulesManagerMini] Hub ELO sync failed (Timeout): {e}")
            self.logger.error(f"[RulesManagerMini] Request to {url} timed out after 3 seconds")
        except requests.exceptions.RequestException as e:
            self.logger.error(f"[RulesManagerMini] Hub ELO sync failed (RequestException): {e}")
            if hasattr(e, 'response') and e.response is not None:
                self.logger.error(f"[RulesManagerMini] Response status: {e.response.status_code}, body: {e.response.text}")
        except Exception as e:
            self.logger.error(f"[RulesManagerMini] Hub ELO sync failed (Exception): {e}", exc_info=True)
    
    def _sync_synergy_to_hub(self, mini_a: str, mini_b: str, synergy_value: float):
        """
        Hub APIに相性スコアを同期
        
        Parameters
        ----------
        mini_a : str
            Mini ID 1
        mini_b : str
            Mini ID 2
        synergy_value : float
            相性スコア値
        """
        # 診断用: hub_api_urlの状態を確認
        self.logger.info(f"[RulesManagerMini] _sync_synergy_to_hub called: mini_a={mini_a}, mini_b={mini_b}, synergy_value={synergy_value}, hub_api_url={self.hub_api_url}")
        
        if not self.hub_api_url:
            self.logger.warning(f"[RulesManagerMini] Hub API URL not set, skipping Synergy sync for {mini_a}<->{mini_b}")
            return
        
        try:
            url = f"{self.hub_api_url}/api/minis/synergy/update"
            data = {"mini_a": mini_a, "mini_b": mini_b, "synergy": synergy_value}
            self.logger.info(f"[RulesManagerMini] Syncing Synergy to Hub: {url} with data {data}")
            # タイムアウトを10秒に延長（ネットワーク遅延やHub APIの処理時間を考慮）
            response = requests.put(url, json=data, timeout=10)
            self.logger.info(f"[RulesManagerMini] Hub response status: {response.status_code}")
            response.raise_for_status()
            result = response.json()
            self.logger.info(f"[RulesManagerMini] Hub Synergy updated successfully: {result}")
        except requests.exceptions.ConnectionError as e:
            self.logger.error(f"[RulesManagerMini] Hub Synergy sync failed (ConnectionError): {e}")
            self.logger.error(f"[RulesManagerMini] Failed to connect to {url}. Is Hub API running?")
        except requests.exceptions.Timeout as e:
            self.logger.error(f"[RulesManagerMini] Hub Synergy sync failed (Timeout): {e}")
            self.logger.error(f"[RulesManagerMini] Request to {url} timed out after 3 seconds")
        except requests.exceptions.RequestException as e:
            self.logger.error(f"[RulesManagerMini] Hub Synergy sync failed (RequestException): {e}")
            if hasattr(e, 'response') and e.response is not None:
                self.logger.error(f"[RulesManagerMini] Response status: {e.response.status_code}, body: {e.response.text}")
        except Exception as e:
            self.logger.error(f"[RulesManagerMini] Hub Synergy sync failed (Exception): {e}", exc_info=True)


def main():
    """ルール管理Miniの起動"""
    rules_manager = RulesManagerMini()
    rules_manager.run()


if __name__ == "__main__":
    main()

