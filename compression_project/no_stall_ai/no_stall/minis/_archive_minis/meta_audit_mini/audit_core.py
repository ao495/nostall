"""audit_core.py - ログ解析・スコア算出"""

import json
import statistics
import requests
import csv
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional

# ARC関連MiniのURL
EXECUTION_MINI_URL = "http://127.0.0.1:8409"
VERIFIER_MINI_URL = "http://127.0.0.1:8410"
REFLECT_MINI_URL = "http://127.0.0.1:8411"

# ログパス定義（相対パス）
BASE_PATH = Path(__file__).parent.parent.parent.parent.parent  # no_stall_aiまで

LOG_PATHS = {
    "nano": BASE_PATH / "no_stall" / "minis" / "nano_core" / "nano_log.jsonl",
    "micro": BASE_PATH / "no_stall" / "minis" / "micro_core" / "micro_log.jsonl",
    "guard": BASE_PATH / "no_stall" / "minis" / "guard_mini" / "guard_log.jsonl",
    "patch": BASE_PATH / "no_stall" / "minis" / "patch_mini" / "life_pack.json",
    "boot": BASE_PATH / "no_stall" / "minis" / "boot_flow_mini" / "boot_log.jsonl",
}

AUDIT_LOG = Path(__file__).parent / "meta_audit_log.jsonl"
RESILIENCE_LOG_PATH = BASE_PATH / "logs" / "resilience_timeline.csv"
CALIBRATION_PATH = Path(__file__).parent / "calibration_profile.json"
CALIBRATION_HISTORY_PATH = Path(__file__).parent / "calibration_history.jsonl"


def analyze_log(path: Path, key_field: str = "time") -> List[Dict[str, Any]]:
    """共通ログ解析"""
    if not path.exists():
        return []
    
    data = []
    try:
        content = path.read_text(encoding="utf-8")
        for line in content.splitlines():
            if line.strip():
                try:
                    data.append(json.loads(line))
                except Exception:
                    pass
    except Exception:
        pass
    
    return data


