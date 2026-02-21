from __future__ import annotations

import json
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, List, Optional


# プロジェクトルート（compression_project）を推定
# .../compression_project/no_stall_ai/no_stall/utils/self_evaluator.py -> parents[4] が compression_project
BASE = Path(__file__).resolve().parents[4]

# ログパス
POLICY_LOG_PATH = BASE / "logs" / "dashboard" / "commander_policy.jsonl"
DRIFT_LOG_PATH = BASE / "logs" / "drift_trend.jsonl"

# policy_store.json （MetaPolicyOptimizer と共有想定）
NO_STALL_BASE = Path(__file__).resolve().parents[2]  # .../no_stall_ai/no_stall
POLICY_STORE_DIR = NO_STALL_BASE / "meta" / "policies"
POLICY_STORE_PATH = POLICY_STORE_DIR / "policy_store.json"


def _load_jsonl(path: Path) -> List[Dict[str, Any]]:
    """シンプルな JSONL ローダー（1行=1 JSON）"""
    if not path.exists():
        return []
    records: List[Dict[str, Any]] = []
    with path.open("r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                rec = json.loads(line)
                records.append(rec)
            except Exception:
                # 壊れた行はスキップ
                continue
    return records


def _extract_policy_scores(records: List[Dict[str, Any]]) -> List[float]:
    """commander_policy.jsonl から policy_score のリストを取り出す"""
    scores: List[float] = []
    for rec in records:
        # {"event": ..., "time": ..., "data": {...}} or 直接 {...}
        data = rec.get("data", rec)
        val = data.get("policy_score")
        if val is None:
            continue
        try:
            scores.append(float(val))
        except Exception:
            continue
    return scores


def _extract_drift_scores(records: List[Dict[str, Any]]) -> List[float]:
    """drift_trend.jsonl から drift_score のリストを取り出す"""
    scores: List[float] = []
    for rec in records:
        data = rec.get("data", rec)
        val = data.get("drift_score")
        if val is None:
            continue
        try:
            v = float(val)
            # 0〜1 にクリップ（外れ値耐性）
            if v < 0.0:
                v = 0.0
            if v > 1.0:
                v = 1.0
            scores.append(v)
        except Exception:
            continue
    return scores


def _mean(values: List[float]) -> float:
    if not values:
        return 0.0
    return sum(values) / len(values)


def compute_adaptive_stability_index() -> float:
    """
    Commander の選択傾向（policy_score）と
    Mini の意味ドリフト（drift_score）から ASI を算出する。

    ASI = (1 - drift_norm) * mean_policy

    - drift_norm: 0〜1 に正規化したドリフト平均値（低いほど安定）
    - mean_policy: Commander Policy ログ上の policy_score 平均（高いほど良い）

    戻り値は小数第3位まで丸めて返す。
    """
    policy_records = _load_jsonl(POLICY_LOG_PATH)
    drift_records = _load_jsonl(DRIFT_LOG_PATH)

    policy_scores = _extract_policy_scores(policy_records)
    drift_scores = _extract_drift_scores(drift_records)

    mean_policy = _mean(policy_scores)
    drift_norm = _mean(drift_scores)

    if drift_norm < 0.0:
        drift_norm = 0.0
    if drift_norm > 1.0:
        drift_norm = 1.0

    asi = (1.0 - drift_norm) * mean_policy
    return round(asi, 3)


def _load_policy_store() -> Dict[str, Any]:
    if not POLICY_STORE_PATH.exists():
        return {}
    try:
        with POLICY_STORE_PATH.open("r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _save_policy_store(store: Dict[str, Any]) -> None:
    POLICY_STORE_DIR.mkdir(parents=True, exist_ok=True)
    with POLICY_STORE_PATH.open("w", encoding="utf-8") as f:
        json.dump(store, f, ensure_ascii=False, indent=2)


def update_global_meta_asi(asi: Optional[float] = None) -> float:
    """
    Adaptive Stability Index を計算して policy_store.json の
    global_meta.adaptive_stability_index として書き戻す。

    asi が引数として渡されない場合は内部で compute_adaptive_stability_index() を呼ぶ。
    戻り値として最終的な ASI を返す。
    """
    if asi is None:
        asi = compute_adaptive_stability_index()

    store = _load_policy_store()
    global_meta = store.get("global_meta", {})
    global_meta["adaptive_stability_index"] = asi
    global_meta["asi_last_updated"] = datetime.now().isoformat(timespec="seconds")

    # 簡易ヒストリとして直近数件を保持（オプション）
    hist: List[float] = global_meta.get("asi_history", [])
    hist.append(asi)
    # 長くなりすぎないように直近50件まで
    global_meta["asi_history"] = hist[-50:]

    store["global_meta"] = global_meta
    _save_policy_store(store)
    return asi


def is_safe_mode(threshold: float = 0.4) -> bool:
    """
    ASI に基づいて SAFE モードかどうかを判定するヘルパー。

    ASI < threshold なら True（SAFE推奨）、それ以外は False（ADAPTIVE）。
    """
    asi = compute_adaptive_stability_index()
    return asi < threshold


