"""
mini_autotuner.py

CLI の入口：metrics.jsonl を読み、
Clarify / Commit の Mini を全部スコアリングし、
必要に応じて profile へ書き込む
"""
import json
import sys
import argparse
from collections import defaultdict
from pathlib import Path

# プロジェクトルートをパスに追加
# autotuner/mini_autotuner.py から compression_project まで
# no_stall_ai/no_stall/autotuner/ なので parents[3]
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

from .score_functions import score_clarify, score_commit
from .profile_writer import normalize_scores, update_routing_profiles

METRICS_FILE = BASE / "no_stall_ai" / "logs" / "pipeline_metrics.jsonl"
AUTOTUNER_CONFIG_FILE = BASE / "no_stall_ai" / "no_stall" / "config" / "autotuner_config.json"


def load_metrics(metrics_file: Path, limit: int = 2000) -> list:
    """
    metrics.jsonl を読み込む
    
    Parameters
    ----------
    metrics_file : Path
        メトリクスファイルのパス
    limit : int
        読み込む最大行数（最新の limit 行）
    
    Returns
    -------
    list
        メトリクスデータのリスト
    """
    data = []
    
    if not metrics_file.exists():
        print(f"[WARNING] Metrics file not found: {metrics_file}")
        return data
    
    try:
        with open(metrics_file, "r", encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    data.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except Exception as e:
        print(f"[ERROR] Failed to load metrics: {e}")
        return data
    
    # 最新の limit 行を返す
    return data[-limit:]


def calc_stats(metrics: list) -> dict:
    """
    メトリクスから統計情報を計算（ロール別・深度別の成績表）
    
    STEP2: depth別リーグ戦仕様に拡張
    - Clarify depth0 リーグ
    - Clarify depth1 リーグ
    - Clarify depth3 リーグ
    各リーグで完全独立でスコア計算・正規化・淘汰が行われる
    
    STEP3: drift情報を追加
    - drift_score: 平均値
    - drift_flag: 発生率
    
    Parameters
    ----------
    metrics : list
        メトリクスデータのリスト
    
    Returns
    -------
    dict
        ロール別・深度別の統計情報
        {
            "clarify_depth0": {mini_id: {"succ": int, "fail": int, "lat": list, "drift_scores": list, "drift_flags": list}},
            "clarify_depth1": {mini_id: {"succ": int, "fail": int, "lat": list, "drift_scores": list, "drift_flags": list}},
            "clarify_depth3": {mini_id: {"succ": int, "fail": int, "lat": list, "drift_scores": list, "drift_flags": list}},
            "commit": {mini_id: {"succ": int, "fail": int, "lat": list, "drift_scores": list, "drift_flags": list}},
            "reviewer": {mini_id: {"succ": int, "fail": int, "lat": list, "drift_scores": list, "drift_flags": list}},
            "optimizer": {mini_id: {"succ": int, "fail": int, "lat": list, "drift_scores": list, "drift_flags": list}},
        }
    """
    stats_by_role = defaultdict(lambda: defaultdict(lambda: {"succ": 0, "fail": 0, "lat": [], "drift_scores": [], "drift_flags": []}))
    
    for m in metrics:
        success = m.get("success", False)
        lat = m.get("latency_ms", 0.0)
        
        # Drift情報を取得
        drift_score = m.get("drift_score")
        drift_flag = m.get("drift_flag", False)
        
        # Clarify depth0 リーグ（必ず実行される）
        clarify_mini_id = m.get("clarify_mini_id")
        clarify_role = m.get("clarify_role", "clarify")
        clarify_depth = m.get("clarify_depth", 0)
        if clarify_mini_id:
            # depth0として集計（clarify_roleが"clarify"でdepthが0の場合）
            if clarify_role == "clarify" and clarify_depth == 0:
                role_key = "clarify_depth0"
            else:
                # 旧形式の互換性（depthが指定されていない場合はdepth0として扱う）
                role_key = f"{clarify_role}_depth0" if clarify_role == "clarify" else clarify_role
            
            role_stats = stats_by_role[role_key]
            if success:
                role_stats[clarify_mini_id]["succ"] += 1
            else:
                role_stats[clarify_mini_id]["fail"] += 1
            role_stats[clarify_mini_id]["lat"].append(lat)
            # Drift情報を追加
            if drift_score is not None:
                role_stats[clarify_mini_id]["drift_scores"].append(drift_score)
            if drift_flag:
                role_stats[clarify_mini_id]["drift_flags"].append(1)
            else:
                role_stats[clarify_mini_id]["drift_flags"].append(0)
        
        # Clarify depth1 リーグ（ambiguity >= 0.3 の時に実行）
        depth1_mini_id = m.get("clarify_depth1_mini_id")
        if depth1_mini_id:
            role_stats = stats_by_role["clarify_depth1"]
            if success:
                role_stats[depth1_mini_id]["succ"] += 1
            else:
                role_stats[depth1_mini_id]["fail"] += 1
            role_stats[depth1_mini_id]["lat"].append(lat)
            # Drift情報を追加
            if drift_score is not None:
                role_stats[depth1_mini_id]["drift_scores"].append(drift_score)
            if drift_flag:
                role_stats[depth1_mini_id]["drift_flags"].append(1)
            else:
                role_stats[depth1_mini_id]["drift_flags"].append(0)
        
        # Clarify depth3 リーグ（ambiguity >= 0.6 または構造不足の時に実行）
        depth3_mini_id = m.get("clarify_depth3_mini_id")
        if depth3_mini_id:
            role_stats = stats_by_role["clarify_depth3"]
            if success:
                role_stats[depth3_mini_id]["succ"] += 1
            else:
                role_stats[depth3_mini_id]["fail"] += 1
            role_stats[depth3_mini_id]["lat"].append(lat)
            # Drift情報を追加
            if drift_score is not None:
                role_stats[depth3_mini_id]["drift_scores"].append(drift_score)
            if drift_flag:
                role_stats[depth3_mini_id]["drift_flags"].append(1)
            else:
                role_stats[depth3_mini_id]["drift_flags"].append(0)
        
        # Commit
        commit_mini_id = m.get("commit_mini_id")
        commit_role = m.get("commit_role", "commit")
        if commit_mini_id:
            role_stats = stats_by_role[commit_role]
            if success:
                role_stats[commit_mini_id]["succ"] += 1
            else:
                role_stats[commit_mini_id]["fail"] += 1
            role_stats[commit_mini_id]["lat"].append(lat)
            # Drift情報を追加
            if drift_score is not None:
                role_stats[commit_mini_id]["drift_scores"].append(drift_score)
            if drift_flag:
                role_stats[commit_mini_id]["drift_flags"].append(1)
            else:
                role_stats[commit_mini_id]["drift_flags"].append(0)
        
        # Role (Reviewer/Optimizer)
        role_mini_id = m.get("role_mini_id")
        role_role = m.get("role_role")
        if role_mini_id and role_role:
            role_stats = stats_by_role[role_role]
            # roleのsuccessはcommitのsuccessに依存（現時点）
            if success:
                role_stats[role_mini_id]["succ"] += 1
            else:
                role_stats[role_mini_id]["fail"] += 1
            # roleのlatencyは別途記録される想定（現時点ではcommitのlatencyを使用）
            role_stats[role_mini_id]["lat"].append(lat)
            # Drift情報を追加
            if drift_score is not None:
                role_stats[role_mini_id]["drift_scores"].append(drift_score)
            if drift_flag:
                role_stats[role_mini_id]["drift_flags"].append(1)
            else:
                role_stats[role_mini_id]["drift_flags"].append(0)
    
    return dict(stats_by_role)


def compute_scores(stats: dict, score_fn, lambda_drift: float = 0.0) -> dict:
    """
    統計情報からスコアを計算
    
    Parameters
    ----------
    stats : dict
        統計情報辞書
    score_fn : callable
        スコア計算関数（score_clarify または score_commit）
    lambda_drift : float
        drift 正則化係数（デフォルト: 0.0 = 無効）
    
    Returns
    -------
    dict
        Mini ID をキーとしたスコア辞書
    """
    results = {}
    
    for mid, st in stats.items():
        succ = st["succ"]
        fail = st["fail"]
        total = succ + fail
        
        if total == 0:
            # データがない場合はスキップ
            continue
        
        success_rate = succ / total
        error_rate = fail / total
        avg_latency = sum(st["lat"]) / len(st["lat"]) if st["lat"] else 999.0
        
        # 平均 drift_score を計算
        avg_drift = 0.0
        if st.get("drift_scores"):
            avg_drift = sum(st["drift_scores"]) / len(st["drift_scores"])
        
        # スコア関数に drift 情報を渡す
        results[mid] = score_fn(success_rate, error_rate, avg_latency, avg_drift, lambda_drift)
    
    return results


def main():
    """メイン処理"""
    parser = argparse.ArgumentParser(description="NoStall Mini AutoTuner")
    parser.add_argument("--apply", action="store_true", help="設定ファイルを更新する")
    parser.add_argument("--dry-run", action="store_true", help="変更点を表示するが、設定ファイルは更新しない")
    parser.add_argument("--limit", type=int, default=2000, help="読み込むメトリクスの最大行数")
    parser.add_argument("--metrics-file", type=str, default=None, help="メトリクスファイルのパス")
    
    args = parser.parse_args()
    
    if not args.dry_run and not args.apply:
        parser.print_help()
        print("\n[ERROR] --dry-run or --apply must be specified")
        sys.exit(1)
    
    # メトリクスファイルのパス
    metrics_file = Path(args.metrics_file) if args.metrics_file else METRICS_FILE
    
    print(f"[AutoTuner] Loading metrics from: {metrics_file}")
    metrics = load_metrics(metrics_file, limit=args.limit)
    
    if not metrics:
        print("[ERROR] No metrics found. Please run some pipeline operations first.")
        sys.exit(1)
    
    print(f"[AutoTuner] Loaded {len(metrics)} metrics")
    
    # 設定ファイルを読み込む
    drift_lambdas = {}
    if AUTOTUNER_CONFIG_FILE.exists():
        try:
            with open(AUTOTUNER_CONFIG_FILE, "r", encoding="utf-8") as f:
                config = json.load(f)
                drift_reg = config.get("drift_regularization", {})
                drift_lambdas = {
                    "clarify": drift_reg.get("clarify", 0.0),
                    "commit": drift_reg.get("commit", 0.0),
                    "reviewer": drift_reg.get("reviewer", 0.0),
                    "optimizer": drift_reg.get("optimizer", 0.0),
                }
        except Exception as e:
            print(f"[WARNING] Failed to load autotuner config: {e}, using defaults")
            drift_lambdas = {"clarify": 0.0, "commit": 0.0, "reviewer": 0.0, "optimizer": 0.0}
    else:
        drift_lambdas = {"clarify": 0.0, "commit": 0.0, "reviewer": 0.0, "optimizer": 0.0}
    
    # Drift 正則化係数をログ出力
    if any(v > 0.0 for v in drift_lambdas.values()):
        print(f"[AutoTuner] Drift regularization: clarify={drift_lambdas['clarify']:.2f}, commit={drift_lambdas['commit']:.2f}, reviewer={drift_lambdas['reviewer']:.2f}, optimizer={drift_lambdas['optimizer']:.2f}")
    else:
        print("[AutoTuner] Drift regularization: disabled (all lambdas = 0.0)")
    
    # 統計情報を計算（depth別リーグ戦仕様）
    stats_by_role = calc_stats(metrics)
    
    if not stats_by_role:
        print("[ERROR] No mini statistics found in metrics.")
        sys.exit(1)
    
    # STEP2: depth別リーグ戦のスコア計算
    # 各深度で完全独立にスコア計算・正規化・淘汰を行う
    from .score_functions import ROLE_SCORERS
    
    # Clarify depth0 リーグ
    clarify_depth0_stats = stats_by_role.get("clarify_depth0", {})
    clarify_depth0_scores = compute_scores(clarify_depth0_stats, score_clarify, lambda_drift=drift_lambdas["clarify"]) if clarify_depth0_stats else {}
    clarify_depth0_weights = normalize_scores(clarify_depth0_scores) if clarify_depth0_scores else {}
    
    # Clarify depth1 リーグ
    clarify_depth1_stats = stats_by_role.get("clarify_depth1", {})
    clarify_depth1_scores = compute_scores(clarify_depth1_stats, score_clarify, lambda_drift=drift_lambdas["clarify"]) if clarify_depth1_stats else {}
    clarify_depth1_weights = normalize_scores(clarify_depth1_scores) if clarify_depth1_scores else {}
    
    # Clarify depth3 リーグ
    clarify_depth3_stats = stats_by_role.get("clarify_depth3", {})
    clarify_depth3_scores = compute_scores(clarify_depth3_stats, score_clarify, lambda_drift=drift_lambdas["clarify"]) if clarify_depth3_stats else {}
    clarify_depth3_weights = normalize_scores(clarify_depth3_scores) if clarify_depth3_scores else {}
    
    # Commit リーグ
    commit_stats = stats_by_role.get("commit", {})
    commit_scores = compute_scores(commit_stats, score_commit, lambda_drift=drift_lambdas["commit"]) if commit_stats else {}
    commit_weights = normalize_scores(commit_scores) if commit_scores else {}
    
    # Reviewer リーグ
    reviewer_stats = stats_by_role.get("reviewer", {})
    reviewer_scores = compute_scores(reviewer_stats, ROLE_SCORERS.get("reviewer", score_clarify), lambda_drift=drift_lambdas["reviewer"]) if reviewer_stats else {}
    reviewer_weights = normalize_scores(reviewer_scores) if reviewer_scores else {}
    
    # Optimizer リーグ
    optimizer_stats = stats_by_role.get("optimizer", {})
    optimizer_scores = compute_scores(optimizer_stats, ROLE_SCORERS.get("optimizer", score_clarify), lambda_drift=drift_lambdas["optimizer"]) if optimizer_stats else {}
    optimizer_weights = normalize_scores(optimizer_scores) if optimizer_scores else {}
    
    # 結果を表示
    print("\n" + "=" * 60)
    print("=== Clarify Depth0 Raw Scores ===")
    print("=" * 60)
    print(json.dumps(clarify_depth0_scores, indent=2, ensure_ascii=False))
    
    print("\n" + "=" * 60)
    print("=== Clarify Depth1 Raw Scores ===")
    print("=" * 60)
    print(json.dumps(clarify_depth1_scores, indent=2, ensure_ascii=False))
    
    print("\n" + "=" * 60)
    print("=== Clarify Depth3 Raw Scores ===")
    print("=" * 60)
    print(json.dumps(clarify_depth3_scores, indent=2, ensure_ascii=False))
    
    print("\n" + "=" * 60)
    print("=== Commit Raw Scores ===")
    print("=" * 60)
    print(json.dumps(commit_scores, indent=2, ensure_ascii=False))
    
    print("\n" + "=" * 60)
    print("=== Normalized Weights (Depth-aware) ===")
    print("=" * 60)
    print(json.dumps({
        "clarify_depth0": clarify_depth0_weights,
        "clarify_depth1": clarify_depth1_weights,
        "clarify_depth3": clarify_depth3_weights,
        "commit": commit_weights,
        "reviewer": reviewer_weights,
        "optimizer": optimizer_weights
    }, indent=2, ensure_ascii=False))
    
    # 実適用
    if args.apply:
        print("\n" + "=" * 60)
        print("[AutoTuner] Applying changes (depth-aware)...")
        print("=" * 60)
        
        # depth別のweightを統合
        role_weights = {
            "clarify_depth0": clarify_depth0_weights,
            "clarify_depth1": clarify_depth1_weights,
            "clarify_depth3": clarify_depth3_weights,
            "commit": commit_weights,
            "reviewer": reviewer_weights,
            "optimizer": optimizer_weights
        }
        
        update_routing_profiles(role_weights)
        print("\n[AutoTuner] Profiles updated successfully (depth-aware)!")
    else:
        print("\n" + "=" * 60)
        print("[Dry-run] No changes were applied.")
        print("=" * 60)
        print("Use --apply to update routing_profiles.json")


if __name__ == "__main__":
    main()