def analyze_nano_logs(logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """NanoCoreログの詳細分析"""
    if not logs:
        return {"status": "no_data"}
    
    # 異常検知統計
    failed_count = sum(1 for log in logs if not log.get("alive", True))
    latency_failures = sum(1 for log in logs if log.get("latency_ms", 0) == -1)
    
    # レイテンシー統計
    latencies = [log.get("latency_ms", 0) for log in logs if log.get("latency_ms", 0) > 0]
    avg_latency = round(statistics.mean(latencies), 2) if latencies else None
    
    # CPU統計
    cpu_values = [log.get("cpu", 0) for log in logs if log.get("cpu") is not None]
    avg_cpu = round(statistics.mean(cpu_values), 2) if cpu_values else None
    
    return {
        "total_entries": len(logs),
        "failed_count": failed_count,
        "latency_failures": latency_failures,
        "avg_latency_ms": avg_latency,
        "avg_cpu_percent": avg_cpu,
        "last_time": logs[-1].get("time") if logs else None
    }


def analyze_micro_logs(logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """MicroCoreログの詳細分析"""
    if not logs:
        return {"status": "no_data"}
    
    restart_count = sum(1 for log in logs if log.get("action") == "restart")
    repair_count = len(logs)
    
    # 時間間隔分析（無限ループ検知）
    if len(logs) > 1:
        times = []
        for log in logs:
            try:
                time_str = log.get("time", "")
                if time_str:
                    times.append(datetime.fromisoformat(time_str.replace("Z", "+00:00")))
            except Exception:
                pass
        
        if len(times) > 1:
            intervals = [(times[i+1] - times[i]).total_seconds() for i in range(len(times)-1)]
            avg_interval = round(statistics.mean(intervals), 2) if intervals else None
            min_interval = round(min(intervals), 2) if intervals else None
            
            # 短い間隔での連続修復は異常
            rapid_repairs = sum(1 for iv in intervals if iv < 5) if intervals else 0
        else:
            avg_interval = None
            min_interval = None
            rapid_repairs = 0
    else:
        avg_interval = None
        min_interval = None
        rapid_repairs = 0
    
    return {
        "total_entries": len(logs),
        "restart_count": restart_count,
        "repair_count": repair_count,
        "avg_interval_seconds": avg_interval,
        "min_interval_seconds": min_interval,
        "rapid_repairs": rapid_repairs,
        "last_time": logs[-1].get("time") if logs else None,
        "anomaly": rapid_repairs > 5  # 5回以上の短間隔修復は異常
    }


def analyze_guard_logs(logs: List[Dict[str, Any]]) -> Dict[str, Any]:
    """GuardMiniログの詳細分析"""
    if not logs:
        return {"status": "no_data"}
    
    blocked_count = sum(1 for log in logs if log.get("action") == "blocked")
    allowed_count = len(logs) - blocked_count
    
    # 検知カテゴリ統計
    category_counts = {}
    for log in logs:
        detections = log.get("detections", [])
        for cat in detections:
            category_counts[cat] = category_counts.get(cat, 0) + 1
    
    # 誤検知の可能性（ブロック率が高すぎる場合）
    block_rate = (blocked_count / len(logs) * 100) if logs else 0
    false_positive_risk = block_rate > 50  # 50%超は誤検知の可能性
    
    return {
        "total_entries": len(logs),
        "blocked_count": blocked_count,
        "allowed_count": allowed_count,
        "block_rate_percent": round(block_rate, 2),
        "category_counts": category_counts,
        "false_positive_risk": false_positive_risk,
        "last_time": logs[-1].get("time") if logs else None
    }


def analyze_patch_logs(patch_data: Any) -> Dict[str, Any]:
    """PatchMiniログの詳細分析"""
    if not patch_data or not isinstance(patch_data, list):
        return {"status": "no_data"}
    
    total_entries = len(patch_data)
    
    # 学習の偏り分析
    category_totals = {}
    for entry in patch_data:
        patterns = entry.get("patterns", {})
        for cat, count in patterns.items():
            category_totals[cat] = category_totals.get(cat, 0) + count
    
    most_common = max(category_totals.items(), key=lambda x: x[1]) if category_totals else None
    learning_bias = most_common[1] / sum(category_totals.values()) * 100 if most_common and category_totals else 0
    
    return {
        "total_entries": total_entries,
        "category_totals": category_totals,
        "most_common_category": most_common[0] if most_common else None,
        "learning_bias_percent": round(learning_bias, 2),
        "bias_risk": learning_bias > 70,  # 70%超は偏りすぎ
        "last_time": patch_data[-1].get("timestamp") if patch_data else None
    }


def compute_anomalies() -> Dict[str, Any]:
    """全Miniの異常統計を算出"""
    result = {}
    
    # NanoCore分析
    nano_logs = analyze_log(LOG_PATHS["nano"])
    result["nano"] = analyze_nano_logs(nano_logs)
    
    # MicroCore分析
    micro_logs = analyze_log(LOG_PATHS["micro"])
    result["micro"] = analyze_micro_logs(micro_logs)
    
    # GuardMini分析
    guard_logs = analyze_log(LOG_PATHS["guard"])
    result["guard"] = analyze_guard_logs(guard_logs)
    
    # PatchMini分析（JSON形式）
    patch_path = LOG_PATHS["patch"]
    if patch_path.exists():
        try:
            patch_data = json.loads(patch_path.read_text(encoding="utf-8"))
            result["patch"] = analyze_patch_logs(patch_data)
        except Exception:
            result["patch"] = {"status": "error"}
    else:
        result["patch"] = {"status": "no_data"}
    
    # BootFlowMini分析
    boot_logs = analyze_log(LOG_PATHS["boot"])
    result["boot"] = {
        "total_entries": len(boot_logs),
        "last_time": boot_logs[-1].get("time") if boot_logs else None
    }
    
    # 統合異常スコア
    anomaly_score = 0
    anomaly_flags = []
    
    if result.get("micro", {}).get("anomaly"):
        anomaly_score += 30
        anomaly_flags.append("micro_infinite_loop_risk")
    
    if result.get("guard", {}).get("false_positive_risk"):
        anomaly_score += 20
        anomaly_flags.append("guard_over_detection")
    
    if result.get("patch", {}).get("bias_risk"):
        anomaly_score += 20
        anomaly_flags.append("patch_learning_bias")
    
    if result.get("nano", {}).get("failed_count", 0) > 100:
        anomaly_score += 30
        anomaly_flags.append("nano_high_failure_rate")
    
    # ARC統計を取得
    arc_stats = compute_arc_statistics()
    
    # Self-Healing統計を取得
    self_healing_stats = compute_self_healing_stats()
    
    # Resilience Index計算（ARC + Self-Healing統合スコア）
    arc_score = arc_stats.get("health_score", 0)
    healing_score = self_healing_stats.get("self_healing_score", 0)
    resilience_index = round((arc_score * 0.6) + (healing_score * 0.4), 2)
    
    # Safety統計を取得
    safety_stats = compute_safety_statistics()
    
    # Speculative統計を取得
    speculative_stats = compute_speculative_statistics()
    
    # Adaptive統計を取得
    adaptive_stats = compute_adaptive_statistics()
    
    result["meta_analysis"] = {
        "anomaly_score": min(100, anomaly_score),
        "anomaly_flags": anomaly_flags,
        "overall_health": "healthy" if anomaly_score < 30 else "warning" if anomaly_score < 70 else "critical",
        "arc_stats": arc_stats.get("stats", {}),
        "arc_health_score": arc_score,
        "self_healing_stats": self_healing_stats,
        "self_healing_score": healing_score,
        "resilience_index": resilience_index,
        "safety_stats": safety_stats,
        "safety_score": safety_stats.get("safety_score", 0),
        "speculative_stats": speculative_stats,
        "adaptive_stats": adaptive_stats
    }
    
    result["timestamp"] = datetime.now().isoformat()
    
    # Resilience Timelineに記録
    log_resilience_timeline(arc_score, healing_score, resilience_index)
    
    return result


def compute_arc_statistics() -> Dict[str, Any]:
    """ARC（Auto Reasoning Cycle）統計を集計"""
    arc_stats = {
        "total_cycles": 0,
        "success_rate": 0.0,
        "avg_retries": 0.0,
        "avg_quality_score": 0.0,
        "engine_breakdown": {}
    }
    
    try:
        # ExecutionMini統計
        exec_stats = {}
        try:
            resp = requests.get(f"{EXECUTION_MINI_URL}/statistics", timeout=5)
            if resp.status_code == 200:
                exec_data = resp.json()
                exec_stats = exec_data.get("statistics", {})
        except Exception:
            pass
        
        # VerifierMini統計
        verifier_stats = {}
        try:
            resp = requests.get(f"{VERIFIER_MINI_URL}/statistics", timeout=5)
            if resp.status_code == 200:
                verifier_data = resp.json()
                verifier_stats = verifier_data.get("statistics", {})
        except Exception:
            pass
        
        # ReflectMini統計
        reflect_stats = {}
        try:
            resp = requests.get(f"{REFLECT_MINI_URL}/statistics", timeout=5)
            if resp.status_code == 200:
                reflect_data = resp.json()
                reflect_stats = reflect_data.get("statistics", {})
        except Exception:
            pass
        
        # ARC統計を集計
        total_cycles = reflect_stats.get("total_reflections", 0)
        success_count = reflect_stats.get("success_count", 0)
        success_rate = (success_count / total_cycles * 100) if total_cycles > 0 else 0
        avg_retries = reflect_stats.get("avg_attempts", 0)
        avg_quality_score = reflect_stats.get("avg_best_score", 0)
        
        # エンジン別内訳
        engine_breakdown = {}
        engine_counts = reflect_stats.get("engine_counts", {})
        for engine, count in engine_counts.items():
            engine_breakdown[engine] = {
                "count": count,
                "percentage": round(count / total_cycles * 100, 2) if total_cycles > 0 else 0
            }
        
        arc_stats = {
            "total_cycles": total_cycles,
            "success_rate": round(success_rate, 2),
            "avg_retries": round(avg_retries, 2),
            "avg_quality_score": round(avg_quality_score, 2),
            "engine_breakdown": engine_breakdown,
            "execution_stats": {
                "total_executions": exec_stats.get("total_executions", 0),
                "success_rate": exec_stats.get("success_rate", 0)
            },
            "verification_stats": {
                "total_verifications": verifier_stats.get("total_verifications", 0),
                "pass_rate": verifier_stats.get("pass_rate", 0),
                "avg_quality_score": verifier_stats.get("avg_quality_score", 0)
            }
        }
        
        # ARCヘルススコア計算
        # success_rate * 50 + (1 - min(avg_retries - 1, 3) / 3) * 20 + (avg_quality_score / 100) * 30
        success_rate_score = (success_rate / 100) * 50
        
        # 平均リトライ数が少ないほど高得点（1回で成功が満点、4回以上で0点）
        retry_penalty = min(max(avg_retries - 1, 0), 3) / 3
        retry_score = (1 - retry_penalty) * 20
        
        # 平均品質スコア
        quality_score = (avg_quality_score / 100) * 30
        
        arc_health_score = round(success_rate_score + retry_score + quality_score, 2)
        
        return {
            "stats": arc_stats,
            "health_score": min(100, max(0, arc_health_score))
        }
    
    except Exception as e:
        return {
            "stats": arc_stats,
            "health_score": 0,
            "error": str(e)
        }


def record_audit(audit_data: Dict[str, Any]):
    """監査データを記録"""
    AUDIT_LOG.parent.mkdir(parents=True, exist_ok=True)
    with open(AUDIT_LOG, "a", encoding="utf-8") as f:
        f.write(json.dumps(audit_data, ensure_ascii=False) + "\n")


def compute_self_healing_stats(window: int = 500) -> Dict[str, Any]:
    """MicroCoreの修復ログから自己修復統計を算出"""
    REPAIR_LOG_PATH = BASE_PATH / "logs" / "micro_repair.jsonl"
    
    if not REPAIR_LOG_PATH.exists():
        return {
            "success_rate": 0.0,
            "avg_repair_time_sec": 0.0,
            "total_repairs": 0,
            "mini_breakdown": {},
            "self_healing_score": 0.0,
        }
    
    try:
        content = REPAIR_LOG_PATH.read_text(encoding="utf-8")
        lines = [line for line in content.splitlines() if line.strip()]
        recent_lines = lines[-window:]
        records = []
        
        for line in recent_lines:
            try:
                records.append(json.loads(line))
            except Exception:
                continue
        
        if not records:
            return {
                "success_rate": 0.0,
                "avg_repair_time_sec": 0.0,
                "total_repairs": 0,
                "mini_breakdown": {},
                "self_healing_score": 0.0,
            }
        
        total = len(records)
        # successまたはstartedがTrueのものを成功とみなす
        successes = [r for r in records if r.get("success", False) or r.get("started", False)]
        success_count = len(successes)
        success_rate = (success_count / total * 100) if total > 0 else 0.0
        
        # 修復時間を取得（elapsed_secondsまたはduration_sec）
        durations = []
        for r in successes:
            duration = r.get("elapsed_seconds") or r.get("duration_sec", 0.0)
            if duration > 0:
                durations.append(duration)
        
        avg_repair_time = round(statistics.mean(durations), 2) if durations else 0.0
        
        # Mini別内訳
        mini_breakdown = {}
        for r in records:
            mini = r.get("mini", "unknown")
            mini_breakdown[mini] = mini_breakdown.get(mini, 0) + 1
        
        # 修復力スコア：成功率 60点 + 修復速度 40点
        # 修復速度は速いほど高得点（10秒以下で満点、30秒以上で0点）
        speed_score = max(0, min(100, 100 - (avg_repair_time * 3))) if avg_repair_time > 0 else 0
        score = (success_rate * 0.6) + (speed_score * 0.4)
        score = round(min(100, max(0, score)), 2)
        
        return {
            "success_rate": round(success_rate, 2),
            "avg_repair_time_sec": avg_repair_time,
            "total_repairs": total,
            "success_count": success_count,
            "failure_count": total - success_count,
            "mini_breakdown": mini_breakdown,
            "self_healing_score": score,
        }
    except Exception as e:
        return {
            "success_rate": 0.0,
            "avg_repair_time_sec": 0.0,
            "total_repairs": 0,
            "mini_breakdown": {},
            "self_healing_score": 0.0,
            "error": str(e)
        }


def log_resilience_timeline(arc_score: float, healing_score: float, resilience_index: float):
    """Resilience Indexの推移をCSVに追記"""
    RESILIENCE_LOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    is_new = not RESILIENCE_LOG_PATH.exists()
    
    try:
        with open(RESILIENCE_LOG_PATH, "a", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            if is_new:
                writer.writerow(["timestamp", "arc_health_score", "self_healing_score", "resilience_index"])
            writer.writerow([
                datetime.now().isoformat(timespec="seconds"),
                round(arc_score, 2),
                round(healing_score, 2),
                round(resilience_index, 2)
            ])
    except Exception as e:
        # ログ記録エラーは無視（システム動作には影響しない）
        pass


def compute_safety_statistics() -> Dict[str, Any]:
    """GuardMiniのコード監査統計を取得"""
    GUARD_URL = "http://127.0.0.1:8407"
    
    try:
        resp = requests.get(f"{GUARD_URL}/audit/statistics", timeout=5)
        if resp.status_code == 200:
            data = resp.json()
            return data.get("audit_statistics", {})
    except Exception:
        pass
    
    return {
        "total_audits": 0,
        "safe_count": 0,
        "unsafe_count": 0,
        "avg_risk_level": 0.0,
        "safety_score": 0.0
    }


def compute_speculative_statistics() -> Dict[str, Any]:
    """ExecutionMiniのSpeculative実行統計を取得"""
    EXEC_LOG_PATH = BASE_PATH / "no_stall" / "minis" / "execution_mini" / "exec_log.jsonl"
    
    if not EXEC_LOG_PATH.exists():
        return {
            "total_speculative": 0,
            "success_count": 0,
            "avg_n_candidates": 0.0,
            "avg_best_score": 0.0,
            "speculative_success_rate": 0.0
        }
    
    try:
        content = EXEC_LOG_PATH.read_text(encoding="utf-8")
        lines = [line for line in content.splitlines() if line.strip()]
        recent_lines = lines[-500:]  # 最新500件
        
        speculative_records = []
        for line in recent_lines:
            try:
                record = json.loads(line)
                if record.get("type") == "speculative_execute":
                    speculative_records.append(record)
            except json.JSONDecodeError:
                continue
        
        if not speculative_records:
            return {
                "total_speculative": 0,
                "success_count": 0,
                "avg_n_candidates": 0.0,
                "avg_best_score": 0.0,
                "speculative_success_rate": 0.0
            }
        
        total = len(speculative_records)
        success_count = sum(1 for r in speculative_records if r.get("success", False))
        
        n_candidates_list = [r.get("n_candidates", 0) for r in speculative_records]
        avg_n_candidates = round(statistics.mean(n_candidates_list), 2) if n_candidates_list else 0.0
        
        best_scores = [r.get("best_score", 0) for r in speculative_records if r.get("best_score", 0) > 0]
        avg_best_score = round(statistics.mean(best_scores), 2) if best_scores else 0.0
        
        success_rate = round((success_count / total * 100), 2) if total > 0 else 0.0
        
        return {
            "total_speculative": total,
            "success_count": success_count,
            "failure_count": total - success_count,
            "avg_n_candidates": avg_n_candidates,
            "avg_best_score": avg_best_score,
            "speculative_success_rate": success_rate
        }
    except Exception as e:
        return {
            "total_speculative": 0,
            "success_count": 0,
            "avg_n_candidates": 0.0,
            "avg_best_score": 0.0,
            "speculative_success_rate": 0.0,
            "error": str(e)
        }


def get_resilience_timeline(limit: int = 50) -> Dict[str, Any]:
    """最新のResilience Timelineを取得"""
    if not RESILIENCE_LOG_PATH.exists():
        return {
            "status": "empty",
            "message": "No timeline data yet.",
            "records": [],
            "average_resilience": 0.0,
            "trend": "N/A"
        }
    
    try:
        with open(RESILIENCE_LOG_PATH, "r", encoding="utf-8") as f:
            reader = csv.DictReader(f)
            rows = list(reader)
        
        if not rows:
            return {
                "status": "empty",
                "message": "No timeline data yet.",
                "records": [],
                "average_resilience": 0.0,
                "trend": "N/A"
            }
        
        # 最新N件を取得
        rows = rows[-limit:]
        
        # 型変換
        for r in rows:
            try:
                r["arc_health_score"] = float(r["arc_health_score"])
                r["self_healing_score"] = float(r["self_healing_score"])
                r["resilience_index"] = float(r["resilience_index"])
            except (ValueError, KeyError):
                continue
        
        # 有効なレコードのみフィルタ
        valid_rows = [r for r in rows if "resilience_index" in r]
        
        if not valid_rows:
            return {
                "status": "empty",
                "message": "No valid timeline data.",
                "records": [],
                "average_resilience": 0.0,
                "trend": "N/A"
            }
        
        # 平均値計算
        avg = round(sum(r["resilience_index"] for r in valid_rows) / len(valid_rows), 2)
        
        # トレンド判定（最初と最後を比較）
        if len(valid_rows) >= 2:
            first_index = valid_rows[0]["resilience_index"]
            last_index = valid_rows[-1]["resilience_index"]
            trend = "↑" if last_index > first_index else "↓" if last_index < first_index else "→"
        else:
            trend = "N/A"
        
        return {
            "status": "ok",
            "records": valid_rows,
            "average_resilience": avg,
            "trend": trend,
            "total_records": len(valid_rows)
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e),
            "records": [],
            "average_resilience": 0.0,
            "trend": "N/A"
        }


def compute_adaptive_statistics() -> Dict[str, Any]:
    """ExecutionMiniのAdaptive Speculative統計を取得"""
    EXEC_LOG_PATH = BASE_PATH / "no_stall" / "minis" / "execution_mini" / "exec_log.jsonl"
    
    if not EXEC_LOG_PATH.exists():
        return {
            "total_speculative": 0,
            "adaptive_usage_rate": 0.0,
            "adaptive_level_distribution": {},
            "avg_n_candidates_per_level": {},
            "success_rate_per_level": {},
            "avg_best_score_per_level": {},
        }
    
    try:
        lines = [line for line in EXEC_LOG_PATH.read_text(encoding="utf-8").splitlines() if line.strip()]
        records = []
        
        # speculative_executeタイプのレコードを抽出
        for line in lines:
            try:
                record = json.loads(line)
                if record.get("type") == "speculative_execute":
                    records.append(record)
            except json.JSONDecodeError:
                continue
        
        if not records:
            return {
                "total_speculative": 0,
                "adaptive_usage_rate": 0.0,
                "adaptive_level_distribution": {},
                "avg_n_candidates_per_level": {},
                "success_rate_per_level": {},
                "avg_best_score_per_level": {},
            }
        
        total = len(records)
        adaptive_records = [r for r in records if r.get("adaptive", False)]
        adaptive_count = len(adaptive_records)
        usage_rate = round((adaptive_count / total * 100), 2) if total > 0 else 0.0
        
        # 負荷レベル別統計
        level_groups = {"light": [], "normal": [], "heavy": []}
        for r in adaptive_records:
            level = r.get("adaptive_level") or "normal"
            if level in level_groups:
                level_groups[level].append(r)
        
        def avg(lst, key):
            """リストから指定キーの平均値を計算"""
            vals = [float(x.get(key, 0)) for x in lst if isinstance(x.get(key, 0), (int, float))]
            return round(statistics.mean(vals), 2) if vals else 0.0
        
        # レベル別分布
        level_dist = {}
        for k, v in level_groups.items():
            if v:
                level_dist[k] = round(len(v) / adaptive_count * 100, 2) if adaptive_count > 0 else 0.0
        
        # レベル別平均候補数
        avg_n_candidates = {}
        for k, v in level_groups.items():
            if v:
                avg_n_candidates[k] = avg(v, "n_candidates")
        
        # レベル別成功率
        success_rate = {}
        for k, v in level_groups.items():
            if v:
                success_count = sum(1 for x in v if x.get("success", False))
                success_rate[k] = round((success_count / len(v) * 100), 2) if len(v) > 0 else 0.0
        
        # レベル別平均ベストスコア
        avg_best_score = {}
        for k, v in level_groups.items():
            if v:
                avg_best_score[k] = avg(v, "best_score")
        
        return {
            "total_speculative": total,
            "adaptive_count": adaptive_count,
            "adaptive_usage_rate": usage_rate,
            "adaptive_level_distribution": level_dist,
            "avg_n_candidates_per_level": avg_n_candidates,
            "success_rate_per_level": success_rate,
            "avg_best_score_per_level": avg_best_score,
        }
    except Exception as e:
        return {
            "total_speculative": 0,
            "adaptive_usage_rate": 0.0,
            "adaptive_level_distribution": {},
            "avg_n_candidates_per_level": {},
            "success_rate_per_level": {},
            "avg_best_score_per_level": {},
            "error": str(e)
        }


# EMA学習率（新しい値をどのくらい重視するか）
EMA_ALPHA = 0.3  # 0.2〜0.4くらいが安定


def exponential_moving_average(new_value: float, prev_value: float, alpha: float = EMA_ALPHA) -> float:
    """EMA: 新しい値を滑らかに反映"""
    return round(alpha * new_value + (1 - alpha) * prev_value, 2)


def auto_adjust_alpha(success_rates: Dict[str, float], prev_alpha: float) -> float:
    """成功率の変動幅に応じてαを自動調整"""
    rates = [v for v in success_rates.values() if isinstance(v, (int, float))]
    if not rates or len(rates) < 2:
        return prev_alpha
    
    # 標準偏差を計算
    mean_rate = sum(rates) / len(rates)
    variance = sum((r - mean_rate) ** 2 for r in rates) / len(rates)
    std_dev = variance ** 0.5
    
    # 標準偏差の大きさで調整
    if std_dev > 10:
        target_alpha = 0.7  # 不安定 → 敏感に
    elif std_dev > 5:
        target_alpha = 0.4  # 普通
    else:
        target_alpha = 0.2  # 安定 → 穏やかに
    
    # EMA式で滑らかにαを更新（急変防止）
    new_alpha = round(0.5 * target_alpha + 0.5 * prev_alpha, 2)
    return max(0.1, min(0.9, new_alpha))


def detect_mode_change(prev_profile: Dict[str, Any], current_profile: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """前回と今回の校正プロファイルの差分からモード切替イベントを検出"""
    try:
        prev_alpha = prev_profile.get("ema_alpha", 0.3)
        current_alpha = current_profile.get("ema_alpha", 0.3)
        prev_auto = prev_profile.get("auto_alpha", True)
        current_auto = current_profile.get("auto_alpha", True)
        
        alpha_diff = round(current_alpha - prev_alpha, 3)
        mode_changed = prev_auto != current_auto or abs(alpha_diff) >= 0.1
        
        if not mode_changed:
            return None
        
        event = {
            "timestamp": datetime.now().isoformat(timespec="seconds"),
            "prev_alpha": prev_alpha,
            "current_alpha": current_alpha,
            "alpha_diff": alpha_diff,
            "prev_auto": prev_auto,
            "current_auto": current_auto,
            "event_type": (
                "mode_switch" if prev_auto != current_auto else
                "alpha_up" if alpha_diff > 0 else
                "alpha_down"
            )
        }
        return event
    except Exception as e:
        logger.warning(f"[Audit] Failed to detect mode change: {e}")
        return None


def calculate_mode_durations(events: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """モード切替イベント間の時間差を計算して持続時間を付与"""
    if len(events) < 2:
        return events
    
    # タイムスタンプでソート
    sorted_events = sorted(events, key=lambda e: e.get("timestamp", ""))
    
    # 各イベント間の時間差を計算
    for i in range(len(sorted_events) - 1):
        try:
            prev_time = datetime.fromisoformat(sorted_events[i]["timestamp"])
            curr_time = datetime.fromisoformat(sorted_events[i + 1]["timestamp"])
            delta = (curr_time - prev_time).total_seconds() / 60  # 分単位
            sorted_events[i]["duration_min"] = round(delta, 2)
        except (ValueError, KeyError) as e:
            sorted_events[i]["duration_min"] = None
    
    # 最後のイベントは終了時間が不明なので保留
    if sorted_events:
        sorted_events[-1]["duration_min"] = None
    
    return sorted_events


def save_calibration_profile(alpha: Optional[float] = None, manual: bool = False) -> Dict[str, Any]:
    """Adaptive成功率に基づいて最適閾値を保存（EMAスムージング適用）"""
    try:
        stats = compute_adaptive_statistics()
        success_rates = stats.get("success_rate_per_level", {})
        
        # 前回の校正プロファイルを読み込み
        prev_profile = load_calibration_profile()
        
        # α値の決定
        if alpha is not None:
            # 手動指定の場合
            current_alpha = max(0.1, min(0.9, float(alpha)))  # 0.1〜0.9の範囲に制限
            # manualフラグがTrueの場合は手動モード、Falseまたは未指定の場合は自動モード継続
            auto_alpha = not manual
        else:
            # 自動調整モード
            prev_alpha = prev_profile.get("ema_alpha", EMA_ALPHA)
            current_alpha = auto_adjust_alpha(success_rates, prev_alpha)
            auto_alpha = True
        
        # 全レベルの平均成功率を算出
        rates = [v for v in success_rates.values() if isinstance(v, (int, float))]
        avg_rate = sum(rates) / len(rates) if rates else 80.0
        
        # 成功率の標準偏差を計算（可視化用）
        if rates and len(rates) > 1:
            mean_rate = sum(rates) / len(rates)
            variance = sum((r - mean_rate) ** 2 for r in rates) / len(rates)
            std_dev = round(variance ** 0.5, 2)
        else:
            std_dev = 0.0
        
        # 閾値算出ロジック
        if avg_rate >= 90:
            threshold = 75.0
        elif avg_rate >= 80:
            threshold = 70.0
        elif avg_rate >= 70:
            threshold = 65.0
        else:
            threshold = 60.0
        
        prev_success = prev_profile.get("avg_success_rate", avg_rate)  # 初回は現在値を使用
        prev_threshold = prev_profile.get("optimal_threshold", threshold)  # 初回は現在値を使用
        
        # EMAで滑らかに更新（指定されたα値を使用）
        smoothed_success = exponential_moving_average(avg_rate, prev_success, alpha=current_alpha)
        smoothed_threshold = exponential_moving_average(threshold, prev_threshold, alpha=current_alpha)
        
        profile = {
            "timestamp": datetime.now().isoformat(),
            "avg_success_rate": smoothed_success,
            "optimal_threshold": smoothed_threshold,
            "raw_success_rate": round(avg_rate, 2),
            "raw_threshold": threshold,
            "success_rates": success_rates,
            "ema_alpha": current_alpha,
            "auto_alpha": auto_alpha,
            "success_rate_std_dev": std_dev
        }
        
        # 最新プロファイルを保存
        CALIBRATION_PATH.write_text(
            json.dumps(profile, ensure_ascii=False, indent=2),
            encoding="utf-8"
        )
        
        # 履歴にも追記（Streamlit可視化用）
        with open(CALIBRATION_HISTORY_PATH, "a", encoding="utf-8") as f:
            f.write(json.dumps(profile, ensure_ascii=False) + "\n")
        
        # プロファイル保存後にトリガー検出
        event = detect_mode_change(prev_profile, profile)
        if event:
            with open(CALIBRATION_HISTORY_PATH, "a", encoding="utf-8") as f:
                f.write(json.dumps({"event": event}, ensure_ascii=False) + "\n")
            logger.info(
                f"[Audit] Mode change detected: {event['event_type']} "
                f"(αΔ={event['alpha_diff']:+.2f}, {prev_profile.get('auto_alpha', True)}→{auto_alpha})"
            )
            
            # 既存イベントを読み込んで最新の持続時間を計算
            try:
                existing_events = []
                if CALIBRATION_HISTORY_PATH.exists():
                    with open(CALIBRATION_HISTORY_PATH, "r", encoding="utf-8") as f:
                        for line in f:
                            if line.strip() and '"event":' in line:
                                try:
                                    data = json.loads(line)
                                    if "event" in data:
                                        existing_events.append(data["event"])
                                except json.JSONDecodeError:
                                    continue
                
                if len(existing_events) > 1:
                    updated_events = calculate_mode_durations(existing_events)
                    # 書き戻し（上書き保存）
                    with open(CALIBRATION_HISTORY_PATH, "w", encoding="utf-8") as f:
                        for ev in updated_events:
                            f.write(json.dumps({"event": ev}, ensure_ascii=False) + "\n")
            except Exception as e:
                logger.warning(f"[Audit] Duration update skipped: {e}")
        
        return profile
    except Exception as e:
        return {
            "error": str(e),
            "optimal_threshold": 70.0,
            "avg_success_rate": 0.0
        }


def load_calibration_profile() -> Dict[str, Any]:
    """保存された最適閾値プロファイルを読み込む"""
    if not CALIBRATION_PATH.exists():
        return {
            "optimal_threshold": 70.0,
            "avg_success_rate": 0.0,
            "timestamp": None
        }
    try:
        data = json.loads(CALIBRATION_PATH.read_text(encoding="utf-8"))
        return data
    except Exception:
        return {
            "optimal_threshold": 70.0,
            "avg_success_rate": 0.0,
            "timestamp": None
        }


def get_audit_history(count: int = 10) -> List[Dict[str, Any]]:
    """監査履歴を取得"""
    if not AUDIT_LOG.exists():
        return []
    
    try:
        content = AUDIT_LOG.read_text(encoding="utf-8")
        lines = [line for line in content.splitlines() if line.strip()]
        history = [json.loads(line) for line in lines[-count:]]
        return history
    except Exception:
        return []


def generate_arc_health_pdf() -> Dict[str, Any]:
    """ARCヘルススコアPDFを生成"""
    try:
        # 最新の分析結果を取得
        meta_data = compute_anomalies()
        meta_analysis = meta_data.get("meta_analysis", {})
        
        # PDF生成
        from no_stall_ai.no_stall.utils.pdf_helper import generate_arc_health_report
        
        report_path = generate_arc_health_report(meta_analysis)
        
        return {
            "status": "ok",
            "pdf_path": report_path,
            "arc_health_score": meta_analysis.get("arc_health_score", 0)
        }
    except ImportError as e:
        return {
            "status": "error",
            "message": str(e),
            "hint": "fpdf2パッケージが必要です: pip install fpdf2"
        }
    except Exception as e:
        return {
            "status": "error",
            "message": str(e)
        }

