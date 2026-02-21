"""
mini_evolution.py
Mini Evolution Manager - 世代管理・進化・フィットネス評価

STEP4-A: Mini世代管理・進化
"""

import json
import sqlite3
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Dict, Any, List, Optional
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[2]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

# =====================
# Future Growth Integration
# =====================
# prediction.jsonのパス
PREDICTION_PATH = BASE / "no_stall_ai" / "no_stall" / "output" / "evo_report" / "prediction.json"
MINIS_DIR = BASE / "no_stall_ai" / "no_stall" / "minis"

# 進化スコア計算のパラメータ
FUTURE_WEIGHT = 0.5   # 未来の伸びしろの効き具合
DRIFT_PENALTY_MAX = 0.7  # drift=1.0 で 30% まで落とすイメージ
DEFAULT_MINI_DECISION_TRACE_PATH = Path("no_stall/scheduler/mini_decision_trace.jsonl")


def _load_kernel_reward_mix() -> Dict[str, float]:
    """Load kernel reward mix for Darwin-side soft fitness shaping."""
    try:
        from no_stall_ai.no_stall.map_kernel.map_kernel_state_manager import load_state

        state = load_state()
        mix = ((state or {}).get("xp_field", {}) or {}).get("reward_detail_mix", {})
        if not isinstance(mix, dict):
            return {}
        out: Dict[str, float] = {}
        for k, v in mix.items():
            if isinstance(v, (int, float)):
                out[str(k)] = float(v)
        return out
    except Exception:
        return {}


def _load_kernel_law_bias() -> Dict[str, float]:
    """Load kernel law-bias map from the latest recommendation."""
    try:
        from no_stall_ai.no_stall.map_kernel.map_kernel_recommender import get_latest_recommendation

        rec = get_latest_recommendation() or {}
        lb = rec.get("law_bias", {}) if isinstance(rec, dict) else {}
        if not isinstance(lb, dict):
            return {}
        out: Dict[str, float] = {}
        for k, v in lb.items():
            if isinstance(v, (int, float)):
                out[str(k)] = float(v)
        return out
    except Exception:
        return {}


def _load_zero_api_metrics() -> Dict[str, float]:
    """Load Zero-API comparison metrics from kernel state."""
    try:
        from no_stall_ai.no_stall.map_kernel.map_kernel_state_manager import load_state

        state = load_state()
        xp = ((state or {}).get("xp_field", {}) or {})
        zs = (xp.get("zero_api_stats", {}) or {}) if isinstance(xp, dict) else {}
        if not isinstance(zs, dict):
            return {}
        return {
            "match_rate": max(0.0, min(1.0, float(zs.get("match_rate", 0.0)))),
            # Optional metric: if present in future schemas, use it directly.
            "structural_cosine": max(0.0, min(1.0, float(zs.get("structural_cosine", 0.0)))),
        }
    except Exception:
        return {}


def _load_kernel_metrics() -> Dict[str, float]:
    """Load kernel-side stability metrics for stabilizer role mapping."""
    try:
        from no_stall_ai.no_stall.map_kernel.map_kernel_state_manager import load_state

        state = load_state()
        xp = ((state or {}).get("xp_field", {}) or {})
        cycle = (xp.get("cycle_stats", {}) or {}) if isinstance(xp, dict) else {}
        avg_drift = max(0.0, min(1.0, float(cycle.get("avg_drift", 0.0))))
        # stability_score: high when drift is low.
        stability_score = 1.0 - avg_drift
        return {
            "stability_score": max(0.0, min(1.0, stability_score)),
            "drift": avg_drift,
        }
    except Exception:
        return {}


def _load_scheduler_mini_policy() -> Dict[str, Any]:
    """Load Scheduler OS weights/context for v1.8 mini policy inheritance."""
    try:
        from no_stall_ai.no_stall.scheduler.mini_policy_bridge import load_mini_policy_snapshot

        payload = load_mini_policy_snapshot() or {}
        return payload if isinstance(payload, dict) else {}
    except Exception:
        return {}


