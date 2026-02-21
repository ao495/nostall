"""
eviction.py

Mini 淘汰ルール（自然選択の完全自動化）
3層の淘汰システム：
- レイヤー1：Soft-Kill（重みゼロ化）
- レイヤー2：Hard-Kill（Mini を止める）
- レイヤー3：Delete & Respawn（完全淘汰＋突然変異）

安全スイッチ対応：設定ファイルで淘汰ルールを制御可能
"""
import sys
import json
from pathlib import Path
from typing import Dict, List, Tuple, Any, Optional
from collections import defaultdict

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[4]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from .mini_autotuner import load_metrics, METRICS_FILE

# デフォルト設定
DEFAULT_CONFIG = {
    "eviction_enabled": True,
    "soft_kill_only": False,
    "allow_respawn": True,
    "score": {
        "soft_kill": 0.1,
        "hard_kill": -0.2
    },
    "fail_rate": 0.40,
    "latency_ms": 1000,
    "consecutive_failures": {
        "soft_kill": 3,
        "hard_kill": 5,
        "error_chain": 10
    },
    "respawn_threshold": 3
}

CONFIG_FILE = BASE / "no_stall_ai" / "no_stall" / "config" / "autotuner_config.json"


def load_autotuner_config(config_path: Optional[Path] = None) -> Dict[str, Any]:
    """
    AutoTuner設定ファイルを読み込む
    
    Parameters
    ----------
    config_path : Optional[Path]
        設定ファイルのパス（Noneの場合はデフォルト）
    
    Returns
    -------
    Dict[str, Any]
        設定辞書（デフォルト設定とマージ）
    """
    if config_path is None:
        config_path = CONFIG_FILE
    
    config = DEFAULT_CONFIG.copy()
    
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                user_config = json.load(f)
            # デフォルト設定を上書き
            config.update(user_config)
            # ネストされた辞書もマージ
            if "score" in user_config:
                config["score"].update(user_config["score"])
            if "consecutive_failures" in user_config:
                config["consecutive_failures"].update(user_config["consecutive_failures"])
        except Exception as e:
            print(f"[WARNING] Failed to load autotuner config: {e}, using defaults")
    
    return config


class EvictionTracker:
    """淘汰状態を追跡するクラス"""
    
    def __init__(self):
        self.score_history: Dict[str, List[float]] = defaultdict(list)
        self.error_history: Dict[str, List[str]] = defaultdict(list)
        self.eviction_count: Dict[str, int] = defaultdict(int)
    
    def record_score(self, mini_id: str, score: float):
        """スコアを記録"""
        self.score_history[mini_id].append(score)
        # 最新10回分のみ保持
        if len(self.score_history[mini_id]) > 10:
            self.score_history[mini_id] = self.score_history[mini_id][-10:]
    
    def record_error(self, mini_id: str, error_type: Optional[str]):
        """エラーを記録"""
        if error_type:
            self.error_history[mini_id].append(error_type)
            # 最新20回分のみ保持
            if len(self.error_history[mini_id]) > 20:
                self.error_history[mini_id] = self.error_history[mini_id][-20:]
    
    def get_recent_scores(self, mini_id: str, count: int = 3) -> List[float]:
        """最近のスコアを取得"""
        history = self.score_history.get(mini_id, [])
        return history[-count:] if len(history) >= count else []
    
    def increment_eviction(self, mini_id: str):
        """淘汰回数を増やす"""
        self.eviction_count[mini_id] += 1
    
    def get_eviction_count(self, mini_id: str) -> int:
        """淘汰回数を取得"""
        return self.eviction_count.get(mini_id, 0)


