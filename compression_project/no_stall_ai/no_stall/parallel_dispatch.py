"""
parallel_dispatch.py
ParallelDispatcher - AI Judge層の並列ディスパッチャー

複数のMiniを並列実行し、AI Judge Miniによる評価で最適な結果を選択する。
"""

import json
import logging
import time
from pathlib import Path
from typing import Dict, Any, Optional, List, Tuple
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import requests

logger = logging.getLogger("commander.parallel")


class ParallelDispatcher:
    """
    並列ディスパッチャー
    
    複数のMiniを並列実行し、AI Judge Miniによる評価で最適な結果を選択する。
    """
    
    def __init__(
        self,
        hub_api_url: str = "http://127.0.0.1:8100",
        top_k: int = 2,
        timeout_sec: int = 45,
        min_candidates: int = 2,
        log_dir: str = "reports/parallel_runs",
        ai_judge_enabled: bool = True,
        judge_mini_id: str = "mini_judge_parallel",
        judge_weight: float = 0.7,
        lineage_scores_path: str = "no_stall/research/evolution_predictor_scores.jsonl",
        lineage_factor: float = 0.05,
        lineage_config_path: str = "no_stall/config/driver_lineage_config.json",
    ):
        """
        Parameters
        ----------
        hub_api_url : str
            Hub APIのURL
        top_k : int
            並列実行するMini数
        timeout_sec : int
            タイムアウト（秒）
        min_candidates : int
            最小候補数
        log_dir : str
            ログディレクトリ
        ai_judge_enabled : bool
            AI Judgeを有効にするか
        judge_mini_id : str
            Judge MiniのID
        judge_weight : float
            Judgeスコアの重み（0.0-1.0）
        """
        self.hub_api_url = hub_api_url
        self.top_k = top_k
        self.timeout_sec = timeout_sec
        self.min_candidates = min_candidates
        self.log_dir = Path(log_dir)
        self.ai_judge_enabled = ai_judge_enabled
        self.judge_mini_id = judge_mini_id
        self.judge_weight = judge_weight
        self.lineage_scores_path = Path(lineage_scores_path)
        self.lineage_factor = lineage_factor
        self.lineage_config_path = Path(lineage_config_path)
        self._load_lineage_runtime_config()
        self.lineage_scores_cache = self._load_lineage_scores(self.lineage_scores_path)
        
        # ログディレクトリを作成
        self.log_dir.mkdir(parents=True, exist_ok=True)
        
        logger.info(
            f"ParallelDispatcher initialized: top_k={top_k}, "
            f"timeout={timeout_sec}s, judge_enabled={ai_judge_enabled}"
        )

    def _load_lineage_runtime_config(self) -> None:
        """driver_lineage_config.json があれば lineage_factor を上書きする。"""
        if not self.lineage_config_path.exists():
            return
        try:
            with self.lineage_config_path.open("r", encoding="utf-8") as f:
                payload = json.load(f)
            cfg_factor = float(payload.get("lineage_factor", self.lineage_factor))
            self.lineage_factor = self._clamp_score(cfg_factor, 0.0, 0.2)
        except Exception as e:
            logger.warning(f"[ParallelDispatch] Failed to load lineage config: {e}")

    def _load_lineage_scores(self, path: Path) -> Dict[str, float]:
        """PredictorのJSONLからlineage_scoreを読み込む。"""
        scores: Dict[str, float] = {}
        if not path.exists():
            return scores
        try:
            with path.open("r", encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except json.JSONDecodeError:
                        continue
                    node_id = str(obj.get("node_id", "")).strip()
                    label = str(obj.get("label", "")).strip()
                    score = float(obj.get("lineage_score", 0.0))
                    if node_id:
                        scores[node_id] = score
                    if label:
                        scores[label] = score
        except Exception as e:
            logger.warning(f"[ParallelDispatch] Failed to load lineage scores: {e}")
        return scores

    def _get_lineage_score(self, candidate_id: str) -> float:
        """候補IDに紐づくlineage_scoreを返す。見つからない場合は0.0。"""
        if not candidate_id:
            return 0.0
        try:
            if candidate_id in self.lineage_scores_cache:
                return float(self.lineage_scores_cache[candidate_id])
            fallback_keys = (
                candidate_id.split(":")[-1],
                f"file:{candidate_id}",
                f"archive:{candidate_id}",
            )
            for key in fallback_keys:
                if key in self.lineage_scores_cache:
                    return float(self.lineage_scores_cache[key])
        except Exception:
            return 0.0
        return 0.0
    
    def dispatch(
        self,
        text: str,
        operation: str,
        candidates: List[Tuple[str, Dict[str, Any]]],
        skill_tag: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        並列ディスパッチを実行
        
        Parameters
        ----------
        text : str
            入力テキスト
        operation : str
            操作名
        candidates : List[Tuple[str, Dict[str, Any]]]
            (mini_id, mini_info) のリスト
        skill_tag : str, optional
            スキルタグ
        
        Returns
        -------
        Dict[str, Any]
            ディスパッチ結果
        """
        start_time = time.time()
        
        if len(candidates) < self.min_candidates:
            return {
                "status": "error",
                "message": f"Insufficient candidates: {len(candidates)} < {self.min_candidates}",
            }
        
        # 並列実行
        results = self._execute_parallel(text, operation, candidates)
        
        # スコアリング（統合版）
        scored_results = self._score_results(results, text, operation, skill_tag)
        
        # 統合スコアでソート
        scored_results.sort(key=lambda x: x["final_score"], reverse=True)
        
        # Winnerを決定
        winner = scored_results[0] if scored_results else None
        
        elapsed_ms = (time.time() - start_time) * 1000.0
        
        # ログを保存
        log_entry = self._create_log_entry(
            text, operation, skill_tag, candidates, scored_results, winner, elapsed_ms
        )
        self._save_log(log_entry)
        
        if not winner:
            return {
                "status": "error",
                "message": "No successful results",
                "results": results,
            }
        
        return {
            "status": "ok",
            "operation": operation,
            "result": winner["result"],
            "winner_mini_id": winner["mini_id"],
            "final_score": winner["final_score"],
            "base_score": winner["base_score"],
            "judge_score": winner.get("judge_score"),
            "_parallel": {
                "candidates": len(candidates),
                "success": len([r for r in results if r.get("success")]),
                "winner": winner["mini_id"],
                "elapsed_ms": elapsed_ms,
                "all_scores": [
                    {
                        "mini_id": r["mini_id"],
                        "base_score": r["base_score"],
                        "judge_score": r.get("judge_score"),
                        "lineage_score": r.get("lineage_score", 0.0),
                        "final_score": r["final_score"],
                    }
                    for r in scored_results
                ],
            },
        }
    
    def _execute_parallel(
        self,
        text: str,
        operation: str,
        candidates: List[Tuple[str, Dict[str, Any]]],
    ) -> List[Dict[str, Any]]:
        """
        並列実行
        
        Parameters
        ----------
        text : str
            入力テキスト
        operation : str
            操作名
        candidates : List[Tuple[str, Dict[str, Any]]]
            (mini_id, mini_info) のリスト
        
        Returns
        -------
        List[Dict[str, Any]]
            実行結果のリスト
        """
        results = []
        
        def _call_mini(mini_id: str, mini_info: Dict[str, Any]) -> Dict[str, Any]:
            """Miniを呼び出す"""
            start_time = time.time()
            try:
                url = f"{self.hub_api_url}/api/minis/task"
                task_req = {
                    "mini_id": mini_id,
                    "task": "commit",
                    "params": {
                        "operation": operation,
                        "content": text,
                    },
                }
                resp = requests.post(url, json=task_req, timeout=self.timeout_sec)
                resp.encoding = "utf-8"  # UTF-8エンコーディングを明示的に設定
                resp.raise_for_status()
                data = resp.json()
                elapsed_ms = (time.time() - start_time) * 1000.0
                return {
                    "mini_id": mini_id,
                    "success": data.get("status") == "ok",
                    "result": data.get("result") or data.get("data") or "",
                    "response": data,
                    "elapsed_ms": elapsed_ms,
                }
            except Exception as e:
                elapsed_ms = (time.time() - start_time) * 1000.0
                logger.error(f"[ParallelDispatch] Mini '{mini_id}' failed: {e}")
                return {
                    "mini_id": mini_id,
                    "success": False,
                    "result": "",
                    "response": {"status": "error", "message": str(e)},
                    "elapsed_ms": elapsed_ms,
                }
        
        with ThreadPoolExecutor(max_workers=len(candidates)) as executor:
            futures = {
                executor.submit(_call_mini, mini_id, mini_info): mini_id
                for mini_id, mini_info in candidates
            }
            
            for future in as_completed(futures):
                result = future.result()
                results.append(result)
        
        return results
    
    def _get_judge_weight(self, skill_tag: Optional[str]) -> float:
        """
        skill_tagに基づいてJudge重みを取得
        
        Parameters
        ----------
        skill_tag : str, optional
            スキルタグ
        
        Returns
        -------
        float
            Judge重み
        """
        if skill_tag == "summarize":
            return 0.30
        elif skill_tag == "code_patch":
            return 0.45
        elif skill_tag == "deepthink":
            return 0.55
        else:
            return 0.35  # デフォルト
    
    def _check_content_quality(self, content: str) -> float:
        """
        コンテンツ品質のヒューリスティックチェック
        
        Parameters
        ----------
        content : str
            コンテンツ
        
        Returns
        -------
        float
            ペナルティ値（0.0以上）
        """
        penalty = 0.0
        
        # 短すぎるコンテンツのペナルティ
        if len(content) < 5:
            penalty += 0.3
        
        # エラーマーカーのペナルティ
        trigger_words = ["error", "exception", "traceback", "undefined"]
        content_lower = content.lower()
        if any(word in content_lower for word in trigger_words):
            penalty += 0.25
        
        return penalty
    
    def _clamp_score(self, score: float, min_val: float = -1.0, max_val: float = 1.2) -> float:
        """
        スコアをクランプ
        
        Parameters
        ----------
        score : float
            スコア
        min_val : float
            最小値
        max_val : float
            最大値
        
        Returns
        -------
        float
            クランプされたスコア
        """
        return max(min_val, min(max_val, score))
    
    def _score_results(
        self,
        results: List[Dict[str, Any]],
        text: str,
        operation: str,
        skill_tag: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        スコアリング（統合版）
        
        ① Base Score: latency & length penalty
        ② Judge-aware Unified Score: Judgeスコアと統合
        ③ DeepSeek Worker Adjustment: DeepSeek Workerに小さなバイアス
        ④ Content Quality Heuristics: コンテンツ品質チェック
        
        Parameters
        ----------
        results : List[Dict[str, Any]]
            実行結果のリスト
        text : str
            入力テキスト
        operation : str
            操作名
        skill_tag : str, optional
            スキルタグ
        
        Returns
        -------
        List[Dict[str, Any]]
            スコア付き結果のリスト
        """
        scored = []
        
        # Judgeスコアを取得（有効な場合）
        judge_scores = {}
        if self.ai_judge_enabled:
            judge_scores = self._call_judge_mini(text, operation, results)
        
        # skill_tagに基づくJudge重みを取得
        judge_weight = self._get_judge_weight(skill_tag) if self.ai_judge_enabled else 0.0
        
        for r in results:
            if not r.get("success"):
                scored.append({
                    **r,
                    "base_score": 0.0,
                    "final_score": 0.0,
                    "latency": r.get("elapsed_ms", 0.0) / 1000.0 if r.get("elapsed_ms") else 0.0,
                })
                continue
            
            result_text = str(r.get("result", ""))
            latency_sec = r.get("elapsed_ms", 0.0) / 1000.0 if r.get("elapsed_ms") else 0.0
            
            # ==========================================
            # ① Base Score
            # ==========================================
            base_score = 1.0
            
            # Latency penalty: min(latency_sec / 8.0, 0.6)
            latency_penalty = min(latency_sec / 8.0, 0.6)
            base_score -= latency_penalty
            
            # Length penalty（簡易版：長さが適切でない場合にペナルティ）
            length_penalty = 0.0
            if len(result_text) < 50:
                length_penalty = (50 - len(result_text)) / 50.0 * 0.2
            elif len(result_text) > 2000:
                length_penalty = min((len(result_text) - 2000) / 2000.0 * 0.2, 0.2)
            base_score -= length_penalty
            
            # Content quality heuristics
            quality_penalty = self._check_content_quality(result_text)
            base_score -= quality_penalty
            
            # Base scoreをクランプ
            base_score = self._clamp_score(base_score, -1.0, 1.0)
            
            # ==========================================
            # ② Judge-aware Unified Score
            # ==========================================
            final_score = base_score
            
            if self.ai_judge_enabled and judge_weight > 0.0:
                judge_score = judge_scores.get(r["mini_id"], 0.5)  # デフォルト0.5
                final_score = (
                    base_score * (1.0 - judge_weight) +
                    judge_score * judge_weight
                )
            else:
                final_score = base_score
            
            # ==========================================
            # ③ DeepSeek Worker Adjustment
            # ==========================================
            if r["mini_id"].startswith("deepseek_worker_"):
                final_score += 0.03  # 小さな正のバイアス

            # ==========================================
            # ④ Evolution Lineage Tie-breaker（微弱補正）
            # ==========================================
            lineage_score = 0.0
            try:
                lineage_score = self._get_lineage_score(r.get("mini_id", ""))
                final_score += self.lineage_factor * lineage_score
            except Exception:
                lineage_score = 0.0
            
            # Final scoreをクランプ（DeepSeek調整後は上限1.2まで許可）
            final_score = self._clamp_score(final_score, -1.0, 1.2)
            
            scored.append({
                **r,
                "base_score": base_score,
                "final_score": final_score,
                "latency": latency_sec,
                "judge_score": judge_scores.get(r["mini_id"]) if self.ai_judge_enabled else None,
                "lineage_score": lineage_score,
            })
        
        return scored
    
    def _compute_base_scores(self, results: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        ベーススコアを計算（後方互換性のため保持、非推奨）
        
        Parameters
        ----------
        results : List[Dict[str, Any]]
            実行結果のリスト
        
        Returns
        -------
        List[Dict[str, Any]]
            スコア付き結果のリスト
        """
        # 後方互換性のため、_score_results()を呼び出す
        return self._score_results(results, "", "", None)
    
    def _apply_ai_judge(
        self,
        text: str,
        operation: str,
        scored_results: List[Dict[str, Any]],
    ) -> List[Dict[str, Any]]:
        """
        AI Judgeによる評価を適用
        
        Parameters
        ----------
        text : str
            入力テキスト
        operation : str
            操作名
        scored_results : List[Dict[str, Any]]
            スコア付き結果のリスト
        
        Returns
        -------
        List[Dict[str, Any]]
            Judgeスコアが追加された結果のリスト
        """
        if not scored_results:
            return scored_results
        
        # Judge Miniを呼び出す
        judge_scores = self._call_judge_mini(text, operation, scored_results)
        
        # Judgeスコアを統合
        for i, result in enumerate(scored_results):
            judge_score = judge_scores.get(result["mini_id"], 0.5)  # デフォルト0.5
            result["judge_score"] = judge_score
            
            # 統合スコア = base_score + judge_weight * judge_score
            result["final_score"] = (
                result["base_score"] * (1.0 - self.judge_weight) +
                judge_score * self.judge_weight
            )
        
        return scored_results
    
    def _call_judge_mini(
        self,
        text: str,
        operation: str,
        results: List[Dict[str, Any]],
    ) -> Dict[str, float]:
        """
        Judge Miniを呼び出してスコアを取得
        
        Parameters
        ----------
        text : str
            入力テキスト
        operation : str
            操作名
        results : List[Dict[str, Any]]
            評価対象の結果リスト
        
        Returns
        -------
        Dict[str, float]
            mini_id -> judge_score のマッピング
        """
        try:
            url = f"{self.hub_api_url}/api/minis/task"
            task_req = {
                "mini_id": self.judge_mini_id,
                "task": "judge",
                "params": {
                    "text": text,
                    "operation": operation,
                    "candidates": [
                        {
                            "mini_id": r["mini_id"],
                            "result": r.get("result", ""),
                        }
                        for r in results
                        if r.get("success")
                    ],
                },
            }
            resp = requests.post(url, json=task_req, timeout=self.timeout_sec)
            resp.encoding = "utf-8"  # UTF-8エンコーディングを明示的に設定
            resp.raise_for_status()
            data = resp.json()
            
            if data.get("status") == "ok":
                result_data = data.get("result", {})
                if isinstance(result_data, dict):
                    scores = result_data.get("scores", {})
                else:
                    scores = {}
                return scores
            else:
                logger.warning(f"Judge Mini returned error: {data.get('message')}")
                return {}
        except Exception as e:
            logger.error(f"Failed to call Judge Mini: {e}")
            return {}
    
    def _create_log_entry(
        self,
        text: str,
        operation: str,
        skill_tag: Optional[str],
        candidates: List[Tuple[str, Dict[str, Any]]],
        scored_results: List[Dict[str, Any]],
        winner: Optional[Dict[str, Any]],
        elapsed_ms: float,
    ) -> Dict[str, Any]:
        """
        ログエントリを作成
        
        Parameters
        ----------
        text : str
            入力テキスト
        operation : str
            操作名
        skill_tag : str, optional
            スキルタグ
        candidates : List[Tuple[str, Dict[str, Any]]]
            候補リスト
        scored_results : List[Dict[str, Any]]
            スコア付き結果
        winner : Dict[str, Any], optional
            勝者
        elapsed_ms : float
            経過時間（ミリ秒）
        
        Returns
        -------
        Dict[str, Any]
            ログエントリ
        """
        return {
            "timestamp": datetime.now().isoformat(),
            "text_length": len(text),
            "operation": operation,
            "skill_tag": skill_tag,
            "candidates": [mini_id for mini_id, _ in candidates],
            "results": [
                {
                    "mini_id": r["mini_id"],
                    "success": r.get("success"),
                    "base_score": r.get("base_score"),
                    "judge_score": r.get("judge_score"),
                    "lineage_score": r.get("lineage_score"),
                    "final_score": r.get("final_score"),
                }
                for r in scored_results
            ],
            "winner": {
                "mini_id": winner["mini_id"] if winner else None,
                "final_score": winner.get("final_score") if winner else None,
            },
            "elapsed_ms": elapsed_ms,
        }
    
    def _save_log(self, log_entry: Dict[str, Any]) -> None:
        """
        ログを保存
        
        Parameters
        ----------
        log_entry : Dict[str, Any]
            ログエントリ
        """
        try:
            log_file = self.log_dir / f"parallel_{datetime.now().strftime('%Y%m%d')}.jsonl"
            with open(log_file, "a", encoding="utf-8") as f:
                json.dump(log_entry, f, ensure_ascii=False)
                f.write("\n")
        except Exception as e:
            logger.error(f"Failed to save parallel log: {e}")