def _compute_scheduler_policy_bonus(
    scheduler_policy: Dict[str, Any],
    *,
    drift_rate: float,
    match_rate: float,
    role_ratio_diff: float,
    revision_recent: float,
    failure_recent: float,
) -> Dict[str, Any]:
    """Compute a bounded mini-priority bonus from scheduler-inherited policy.

    Returns:
      {
        "policy_score": float,      # raw score
        "bonus": float,             # bounded additive bonus [-0.1, 0.1]
        "features": {...},          # normalized features
        "weights": {...},           # scheduler weights
      }
    """
    if not isinstance(scheduler_policy, dict):
        return {"policy_score": 0.0, "bonus": 0.0, "features": {}, "weights": {}}

    weights = scheduler_policy.get("scheduler_weights", {})
    if not isinstance(weights, dict) or not weights:
        return {"policy_score": 0.0, "bonus": 0.0, "features": {}, "weights": {}}

    def _w(name: str) -> float:
        return max(0.0, min(1.0, float(weights.get(name, 0.0))))

    # Normalize into [0, 1], then convert to stable preference.
    f_drift = max(0.0, min(1.0, float(drift_rate)))  # lower is better
    f_match = max(0.0, min(1.0, float(match_rate)))  # higher is better
    f_role = max(0.0, min(1.0, float(role_ratio_diff)))  # lower is better
    f_revision = max(0.0, min(1.0, float(revision_recent) / 3.0))  # lower is better
    f_failure = max(0.0, min(1.0, float(failure_recent)))  # lower is better

    policy_score = (
        _w("drift_variance") * (1.0 - f_drift)
        + _w("match_rate") * f_match
        + _w("role_ratio_diff") * (1.0 - f_role)
        + _w("revision_recent") * (1.0 - f_revision)
        + _w("failure_count_recent") * (1.0 - f_failure)
    )
    # Center around 0.5 and keep impact small for backward compatibility.
    bonus = (policy_score - 0.5) * 0.10
    bonus = max(-0.1, min(0.1, bonus))

    return {
        "policy_score": policy_score,
        "bonus": bonus,
        "features": {
            "drift_rate": f_drift,
            "match_rate": f_match,
            "role_ratio_diff": f_role,
            "revision_recent": f_revision,
            "failure_recent": f_failure,
        },
        "weights": {k: float(v) for k, v in weights.items() if isinstance(v, (int, float))},
    }


def _compute_kernel_fitness_term(reward_mix: Dict[str, float]) -> float:
    """Small additive term to keep backward compatibility while adding kernel guidance."""
    if not isinstance(reward_mix, dict):
        return 0.0
    return (
        float(reward_mix.get("success", 0.0)) * 0.05
        + float(reward_mix.get("goal_progress", 0.0)) * 0.03
        + float(reward_mix.get("runtime_eff", 0.0)) * 0.04
        - float(reward_mix.get("drift_penalty", 0.0)) * 0.05
    )


def _compute_kernel_selector_term(law_bias: Dict[str, float], mini_stats: Dict[str, float]) -> float:
    """Small selector-side adjustment term based on kernel law bias."""
    if not isinstance(law_bias, dict):
        return 0.0
    consistency = float(law_bias.get("consistency_law", 0.0))
    drift_corr = float(law_bias.get("drift_correction_law", 0.0))
    cost_eff = float(law_bias.get("cost_efficiency_law", 0.0))
    mode_sel = float(law_bias.get("mode_selection_law", 0.0))

    stability_variance = max(0.0, min(1.0, float(mini_stats.get("stability_variance", 0.0))))
    drift = max(0.0, min(1.0, float(mini_stats.get("drift", 0.0))))
    runtime_norm = max(0.0, min(1.0, float(mini_stats.get("runtime_norm", 0.0))))
    primary_mode = str(mini_stats.get("primary_mode", ""))

    term = 0.0
    term += consistency * (1.0 - stability_variance)
    term += drift_corr * (1.0 - drift)
    term += cost_eff * (-runtime_norm)
    if primary_mode == "stabilize":
        term += mode_sel * 0.5

    # Keep MVP impact very small and bounded for backward compatibility.
    term *= 0.05
    if term > 0.1:
        return 0.1
    if term < -0.1:
        return -0.1
    return term


def _role_diversity_bonus(mini_profiles: Dict[str, Dict[str, Any]]) -> float:
    roles = []
    for profile in (mini_profiles or {}).values():
        if not isinstance(profile, dict):
            continue
        role = profile.get("specialization_role") or profile.get("role")
        if role is None:
            continue
        roles.append(str(role))
    unique = len(set(roles))
    if unique >= 3:
        return 0.01
    if unique == 2:
        return 0.005
    return 0.0


def _compute_role_mapping_bonus(
    role: str,
    *,
    zero_api_metrics: Dict[str, float],
    kernel_metrics: Dict[str, float],
) -> Dict[str, float]:
    """B2-MVP role mapping bonus for evaluator/stabilizer."""
    r = str(role or "").strip().lower()
    out = {"evaluator_bonus": 0.0, "stabilizer_bonus": 0.0}
    if r == "evaluator":
        out["evaluator_bonus"] = (
            max(0.0, min(1.0, float(zero_api_metrics.get("match_rate", 0.0)))) * 0.10
            + max(0.0, min(1.0, float(zero_api_metrics.get("structural_cosine", 0.0)))) * 0.05
        )
    elif r == "stabilizer":
        st = max(0.0, min(1.0, float(kernel_metrics.get("stability_score", 0.0))))
        dr = max(0.0, min(1.0, float(kernel_metrics.get("drift", 0.0))))
        out["stabilizer_bonus"] = st * 0.08 + (1.0 - dr) * 0.05
    return out