def check_soft_kill(
    mini_id: str,
    score: float,
    stats: Dict[str, Any],
    tracker: EvictionTracker,
    config: Dict[str, Any]
) -> bool:
    """
    レイヤー1：Soft-Kill（重みゼロ化）の条件をチェック
    
    条件（設定ファイルから読み込み）：
    - score < soft_kill_threshold が N回連続
    - fail_rate > fail_rate_threshold
    - avg_latency > latency_ms
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    score : float
        現在のスコア
    stats : Dict[str, Any]
        統計情報
    tracker : EvictionTracker
        淘汰状態追跡オブジェクト
    config : Dict[str, Any]
        設定ファイルの内容
    
    Returns
    -------
    bool
        淘汰すべき場合True
    """
    score_threshold = config["score"]["soft_kill"]
    consecutive_count = config["consecutive_failures"]["soft_kill"]
    fail_rate_threshold = config["fail_rate"]
    latency_threshold = config["latency_ms"]
    
    # 条件1: score < threshold が N回連続
    recent_scores = tracker.get_recent_scores(mini_id, count=consecutive_count)
    if len(recent_scores) == consecutive_count and all(s < score_threshold for s in recent_scores):
        return True
    
    # 条件2: fail_rate > threshold
    succ = stats.get("succ", 0)
    fail = stats.get("fail", 0)
    total = succ + fail
    if total > 0:
        fail_rate = fail / total
        if fail_rate > fail_rate_threshold:
            return True
    
    # 条件3: avg_latency > threshold
    latencies = stats.get("lat", [])
    if latencies:
        avg_latency = sum(latencies) / len(latencies)
        if avg_latency > latency_threshold:
            return True
    
    return False


def check_hard_kill(
    mini_id: str,
    score: float,
    stats: Dict[str, Any],
    tracker: EvictionTracker,
    metrics: List[Dict[str, Any]],
    config: Dict[str, Any]
) -> bool:
    """
    レイヤー2：Hard-Kill（Mini を止める）の条件をチェック
    
    条件（設定ファイルから読み込み）：
    - score < hard_kill_threshold が N回連続
    - error_type が連続M回
    - 異常パターン（Clarifyなのに commit_mini_id に回されているなど）
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    score : float
        現在のスコア
    stats : Dict[str, Any]
        統計情報
    tracker : EvictionTracker
        淘汰状態追跡オブジェクト
    metrics : List[Dict[str, Any]]
        メトリクスデータ
    config : Dict[str, Any]
        設定ファイルの内容
    
    Returns
    -------
    bool
        淘汰すべき場合True
    """
    score_threshold = config["score"]["hard_kill"]
    consecutive_count = config["consecutive_failures"]["hard_kill"]
    error_chain_count = config["consecutive_failures"]["error_chain"]
    
    # 条件1: score < threshold が N回連続
    recent_scores = tracker.get_recent_scores(mini_id, count=consecutive_count)
    if len(recent_scores) == consecutive_count and all(s < score_threshold for s in recent_scores):
        return True
    
    # 条件2: error_type が連続M回
    error_history = tracker.error_history.get(mini_id, [])
    if len(error_history) >= error_chain_count:
        recent_errors = error_history[-error_chain_count:]
        if all(e is not None for e in recent_errors):
            return True
    
    # 条件3: 異常パターンの検出
    # Clarify Mini なのに commit_mini_id に使われている、など
    mini_metrics = [m for m in metrics if m.get("clarify_mini_id") == mini_id or m.get("commit_mini_id") == mini_id]
    if len(mini_metrics) > 0:
        # 異常パターンの検出ロジック（必要に応じて拡張）
        pass
    
    return False


def check_delete_respawn(
    mini_id: str,
    tracker: EvictionTracker,
    config: Dict[str, Any]
) -> bool:
    """
    レイヤー3：Delete & Respawn（完全淘汰＋突然変異）の条件をチェック
    
    条件（設定ファイルから読み込み）：
    - Hard-Kill された Mini が N回
    
    Parameters
    ----------
    mini_id : str
        Mini ID
    tracker : EvictionTracker
        淘汰状態追跡オブジェクト
    config : Dict[str, Any]
        設定ファイルの内容
    
    Returns
    -------
    bool
        完全淘汰すべき場合True
    """
    if not config.get("allow_respawn", True):
        return False
    
    respawn_threshold = config.get("respawn_threshold", 3)
    eviction_count = tracker.get_eviction_count(mini_id)
    return eviction_count >= respawn_threshold


