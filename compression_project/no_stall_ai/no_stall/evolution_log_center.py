"""
evolution_log_center.py
Evolution Log Center - 進化ログ管理システム

AnswerPool + Flux Integrationの進化過程を記録・可視化
"""
from __future__ import annotations

import json
import logging
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
from collections import defaultdict

logger = logging.getLogger("evolution_log_center")


class EvolutionLogCenter:
    """
    Evolution Log Center
    
    進化ループ（AnswerPool + Flux Integration）の進化過程を記録
    """
    
    def __init__(self, log_file: Optional[Path] = None):
        """
        初期化
        
        Parameters
        ----------
        log_file : Path, optional
            ログファイルのパス（デフォルト: reports/evolution_log.jsonl）
        """
        if log_file is None:
            base = Path(__file__).resolve().parent.parent
            log_file = base / "reports" / "evolution_log.jsonl"
        
        self.log_file = Path(log_file)
        self.log_file.parent.mkdir(parents=True, exist_ok=True)
        
        # 世代カウンター（グローバル）
        self._generation_counter = 0
        self._load_generation_counter()
    
    def _load_generation_counter(self) -> None:
        """世代カウンターを読み込む"""
        try:
            if self.log_file.exists():
                # 最後のログから世代を取得
                with open(self.log_file, "r", encoding="utf-8") as f:
                    lines = f.readlines()
                    if lines:
                        for line in reversed(lines):
                            if line.strip():
                                try:
                                    event = json.loads(line)
                                    gen = event.get("generation", 0)
                                    if gen > self._generation_counter:
                                        self._generation_counter = gen
                                except Exception:
                                    continue
        except Exception as e:
            logger.debug(f"[EvolutionLogCenter] Failed to load generation counter: {e}")
    
    def log_integration(
        self,
        answer1: Dict[str, Any],
        answer2: Dict[str, Any],
        integrated_context: Dict[str, Any],
        next_mini: Optional[str] = None,
        outcome: Optional[str] = None,
        pollution_score: Optional[float] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        統合イベントを記録
        
        Parameters
        ----------
        answer1 : Dict[str, Any]
            1つ目の回答
        answer2 : Dict[str, Any]
            2つ目の回答
        integrated_context : Dict[str, Any]
            統合されたコンテキスト
        next_mini : str, optional
            次のMini ID
        outcome : str, optional
            結果（"success", "failure", "partial"）
        pollution_score : float, optional
            汚染スコア
        metadata : Dict[str, Any], optional
            追加メタデータ
        """
        self._generation_counter += 1
        
        # 回答情報を抽出
        answer1_info = {
            "id": answer1.get("mini_id", "unknown"),
            "service_type": answer1.get("service_type", "unknown"),
            "instance_id": answer1.get("instance_id", "unknown"),
            "confidence": answer1.get("confidence", 0.0),
            "elo": None  # ELOは後で補完可能
        }
        
        answer2_info = {
            "id": answer2.get("mini_id", "unknown"),
            "service_type": answer2.get("service_type", "unknown"),
            "instance_id": answer2.get("instance_id", "unknown"),
            "confidence": answer2.get("confidence", 0.0),
            "elo": None  # ELOは後で補完可能
        }
        
        # 統合情報を抽出
        integrated_summary = integrated_context.get("integrated_summary", "")
        key_points = integrated_context.get("key_points", [])
        pattern = integrated_context.get("pattern", {})
        
        event = {
            "event": "integration",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "generation": self._generation_counter,
            "answers": [answer1_info, answer2_info],
            "integrated_summary_length": len(integrated_summary),
            "key_points_count": len(key_points),
            "pattern_hash": pattern.get("pattern_hash", "unknown"),
            "pattern_success_rate": pattern.get("success_rate", 0.0),
            "pollution_score": pollution_score,
            "next_mini": next_mini,
            "outcome": outcome,
            "metadata": metadata or {}
        }
        
        self._write_event(event)
        
        logger.info(
            f"[EvolutionLogCenter] Logged integration: generation={self._generation_counter}, "
            f"answers=[{answer1_info['id']}, {answer2_info['id']}], "
            f"next_mini={next_mini}, outcome={outcome}"
        )
    
    def log_answer_pool_pick(
        self,
        answer1: Dict[str, Any],
        answer2: Dict[str, Any],
        elo_ratings: Optional[Dict[str, float]] = None,
        service_type: Optional[str] = None,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        AnswerPoolからの選択イベントを記録
        
        Parameters
        ----------
        answer1 : Dict[str, Any]
            1つ目の回答
        answer2 : Dict[str, Any]
            2つ目の回答
        elo_ratings : Dict[str, float], optional
            ELOレーティングマップ
        service_type : str, optional
            Service Typeフィルタ
        metadata : Dict[str, Any], optional
            追加メタデータ
        """
        answer1_info = {
            "id": answer1.get("mini_id", "unknown"),
            "service_type": answer1.get("service_type", "unknown"),
            "confidence": answer1.get("confidence", 0.0),
            "elo": elo_ratings.get(answer1.get("mini_id", "")) if elo_ratings else None
        }
        
        answer2_info = {
            "id": answer2.get("mini_id", "unknown"),
            "service_type": answer2.get("service_type", "unknown"),
            "confidence": answer2.get("confidence", 0.0),
            "elo": elo_ratings.get(answer2.get("mini_id", "")) if elo_ratings else None
        }
        
        event = {
            "event": "answer_pool_pick",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "answers": [answer1_info, answer2_info],
            "service_type_filter": service_type,
            "metadata": metadata or {}
        }
        
        self._write_event(event)
    
    def log_contamination_detected(
        self,
        answer: Dict[str, Any],
        contamination_score: float,
        metadata: Optional[Dict[str, Any]] = None
    ) -> None:
        """
        汚染検出イベントを記録
        
        Parameters
        ----------
        answer : Dict[str, Any]
            汚染が検出された回答
        contamination_score : float
            汚染スコア
        metadata : Dict[str, Any], optional
            追加メタデータ
        """
        event = {
            "event": "contamination_detected",
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "answer_id": answer.get("mini_id", "unknown"),
            "contamination_score": contamination_score,
            "metadata": metadata or {}
        }
        
        self._write_event(event)
        
        logger.warning(
            f"[EvolutionLogCenter] Contamination detected: "
            f"answer_id={answer.get('mini_id')}, score={contamination_score:.2f}"
        )
    
    def _write_event(self, event: Dict[str, Any]) -> None:
        """イベントをログファイルに書き込む"""
        try:
            with open(self.log_file, "a", encoding="utf-8") as f:
                f.write(json.dumps(event, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.error(f"[EvolutionLogCenter] Failed to write event: {e}")
    
    def load_events(
        self,
        limit: Optional[int] = None,
        event_type: Optional[str] = None,
        generation_min: Optional[int] = None,
        generation_max: Optional[int] = None
    ) -> List[Dict[str, Any]]:
        """
        イベントを読み込む
        
        Parameters
        ----------
        limit : int, optional
            最大取得数
        event_type : str, optional
            イベント種別でフィルタ
        generation_min : int, optional
            最小世代
        generation_max : int, optional
            最大世代
        
        Returns
        -------
        List[Dict[str, Any]]
            イベントリスト
        """
        if not self.log_file.exists():
            return []
        
        events = []
        try:
            with open(self.log_file, "r", encoding="utf-8") as f:
                for line in f:
                    if not line.strip():
                        continue
                    try:
                        event = json.loads(line)
                        
                        # フィルタ
                        if event_type and event.get("event") != event_type:
                            continue
                        
                        gen = event.get("generation", 0)
                        if generation_min is not None and gen < generation_min:
                            continue
                        if generation_max is not None and gen > generation_max:
                            continue
                        
                        events.append(event)
                    except Exception:
                        continue
        except Exception as e:
            logger.error(f"[EvolutionLogCenter] Failed to load events: {e}")
            return []
        
        # 時系列でソート
        events.sort(key=lambda x: x.get("timestamp", ""))
        
        if limit:
            events = events[-limit:]
        
        return events
    
    def get_statistics(
        self,
        window_generations: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        統計情報を取得
        
        Parameters
        ----------
        window_generations : int, optional
            集計対象の世代数（Noneの場合は全世代）
        
        Returns
        -------
        Dict[str, Any]
            統計情報
        """
        events = self.load_events()
        
        if window_generations:
            max_gen = max((e.get("generation", 0) for e in events), default=0)
            min_gen = max(0, max_gen - window_generations)
            events = [e for e in events if e.get("generation", 0) >= min_gen]
        
        # 統合イベントのみを集計
        integration_events = [e for e in events if e.get("event") == "integration"]
        
        if not integration_events:
            return {
                "total_generations": 0,
                "total_integrations": 0,
                "success_rate": 0.0,
                "avg_pollution_score": 0.0,
                "top_minis": [],
                "pattern_usage": {}
            }
        
        # 成功率
        outcomes = [e.get("outcome") for e in integration_events]
        success_count = sum(1 for o in outcomes if o == "success")
        success_rate = success_count / len(outcomes) if outcomes else 0.0
        
        # 平均汚染スコア
        pollution_scores = [e.get("pollution_score") for e in integration_events if e.get("pollution_score") is not None]
        avg_pollution = sum(pollution_scores) / len(pollution_scores) if pollution_scores else 0.0
        
        # よく選ばれているMini
        mini_counts = defaultdict(int)
        for e in integration_events:
            for answer in e.get("answers", []):
                mini_id = answer.get("id", "unknown")
                mini_counts[mini_id] += 1
        
        top_minis = sorted(mini_counts.items(), key=lambda x: x[1], reverse=True)[:10]
        
        # パターン使用状況
        pattern_usage = defaultdict(int)
        for e in integration_events:
            pattern_hash = e.get("pattern_hash", "unknown")
            if pattern_hash != "unknown":
                pattern_usage[pattern_hash] += 1
        
        return {
            "total_generations": max((e.get("generation", 0) for e in events), default=0),
            "total_integrations": len(integration_events),
            "success_rate": success_rate,
            "avg_pollution_score": avg_pollution,
            "top_minis": [{"mini_id": k, "count": v} for k, v in top_minis],
            "pattern_usage": dict(pattern_usage)
        }


# グローバルインスタンス
_evolution_log_center: Optional[EvolutionLogCenter] = None


def get_evolution_log_center() -> EvolutionLogCenter:
    """EvolutionLogCenterインスタンスを取得（シングルトン）"""
    global _evolution_log_center
    if _evolution_log_center is None:
        _evolution_log_center = EvolutionLogCenter()
    return _evolution_log_center




