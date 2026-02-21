"""
profile_writer.py

AutoTuner が出した Raw スコアを、
Commander がそのまま参照できる routing_profiles.json に正式反映する担当
"""
import json
import sys
from pathlib import Path
from typing import Dict, Any, Optional

# プロジェクトルートをパスに追加
# autotuner/profile_writer.py から compression_project まで
# no_stall_ai/no_stall/autotuner/ なので parents[3]
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))


def normalize_scores(score_dict: Dict[str, float]) -> Dict[str, float]:
    """
    スコアを正規化（合計が1.0になるように）
    
    Parameters
    ----------
    score_dict : Dict[str, float]
        Mini ID をキーとしたスコア辞書
    
    Returns
    -------
    Dict[str, float]
        正規化されたスコア辞書
    """
    # マイナス値を0扱い
    clean_scores = {k: max(v, 0) for k, v in score_dict.items()}
    total = sum(clean_scores.values())
    
    if total == 0:
        # 全部0ならすべて均等
        count = len(clean_scores)
        if count == 0:
            return {}
        return {k: round(1.0 / count, 4) for k in clean_scores}
    
    return {k: round(v / total, 4) for k, v in clean_scores.items()}


def update_routing_profiles(
    role_weights: Dict[str, Dict[str, float]],
    file_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """
    routing_profiles.json を更新（ロール別ネスト構造）
    
    Parameters
    ----------
    role_weights : Dict[str, Dict[str, float]]
        ロール別のweight辞書
        {
            "clarify": {mini_id: weight},
            "commit": {mini_id: weight},
            "reviewer": {mini_id: weight},
            "optimizer": {mini_id: weight},
        }
    file_path : Optional[Path]
        設定ファイルのパス（None の場合はデフォルト）
    
    Returns
    -------
    Dict[str, Any]
        更新されたプロファイル
    """
    if file_path is None:
        file_path = BASE / "config" / "routing_profiles.json"
    
    # 既存のプロファイルを読み込む（存在する場合）
    if file_path.exists():
        try:
            with open(file_path, "r", encoding="utf-8") as f:
                profile = json.load(f)
        except Exception as e:
            print(f"[WARNING] Failed to load existing profile: {e}, using default")
            profile = {
                "profiles": {
                    "default": {
                        "clarify_threshold": 0.5,
                        "retry_limit": 3,
                        "mini_weights": {}
                    }
                }
            }
    else:
        profile = {
            "profiles": {
                "default": {
                    "clarify_threshold": 0.5,
                    "retry_limit": 3,
                    "mini_weights": {}
                }
            }
        }
    
    # プロファイルを更新
    if "profiles" not in profile:
        profile["profiles"] = {}
    if "default" not in profile["profiles"]:
        profile["profiles"]["default"] = {}
    
    # mini_weights をロール別ネスト構造で更新
    mini_weights = profile["profiles"]["default"].setdefault("mini_weights", {})
    
    # 既存の構造を保持しつつ、ロール別に更新
    for role, weights in role_weights.items():
        mini_weights[role] = weights
    
    # ディレクトリが存在しない場合は作成
    file_path.parent.mkdir(parents=True, exist_ok=True)
    
    # ファイルに書き込む
    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(profile, f, indent=2, ensure_ascii=False)
    
    print(f"[AutoTuner] routing_profiles.json updated: {file_path}")
    return profile