def load_future_scores(pred_path: Path = PREDICTION_PATH) -> Dict[str, float]:
    """
    predictor が出した prediction.json から
    mini_id → future_growth_score を引き出す。
    
    Parameters
    ----------
    pred_path : Path
        prediction.jsonのパス
        
    Returns
    -------
    Dict[str, float]
        mini_id -> future_growth_score のマップ
    """
    if not pred_path.exists():
        return {}
    
    try:
        with pred_path.open("r", encoding="utf-8") as f:
            data = json.load(f)
    except Exception as e:
        print(f"[MiniEvolution] Failed to load prediction.json: {e}")
        return {}
    
    # 想定スキーマ:
    # {
    #   "per_mini": {
    #       "mini_commit_001": {"future_growth_score": 0.21, ...},
    #       "mini_clarify_001": {"future_growth_score": 0.15, ...}
    #   },
    #   "summary": {...}
    # }
    per_mini = data.get("per_mini", {})
    result: Dict[str, float] = {}
    
    for mini_id, info in per_mini.items():
        score = info.get("future_growth_score")
        if isinstance(score, (int, float)):
            # 0.0〜1.0 にクリップ
            result[mini_id] = max(0.0, min(1.0, float(score)))
    
    return result


def update_future_in_profiles(future_scores: Dict[str, float]) -> None:
    """
    各 mini の profile.json に future_growth_score を反映する。
    
    Parameters
    ----------
    future_scores : Dict[str, float]
        mini_id -> future_growth_score のマップ
    """
    for mini_id, score in future_scores.items():
        profile_dir = MINIS_DIR / mini_id
        profile_path = profile_dir / "profile.json"
        
        if not profile_path.exists():
            continue
        
        try:
            with profile_path.open("r", encoding="utf-8") as f:
                profile = json.load(f)
        except Exception as e:
            print(f"[MiniEvolution] Failed to read {profile_path}: {e}")
            continue
        
        # fitnessオブジェクトを初期化
        if "fitness" not in profile:
            profile["fitness"] = {}
        
        fitness = profile["fitness"]
        fitness["future_growth_score"] = score
        
        # profile.jsonを保存
        try:
            with profile_path.open("w", encoding="utf-8") as f:
                json.dump(profile, f, ensure_ascii=False, indent=2)
        except Exception as e:
            print(f"[MiniEvolution] Failed to write {profile_path}: {e}")
            continue


def compute_evo_score(
    base_fitness: float,
    drift_rate: float,
    future_growth_score: float
) -> float:
    """
    進化用スコアを計算（未来スコア込み）
    
    Parameters
    ----------
    base_fitness : float
        実績ベースの強さ
    drift_rate : float
        世界線からのズレ (0〜1)
    future_growth_score : float
        未来伸び率 (0〜1)
        
    Returns
    -------
    float
        進化スコア
    """
    # ドリフトによる減衰（例：0〜0.7 の範囲で減点）
    drift_penalty = DRIFT_PENALTY_MAX * drift_rate
    drift_factor = max(0.0, 1.0 - drift_penalty)
    
    # 未来ブースト（例：future=1.0 で +50%）
    future_boost = 1.0 + FUTURE_WEIGHT * future_growth_score
    
    return base_fitness * drift_factor * future_boost