def evaluate_evictions(
    role_scores: Dict[str, Dict[str, float]],
    role_stats: Dict[str, Dict[str, Dict[str, Any]]],
    metrics: List[Dict[str, Any]],
    tracker: EvictionTracker,
    config: Optional[Dict[str, Any]] = None
) -> Tuple[Dict[str, str], Dict[str, float]]:
    """
    淘汰を評価し、必要なアクションを返す（ロール別対応）
    
    Parameters
    ----------
    role_scores : Dict[str, Dict[str, float]]
        ロール別のスコア辞書
        {"clarify": {mini_id: score}, "commit": {mini_id: score}, ...}
    role_stats : Dict[str, Dict[str, Dict[str, Any]]]
        ロール別の統計情報
        {"clarify": {mini_id: stats}, "commit": {mini_id: stats}, ...}
    metrics : List[Dict[str, Any]]
        メトリクスデータ
    tracker : EvictionTracker
        淘汰状態追跡オブジェクト
    config : Optional[Dict[str, Any]]
        設定ファイルの内容（Noneの場合はデフォルト設定を使用）
    
    Returns
    -------
    Tuple[Dict[str, str], Dict[str, float]]
        (淘汰アクション辞書, 更新後のweight辞書)
        - 淘汰アクション: "soft_kill", "hard_kill", "delete_respawn", "none"
        - weight辞書: mini_id -> weight
    """
    if config is None:
        config = load_autotuner_config()
    
    # 淘汰が無効化されている場合は何もしない
    if not config.get("eviction_enabled", True):
        return {}, {}
    
    eviction_actions: Dict[str, str] = {}
    updated_weights: Dict[str, float] = {}
    
    # メトリクスからエラー情報を記録
    for m in metrics:
        error_type = m.get("error_type")
        clarify_id = m.get("clarify_mini_id")
        commit_id = m.get("commit_mini_id")
        role_id = m.get("role_mini_id")
        
        if clarify_id:
            tracker.record_error(clarify_id, error_type)
        if commit_id:
            tracker.record_error(commit_id, error_type)
        if role_id:
            tracker.record_error(role_id, error_type)
    
    # Soft-Killのみモードの場合はHard-KillとDelete&Respawnを無効化
    soft_kill_only = config.get("soft_kill_only", False)
    
    # ロール別に評価
    for role, scores in role_scores.items():
        stats_dict = role_stats.get(role, {})
        
        for mini_id, score in scores.items():
            stats = stats_dict.get(mini_id, {})
            tracker.record_score(mini_id, score)
            
            # レイヤー3チェック（最優先、soft_kill_onlyの場合はスキップ）
            if not soft_kill_only and check_delete_respawn(mini_id, tracker, config):
                eviction_actions[mini_id] = "delete_respawn"
                updated_weights[mini_id] = 0.0
                continue
            
            # レイヤー2チェック（soft_kill_onlyの場合はスキップ）
            if not soft_kill_only and check_hard_kill(mini_id, score, stats, tracker, metrics, config):
                eviction_actions[mini_id] = "hard_kill"
                updated_weights[mini_id] = 0.0
                tracker.increment_eviction(mini_id)
                continue
            
            # レイヤー1チェック
            if check_soft_kill(mini_id, score, stats, tracker, config):
                eviction_actions[mini_id] = "soft_kill"
                updated_weights[mini_id] = 0.0
            else:
                eviction_actions[mini_id] = "none"
                # weight は正規化時に設定される
    
    return eviction_actions, updated_weights

