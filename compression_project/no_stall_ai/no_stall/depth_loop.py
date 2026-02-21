"""
depth_loop.py
Depth Loop Engine - タスクの難易度に応じて Clarify→Commit パイプラインを複数回まわす仕組み
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Dict, Any, Optional, Protocol
import sys

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # compression_project
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

# ContextBundle のインポート
try:
    from no_stall_ai.no_stall.context_injector import ContextBundle
    CONTEXT_INJECTOR_AVAILABLE = True
except ImportError:
    CONTEXT_INJECTOR_AVAILABLE = False
    ContextBundle = None  # type: ignore


@dataclass
class DepthPlan:
    """深度プラン（ループ回数などの設定）"""
    operation: str
    mode: str  # "fast" | "normal" | "deep"
    loops: int
    max_loops: int
    allow_early_stop: bool = True


# 設定ファイルのキャッシュ
_depth_config_cache: Optional[Dict[str, Any]] = None


def load_depth_config() -> Dict[str, Any]:
    """
    深度設定ファイルを読み込む（キャッシュ付き）
    
    Returns
    -------
    Dict[str, Any]
        深度設定の辞書
    """
    global _depth_config_cache
    
    if _depth_config_cache is not None:
        return _depth_config_cache
    
    config_path = BASE / "no_stall_ai" / "no_stall" / "config" / "depth_config.json"
    
    if config_path.exists():
        try:
            with open(config_path, "r", encoding="utf-8") as f:
                _depth_config_cache = json.load(f)
                return _depth_config_cache
        except Exception as e:
            # ログ出力は呼び出し側に任せる
            pass
    
    # デフォルト設定
    _depth_config_cache = {
        "defaults": {
            "fast_loops": 1,
            "normal_loops": 3,
            "deep_loops": 8,
            "max_loops": 16,
            "early_stop": True
        },
        "operations": {}
    }
    return _depth_config_cache


def estimate_task_difficulty(text: str, operation: Optional[str] = None) -> float:
    """
    タスクの難易度を推定（0.0〜1.0）
    
    Parameters
    ----------
    text : str
        入力テキスト
    operation : Optional[str]
        操作名（"summarize", "code_generate" など）
    
    Returns
    -------
    float
        難易度スコア（0.0〜1.0）
    """
    if not text:
        return 0.1
    
    difficulty = 0.0
    
    # 1. 文字数ベース（長いほど難易度↑）
    text_length = len(text)
    if text_length < 50:
        length_score = 0.1
    elif text_length < 200:
        length_score = 0.3
    elif text_length < 500:
        length_score = 0.5
    elif text_length < 1000:
        length_score = 0.7
    else:
        length_score = 0.9
    
    difficulty += length_score * 0.3
    
    # 2. 疑問・設計系キーワード
    difficulty_keywords = [
        "why", "どうして", "理由", "設計", "アーキテクチャ", "architecture",
        "設計", "構造", "依存", "関係", "整合性", "一貫性",
        "問題", "課題", "改善", "最適化", "パフォーマンス",
        "エラー", "error", "exception", "stack trace", "バグ", "bug",
        "複雑", "complex", "難易度", "困難", "challenge"
    ]
    
    keyword_count = sum(1 for kw in difficulty_keywords if kw.lower() in text.lower())
    keyword_score = min(keyword_count / 5.0, 1.0)  # 5個以上で1.0
    difficulty += keyword_score * 0.3
    
    # 3. コード含有（コード系の操作でコードが含まれている場合）
    code_keywords = ["def ", "class ", "function", "import ", "from ", "return ", "if ", "for ", "while "]
    has_code = any(kw in text for kw in code_keywords)
    
    if operation and operation.startswith("code_"):
        if has_code:
            difficulty += 0.2
    elif has_code:
        difficulty += 0.1
    
    # 4. エラー文・スタックトレースの検出
    if "traceback" in text.lower() or "stack trace" in text.lower() or "エラー" in text:
        difficulty += 0.2
    
    # 5. 質問文の検出（複数の質問があると難易度↑）
    question_count = text.count("?") + text.count("？") + text.count("か？")
    if question_count > 0:
        difficulty += min(question_count / 3.0, 0.2)
    
    # 0.0〜1.0にクリップ
    difficulty = max(0.0, min(1.0, difficulty))
    
    return round(difficulty, 3)


def select_depth_plan(operation: str, difficulty: float, config: Optional[Dict[str, Any]] = None) -> DepthPlan:
    """
    深度プランを選択
    
    Parameters
    ----------
    operation : str
        操作名
    difficulty : float
        難易度スコア（0.0〜1.0）
    config : Optional[Dict[str, Any]]
        設定辞書（None の場合は load_depth_config() を使用）
    
    Returns
    -------
    DepthPlan
        選択された深度プラン
    """
    if config is None:
        config = load_depth_config()
    
    defaults = config.get("defaults", {})
    operations = config.get("operations", {})
    
    # operation ごとの設定を取得（なければ defaults を使用）
    op_config = operations.get(operation, {})
    
    # mode を決定
    if difficulty < 0.3:
        mode = "fast"
        loops = op_config.get("fast_loops", defaults.get("fast_loops", 1))
    elif difficulty < 0.7:
        mode = "normal"
        loops = op_config.get("normal_loops", defaults.get("normal_loops", 3))
    else:
        mode = "deep"
        loops = op_config.get("deep_loops", defaults.get("deep_loops", 8))
    
    max_loops = op_config.get("max_loops", defaults.get("max_loops", 16))
    allow_early_stop = op_config.get("early_stop", defaults.get("early_stop", True))
    
    # max_loops を超えないように調整
    loops = min(loops, max_loops)
    
    return DepthPlan(
        operation=operation,
        mode=mode,
        loops=loops,
        max_loops=max_loops,
        allow_early_stop=allow_early_stop
    )


# パイプライン関数の型定義
BasePipelineFn = Callable[[str, str, Optional[ContextBundle], Optional[Dict[str, Any]]], Dict[str, Any]]


def _text_similarity(text1: str, text2: str) -> float:
    """
    2つのテキストの類似度を簡易計算（0.0〜1.0）
    
    Parameters
    ----------
    text1 : str
        テキスト1
    text2 : str
        テキスト2
    
    Returns
    -------
    float
        類似度（0.0〜1.0）
    """
    if not text1 or not text2:
        return 0.0
    
    # 簡易実装: 共通単語の割合
    words1 = set(re.findall(r'\w+', text1.lower()))
    words2 = set(re.findall(r'\w+', text2.lower()))
    
    if not words1 or not words2:
        return 0.0
    
    intersection = len(words1 & words2)
    union = len(words1 | words2)
    
    return intersection / union if union > 0 else 0.0


def run_depth_loop(
    base_fn: BasePipelineFn,
    text: str,
    operation: str,
    context_bundle: Optional[ContextBundle],
    depth_plan: DepthPlan,
    logger: Optional[Any] = None
) -> Dict[str, Any]:
    """
    深度ループを実行
    
    Parameters
    ----------
    base_fn : BasePipelineFn
        ベースパイプライン関数
    text : str
        入力テキスト
    operation : str
        操作名
    context_bundle : Optional[ContextBundle]
        コンテキストバンドル
    depth_plan : DepthPlan
        深度プラン
    logger : Optional[Any]
        ロガー（ログ出力用、None の場合は出力しない）
    
    Returns
    -------
    Dict[str, Any]
        最終結果
    """
    current_text = text
    last_result: Optional[Dict[str, Any]] = None
    best_result: Optional[Dict[str, Any]] = None
    best_drift: Optional[float] = None
    
    for i in range(depth_plan.loops):
        # パイプラインを実行
        extra = {
            "loop_index": i,
            "total_loops": depth_plan.loops,
            "depth_mode": depth_plan.mode
        }
        
        if logger:
            logger.info(f"[DepthLoop] Starting loop {i+1}/{depth_plan.loops} (mode={depth_plan.mode})")
        
        try:
            result = base_fn(current_text, operation, context_bundle, extra)
        except Exception as e:
            # エラー時は前回の結果を返す（あれば）
            if logger:
                logger.warning(f"[DepthLoop] Loop {i+1}/{depth_plan.loops} failed: {e}")
            if best_result:
                return best_result
            raise
        
        # drift_score を取得
        drift_score = None
        if "drift_report" in result:
            drift_report = result["drift_report"]
            if isinstance(drift_report, dict):
                drift_score = drift_report.get("drift_score")
        elif "drift_score" in result:
            drift_score = result["drift_score"]
        elif "context_drift_score" in result:
            drift_score = result["context_drift_score"]
        
        # best_result を更新（drift_score が小さいほど良い）
        if drift_score is not None:
            if best_drift is None or drift_score < best_drift:
                best_result = result
                best_drift = drift_score
        elif best_result is None:
            # drift_score がない場合は最初の結果を best とする
            best_result = result
        
        # 早期終了チェック
        if depth_plan.allow_early_stop and i >= 1:
            # drift_score がしきい値以下なら早期終了
            if drift_score is not None and drift_score <= 0.15:
                if logger:
                    logger.info(f"[DepthLoop] early-stop triggered at loop {i+1}/{depth_plan.loops} (drift_score={drift_score:.3f})")
                return best_result if best_result else result
            
            # 前回の結果とテキストがほとんど変わっていない場合も早期終了
            if last_result:
                last_output = last_result.get("result", "")
                current_output = result.get("result", "")
                if last_output and current_output:
                    similarity = _text_similarity(last_output, current_output)
                    if similarity > 0.95:  # 95%以上類似している
                        if logger:
                            logger.info(f"[DepthLoop] early-stop triggered at loop {i+1}/{depth_plan.loops} (similarity={similarity:.3f})")
                        return best_result if best_result else result
        
        last_result = result
        
        # 次のループ用に current_text を更新
        # 前回の出力を入力に混ぜる
        result_text = result.get("result", "")
        if result_text and i < depth_plan.loops - 1:  # 最後のループでない場合
            current_text = f"{text}\n\n---\n前回のドラフト:\n{result_text}"
    
    # ループ終了後、best_result を返す
    return best_result if best_result else (last_result if last_result else {})