class MiniStatsUpdater:
    """
    Logger DBからMiniの統計情報を集計して、profile.jsonのfitnessを更新
    """
    
    def __init__(self, logger_db_path: Optional[Path] = None, minis_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        logger_db_path : Optional[Path]
            Logger DBのパス（Noneの場合は自動検出）
        minis_dir : Optional[Path]
            minis/ディレクトリのパス（Noneの場合は自動検出）
        """
        if logger_db_path is None:
            logger_db_path = BASE / "no_stall_ai" / "data" / "logger.db"
        self.logger_db_path = logger_db_path
        
        if minis_dir is None:
            minis_dir = BASE / "no_stall_ai" / "no_stall" / "minis"
        self.minis_dir = minis_dir
    
    def collect_stats(self, days: int = 7) -> Dict[str, Dict[str, Any]]:
        """
        Logger DBからMiniの統計情報を集計
        
        Parameters
        ----------
        days : int
            集計対象の日数（デフォルト: 7日）
        
        Returns
        -------
        Dict[str, Dict[str, Any]]
            mini_id -> 統計情報のマップ
            {
                "usage_count": int,
                "success_count": int,
                "error_count": int,
                "success_rate": float,
                "avg_latency_ms": float
            }
        """
        stats: Dict[str, Dict[str, Any]] = {}
        
        if not self.logger_db_path.exists():
            return stats
        
        try:
            conn = sqlite3.connect(self.logger_db_path)
            conn.row_factory = sqlite3.Row
            
            # 期間の開始時刻
            start_time = (datetime.now(timezone.utc) - timedelta(days=days)).isoformat()
            
            # eventsテーブルからMini関連のイベントを取得
            cur = conn.cursor()
            cur.execute(
                """
                SELECT
                    source,
                    event_type,
                    payload_json,
                    ts_utc
                FROM events
                WHERE ts_utc >= ?
                AND (
                    event_type LIKE '%mini%'
                    OR source LIKE 'mini_%'
                    OR category = 'mini'
                )
                ORDER BY ts_utc ASC
                """,
                (start_time,)
            )
            
            rows = cur.fetchall()
            
            for row in rows:
                try:
                    source = row["source"] or ""
                    event_type = row["event_type"] or ""
                    payload_raw = row["payload_json"]
                    
                    # payloadをパース
                    if isinstance(payload_raw, str):
                        import json as json_lib
                        payload = json_lib.loads(payload_raw)
                    else:
                        payload = payload_raw or {}
                    
                    # mini_idを取得（sourceまたはpayloadから）
                    mini_id = None
                    if source.startswith("mini_"):
                        mini_id = source
                    elif "mini_id" in payload:
                        mini_id = payload["mini_id"]
                    elif "mini_name" in payload:
                        mini_id = payload["mini_name"]
                    
                    if not mini_id:
                        continue
                    
                    # 統計情報を初期化
                    if mini_id not in stats:
                        stats[mini_id] = {
                            "usage_count": 0,
                            "success_count": 0,
                            "error_count": 0,
                            "latency_sum": 0.0,
                            "latency_count": 0
                        }
                    
                    mini_stat = stats[mini_id]
                    
                    # イベントタイプに応じてカウント
                    if "error" in event_type.lower() or "failed" in event_type.lower():
                        mini_stat["error_count"] += 1
                    elif "success" in event_type.lower() or "ok" in event_type.lower():
                        mini_stat["success_count"] += 1
                    
                    # 使用回数をカウント（mini_usageイベントなど）
                    if "mini_usage" in event_type or "mini" in event_type.lower():
                        mini_stat["usage_count"] += 1
                    
                    # レイテンシを集計
                    if "latency_ms" in payload:
                        try:
                            latency = float(payload["latency_ms"])
                            mini_stat["latency_sum"] += latency
                            mini_stat["latency_count"] += 1
                        except (ValueError, TypeError):
                            pass
                
                except Exception as e:
                    continue  # 1件のエラーは無視して続行
            
            conn.close()
            
            # 統計情報を計算
            for mini_id, mini_stat in stats.items():
                usage_count = mini_stat["usage_count"]
                success_count = mini_stat["success_count"]
                error_count = mini_stat["error_count"]
                
                # 成功率を計算
                total_attempts = success_count + error_count
                if total_attempts > 0:
                    mini_stat["success_rate"] = success_count / total_attempts
                else:
                    mini_stat["success_rate"] = 0.0
                
                # 平均レイテンシを計算
                latency_count = mini_stat["latency_count"]
                if latency_count > 0:
                    mini_stat["avg_latency_ms"] = mini_stat["latency_sum"] / latency_count
                else:
                    mini_stat["avg_latency_ms"] = None
                
                # 不要なフィールドを削除
                del mini_stat["latency_sum"]
                del mini_stat["latency_count"]
            
        except Exception as e:
            print(f"[MiniStatsUpdater] Error collecting stats: {e}")
        
        return stats
    
    def update_profiles(self, mini_stats_dict: Dict[str, Dict[str, Any]]) -> int:
        """
        profile.jsonのfitnessを更新
        
        Parameters
        ----------
        mini_stats_dict : Dict[str, Dict[str, Any]]
            mini_id -> 統計情報のマップ
        
        Returns
        -------
        int
            更新したprofile.jsonの数
        """
        updated_count = 0
        
        if not self.minis_dir.exists():
            return updated_count
        
        for mini_dir in self.minis_dir.iterdir():
            if not mini_dir.is_dir():
                continue
            
            profile_path = mini_dir / "profile.json"
            if not profile_path.exists():
                continue
            
            try:
                # profile.jsonを読み込み
                with open(profile_path, "r", encoding="utf-8") as f:
                    profile = json.load(f)
                
                mini_id = profile.get("mini_id")
                if not mini_id or mini_id not in mini_stats_dict:
                    continue
                
                # fitnessを更新
                stats = mini_stats_dict[mini_id]
                if "fitness" not in profile:
                    profile["fitness"] = {}
                
                profile["fitness"].update({
                    "success_rate": stats.get("success_rate", 0.0),
                    "avg_latency_ms": stats.get("avg_latency_ms"),
                    "usage_count": stats.get("usage_count", 0),
                    "success_count": stats.get("success_count", 0),
                    "error_count": stats.get("error_count", 0),
                    "updated_at": datetime.now(timezone.utc).isoformat()
                })
                
                # profile.jsonを保存
                with open(profile_path, "w", encoding="utf-8") as f:
                    json.dump(profile, f, ensure_ascii=False, indent=2)
                
                updated_count += 1
                
            except Exception as e:
                print(f"[MiniStatsUpdater] Failed to update {profile_path}: {e}")
                continue
        
        return updated_count


class MiniEvolutionManager:
    """
    Miniの進化評価・世代管理
    
    進化ルール:
    - Elite候補: usage_count >= 20 かつ success_rate >= 0.85
    - 淘汰候補: usage_count >= 10 かつ success_rate <= 0.4
    - 休眠候補: usage_count == 0 が一定期間続く
    """
    
    def __init__(self, minis_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        minis_dir : Optional[Path]
            minis/ディレクトリのパス
        """
        if minis_dir is None:
            minis_dir = BASE / "no_stall_ai" / "no_stall" / "minis"
        self.minis_dir = minis_dir
    
    def evaluate(self, mini_profile: Dict[str, Any], drift_rate: float = 0.0) -> str:
        """
        Miniの進化評価（未来スコア込み）
        
        Parameters
        ----------
        mini_profile : Dict[str, Any]
            Miniプロファイル
        drift_rate : float
            世界線からのズレ (0〜1、デフォルト: 0.0)
        
        Returns
        -------
        str
            評価結果: "elite" / "keep" / "replace" / "retire"
        """
        fitness = mini_profile.get("fitness", {})
        usage_count = fitness.get("usage_count", 0)
        success_rate = fitness.get("success_rate", 0.0)
        future_growth_score = fitness.get("future_growth_score", 0.0)
        status = mini_profile.get("status", "active")
        
        # 既にretiredまたはfailedの場合は評価しない
        if status in ("retired", "failed"):
            return "retired"
        
        # Elite候補: usage_count >= 20 かつ success_rate >= 0.85 かつ drift_rate <= 0.2 かつ future_score >= 0.15
        if (
            usage_count >= 20 and
            success_rate >= 0.85 and
            drift_rate <= 0.2 and
            future_growth_score >= 0.15
        ):
            return "elite"
        
        # 淘汰候補: usage_count >= 10 かつ (success_rate <= 0.4 または drift_rate >= 0.6 または future_score <= 0.05)
        if usage_count >= 10:
            if (
                success_rate <= 0.4 or
                drift_rate >= 0.6 or
                future_growth_score <= 0.05
            ):
                return "replace"
        
        # 休眠候補: usage_count == 0（一定期間続く場合はretire）
        if usage_count == 0:
            # 作成日時をチェック（30日以上未使用ならretire）
            created_at = mini_profile.get("generated_at") or mini_profile.get("created_at")
            if created_at:
                try:
                    created_dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
                    days_since_creation = (datetime.now(timezone.utc) - created_dt).days
                    if days_since_creation >= 30:
                        return "retire"
                except Exception:
                    pass
            return "keep"
        
        # その他は保持
        return "keep"
    
    def evaluate_minis(
        self,
        mini_profiles: Dict[str, Dict[str, Any]],
        drift_stats: Dict[str, float],
        future_scores: Dict[str, float]
    ) -> Dict[str, Dict[str, Any]]:
        """
        各 mini に対して evo_score / elite / retired フラグを付ける。
        
        Parameters
        ----------
        mini_profiles : Dict[str, Dict[str, Any]]
            mini_id -> profile のマップ
        drift_stats : Dict[str, float]
            mini_id -> drift_rate のマップ
        future_scores : Dict[str, float]
            mini_id -> future_growth_score のマップ
            
        Returns
        -------
        Dict[str, Dict[str, Any]]
            mini_id -> 評価結果のマップ
        """
        result: Dict[str, Dict[str, Any]] = {}
        kernel_reward_mix = _load_kernel_reward_mix()
        kernel_term = _compute_kernel_fitness_term(kernel_reward_mix)
        kernel_law_bias = _load_kernel_law_bias()
        zero_api_metrics = _load_zero_api_metrics()
        kernel_metrics = _load_kernel_metrics()
        scheduler_policy = _load_scheduler_mini_policy()
        scheduler_context = (
            scheduler_policy.get("context", {}) if isinstance(scheduler_policy.get("context"), dict) else {}
        )
        diversity_bonus = _role_diversity_bonus(mini_profiles)
        
        for mini_id, profile in mini_profiles.items():
            fitness = profile.get("fitness", {})
            base_fitness = float(fitness.get("success_rate", 0.0))  # success_rateをbase_fitnessとして使用
            drift_rate = float(drift_stats.get(mini_id, 0.0))
            future_score = float(future_scores.get(mini_id, fitness.get("future_growth_score", 0.0)))
            runtime_ms = fitness.get("avg_latency_ms")
            runtime_norm = 1.0 if runtime_ms is None else max(0.0, min(1.0, float(runtime_ms) / 1000.0))
            primary_mode = str(profile.get("strategy_mode") or profile.get("mode") or "")
            mini_stats = {
                "stability_variance": max(0.0, min(1.0, float(fitness.get("stability_variance", 0.0)))),
                "drift": max(0.0, min(1.0, drift_rate)),
                "runtime_norm": runtime_norm,
                "primary_mode": primary_mode,
            }
            
            # 進化スコアを計算
            evo_score = compute_evo_score(base_fitness, drift_rate, future_score) + kernel_term
            kernel_selector_term = _compute_kernel_selector_term(kernel_law_bias, mini_stats)
            role = str(profile.get("specialization_role") or profile.get("role") or "")
            b2_bonus = _compute_role_mapping_bonus(
                role,
                zero_api_metrics=zero_api_metrics,
                kernel_metrics=kernel_metrics,
            )
            scheduler_trace = _compute_scheduler_policy_bonus(
                scheduler_policy,
                drift_rate=drift_rate,
                match_rate=float(zero_api_metrics.get("match_rate", 0.0)),
                role_ratio_diff=float(scheduler_context.get("role_ratio_diff", 0.0)),
                revision_recent=float(scheduler_context.get("revision_recent", 0.0)),
                failure_recent=float(scheduler_context.get("failure_count_recent", 0.0)),
            )
            selector_score = (
                evo_score
                + kernel_selector_term
                + diversity_bonus
                + b2_bonus["evaluator_bonus"]
                + b2_bonus["stabilizer_bonus"]
                + float(scheduler_trace.get("bonus", 0.0))
            )
            
            # ステータス判定
            usage_count = int(fitness.get("usage_count", 0))
            elite = (
                usage_count >= 20 and
                selector_score >= 0.85 and
                drift_rate <= 0.2 and
                future_score >= 0.15
            )
            retire = (
                usage_count >= 10 and (
                    selector_score <= 0.4 or
                    drift_rate >= 0.6 or
                    future_score <= 0.05
                )
            )
            
            result[mini_id] = {
                "mini_id": mini_id,
                "role": role,
                "evo_score": evo_score,
                "elite": elite,
                "retire": retire,
                "drift_rate": drift_rate,
                "future_growth_score": future_score,
                "base_fitness": base_fitness,
                "kernel_term": kernel_term,
                "kernel_selector_term": kernel_selector_term,
                "diversity_bonus": diversity_bonus,
                "b2_evaluator_bonus": b2_bonus["evaluator_bonus"],
                "b2_stabilizer_bonus": b2_bonus["stabilizer_bonus"],
                "scheduler_policy_bonus": float(scheduler_trace.get("bonus", 0.0)),
                "scheduler_policy_score": float(scheduler_trace.get("policy_score", 0.0)),
                "scheduler_policy_trace": scheduler_trace,
                "selector_score": selector_score,
            }
        
        return result

    def _append_mini_decision_trace(
        self,
        eval_result: Dict[str, Dict[str, Any]],
        *,
        trace_jsonl: Optional[Path] = None,
        max_records: int = 2000,
    ) -> None:
        """
        Mini評価の意思決定トレースをJSONLへ追記する。
        """
        if not eval_result:
            return

        out = trace_jsonl or DEFAULT_MINI_DECISION_TRACE_PATH
        out.parent.mkdir(parents=True, exist_ok=True)

        now = datetime.now(timezone.utc)
        date_str = now.date().isoformat()
        ts = now.isoformat()

        new_rows: List[Dict[str, Any]] = []
        for mini_id, result in eval_result.items():
            if not isinstance(result, dict):
                continue
            scheduler_trace = result.get("scheduler_policy_trace", {})
            if not isinstance(scheduler_trace, dict):
                scheduler_trace = {}
            new_rows.append(
                {
                    "timestamp": ts,
                    "date": date_str,
                    "mini_id": str(result.get("mini_id", mini_id)),
                    "role": str(result.get("role", "")),
                    "elite": bool(result.get("elite", False)),
                    "retire": bool(result.get("retire", False)),
                    "evo_score": float(result.get("evo_score", 0.0)),
                    "selector_score": float(result.get("selector_score", 0.0)),
                    "scheduler_policy_score": float(result.get("scheduler_policy_score", 0.0)),
                    "scheduler_policy_bonus": float(result.get("scheduler_policy_bonus", 0.0)),
                    "scheduler_policy_trace": scheduler_trace,
                }
            )

        existing: List[str] = []
        if out.exists():
            try:
                existing = [line for line in out.read_text(encoding="utf-8").splitlines() if line.strip()]
            except OSError:
                existing = []
        existing.extend(json.dumps(row, ensure_ascii=False) for row in new_rows)
        if max_records > 0 and len(existing) > max_records:
            existing = existing[-max_records:]
        out.write_text("\n".join(existing) + ("\n" if existing else ""), encoding="utf-8")
    
    def get_elite_minis(self) -> List[Dict[str, Any]]:
        """
        Elite候補のMiniリストを取得
        
        Returns
        -------
        List[Dict[str, Any]]
            Elite候補のMiniプロファイルリスト
        """
        elites = []
        
        if not self.minis_dir.exists():
            return elites
        
        for mini_dir in self.minis_dir.iterdir():
            if not mini_dir.is_dir():
                continue
            
            profile_path = mini_dir / "profile.json"
            if not profile_path.exists():
                continue
            
            try:
                with open(profile_path, "r", encoding="utf-8") as f:
                    profile = json.load(f)
                
                if self.evaluate(profile) == "elite":
                    elites.append(profile)
                    
            except Exception:
                continue
        
        return elites
    
    def get_replace_candidates(self) -> List[Dict[str, Any]]:
        """
        淘汰候補のMiniリストを取得
        
        Returns
        -------
        List[Dict[str, Any]]
            淘汰候補のMiniプロファイルリスト
        """
        candidates = []
        
        if not self.minis_dir.exists():
            return candidates
        
        for mini_dir in self.minis_dir.iterdir():
            if not mini_dir.is_dir():
                continue
            
            profile_path = mini_dir / "profile.json"
            if not profile_path.exists():
                continue
            
            try:
                with open(profile_path, "r", encoding="utf-8") as f:
                    profile = json.load(f)
                
                if self.evaluate(profile) == "replace":
                    candidates.append(profile)
                    
            except Exception:
                continue
        
        return candidates
    
    def load_all_profiles(self) -> Dict[str, Dict[str, Any]]:
        """
        すべてのMiniプロファイルを読み込む
        
        Returns
        -------
        Dict[str, Dict[str, Any]]
            mini_id -> profile のマップ
        """
        profiles: Dict[str, Dict[str, Any]] = {}
        
        if not self.minis_dir.exists():
            return profiles
        
        for mini_dir in self.minis_dir.iterdir():
            if not mini_dir.is_dir():
                continue
            
            profile_path = mini_dir / "profile.json"
            if not profile_path.exists():
                continue
            
            try:
                with open(profile_path, "r", encoding="utf-8") as f:
                    profile = json.load(f)
                
                mini_id = profile.get("mini_id") or mini_dir.name
                profiles[mini_id] = profile
            except Exception:
                continue
        
        return profiles
    
    def collect_drift_stats(self) -> Dict[str, float]:
        """
        ドリフト統計を集計（簡易版：実装は後で拡張可能）
        
        Returns
        -------
        Dict[str, float]
            mini_id -> drift_rate のマップ
        """
        # TODO: 実際のdrift計算ロジックを実装
        # 現時点ではデフォルト値0.0を返す
        drift_stats: Dict[str, float] = {}
        
        profiles = self.load_all_profiles()
        for mini_id in profiles.keys():
            drift_stats[mini_id] = 0.0  # デフォルト値
        
        return drift_stats
    
    def apply_evolution_to_profiles(
        self,
        eval_result: Dict[str, Dict[str, Any]],
        *,
        trace_jsonl: Optional[Path] = None,
    ) -> None:
        """
        進化評価結果をprofile.jsonに反映
        
        Parameters
        ----------
        eval_result : Dict[str, Dict[str, Any]]
            mini_id -> 評価結果のマップ
        """
        for mini_id, result in eval_result.items():
            profile_dir = self.minis_dir / mini_id
            profile_path = profile_dir / "profile.json"
            
            if not profile_path.exists():
                continue
            
            try:
                with open(profile_path, "r", encoding="utf-8") as f:
                    profile = json.load(f)
                
                # fitnessに進化スコアを追加
                if "fitness" not in profile:
                    profile["fitness"] = {}
                
                fitness = profile["fitness"]
                fitness["evo_score"] = result["evo_score"]
                fitness["effective_fitness"] = result["evo_score"]  # effective_fitnessとしても保存
                
                # ステータスを更新
                if result["elite"]:
                    profile["status"] = "elite"
                elif result["retire"]:
                    profile["status"] = "retired"
                elif profile.get("status") not in ("active", "elite"):
                    profile["status"] = "active"
                
                # profile.jsonを保存
                with open(profile_path, "w", encoding="utf-8") as f:
                    json.dump(profile, f, ensure_ascii=False, indent=2)
            except Exception as e:
                print(f"[MiniEvolution] Failed to update {profile_path}: {e}")
                continue

        # v1.8-B: Mini Decision Trace を永続化（可視化用）
        try:
            self._append_mini_decision_trace(eval_result, trace_jsonl=trace_jsonl)
        except Exception as e:
            print(f"[MiniEvolution] Failed to append mini decision trace: {e}")


# ====== メイン処理 ======
def main():
    """
    未来予測を統合した進化処理のメイン関数
    """
    print("=" * 60)
    print("Mini Evolution Manager - Future-Integrated Evolution")
    print("=" * 60)
    
    # 1. 未来予測を読み込み
    print("\n[1] 未来予測を読み込み...")
    future_scores = load_future_scores()
    print(f"  読み込んだfuture_scores: {len(future_scores)}件")
    if future_scores:
        for mini_id, score in list(future_scores.items())[:3]:
            print(f"    {mini_id}: {score:.3f}")
    
    # 2. profile に future を書き込む
    print("\n[2] profile.jsonにfuture_growth_scoreを反映...")
    update_future_in_profiles(future_scores)
    print(f"  反映完了")
    
    # 3. 統計情報を集計
    print("\n[3] 統計情報を集計...")
    updater = MiniStatsUpdater()
    stats = updater.collect_stats(days=7)
    print(f"  集計されたMini数: {len(stats)}")
    
    # profile.jsonを更新
    updated_count = updater.update_profiles(stats)
    print(f"  更新したprofile.json数: {updated_count}")
    
    # 4. 既存ロジック：drift / fitness 集計
    print("\n[4] ドリフト統計を集計...")
    evolution_manager = MiniEvolutionManager()
    mini_profiles = evolution_manager.load_all_profiles()
    drift_stats = evolution_manager.collect_drift_stats()
    print(f"  読み込んだプロファイル数: {len(mini_profiles)}")
    print(f"  ドリフト統計数: {len(drift_stats)}")
    
    # 5. 進化評価（未来スコア込み）
    print("\n[5] 進化評価を実行（未来スコア込み）...")
    eval_result = evolution_manager.evaluate_minis(mini_profiles, drift_stats, future_scores)
    print(f"  評価完了: {len(eval_result)}件")
    
    # 評価結果のサマリー
    elite_count = sum(1 for r in eval_result.values() if r["elite"])
    retire_count = sum(1 for r in eval_result.values() if r["retire"])
    print(f"  Elite候補: {elite_count}件")
    print(f"  淘汰候補: {retire_count}件")
    
    # 上位3件を表示
    sorted_results = sorted(
        eval_result.items(),
        key=lambda x: x[1]["evo_score"],
        reverse=True
    )
    print("\n  上位3件（evo_score順）:")
    for mini_id, result in sorted_results[:3]:
        print(f"    {mini_id}: evo_score={result['evo_score']:.3f}, "
              f"future={result['future_growth_score']:.3f}, "
              f"elite={result['elite']}")
    
    # 6. elite / retired 反映 & profile 更新
    print("\n[6] 進化評価結果をprofile.jsonに反映...")
    evolution_manager.apply_evolution_to_profiles(eval_result)
    print(f"  反映完了")
    
    # 7. 既存の進化評価（後方互換性のため）
    print("\n[7] 既存の進化評価を実行...")
    elites = evolution_manager.get_elite_minis()
    replace_candidates = evolution_manager.get_replace_candidates()
    
    print(f"\nElite候補: {len(elites)}件")
    for elite in elites[:3]:
        fitness = elite.get('fitness', {})
        print(f"  - {elite.get('mini_id')} "
              f"(成功率: {fitness.get('success_rate', 0.0):.2%}, "
              f"future: {fitness.get('future_growth_score', 0.0):.3f})")
    
    print(f"\n淘汰候補: {len(replace_candidates)}件")
    for candidate in replace_candidates[:3]:
        fitness = candidate.get('fitness', {})
        print(f"  - {candidate.get('mini_id')} "
              f"(成功率: {fitness.get('success_rate', 0.0):.2%}, "
              f"future: {fitness.get('future_growth_score', 0.0):.3f})")
    
    print("\n" + "=" * 60)
    print("進化処理完了")
    print("=" * 60)


# ====== 単体テスト用エントリポイント ======
if __name__ == "__main__":
    main()
