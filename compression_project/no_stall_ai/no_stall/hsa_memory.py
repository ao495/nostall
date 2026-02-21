"""
hsa_memory.py
Hierarchical Sparse Attention Memory - 階層的スパースアテンション記憶

NoStall の長期記憶システム
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional
from datetime import datetime, timedelta
from pathlib import Path
from collections import defaultdict
import json
import logging
import statistics

logger = logging.getLogger("hsa_memory")


class DetailedMemory:
    """
    下層：詳細記憶
    
    個別ループログ、ステップ履歴、Self-Check 結果
    """
    
    def __init__(self, storage_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        storage_dir : Optional[Path]
            ストレージディレクトリ
        """
        if storage_dir is None:
            base = Path(__file__).resolve().parent.parent
            storage_dir = base / "logs" / "hsa" / "detailed"
        
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
    
    def store_loop(self, loop_data: Dict[str, Any]) -> None:
        """
        ループログを保存
        
        Parameters
        ----------
        loop_data : Dict[str, Any]
            ループデータ
        """
        loop_id = loop_data.get("loop_id", "unknown")
        timestamp = datetime.now().strftime("%Y%m%d")
        file_path = self.storage_dir / f"loops_{timestamp}.jsonl"
        
        try:
            with open(file_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(loop_data, ensure_ascii=False) + "\n")
        except Exception as e:
            logger.error(f"[DetailedMemory] Failed to store loop {loop_id}: {e}")
    
    def get_recent_loops(
        self,
        task_type: Optional[str] = None,
        limit: int = 100,
        days: int = 7,
    ) -> List[Dict[str, Any]]:
        """
        最近のループを取得
        
        Parameters
        ----------
        task_type : Optional[str]
            タスクタイプ（フィルタ用）
        limit : int
            取得件数
        days : int
            過去何日分を取得するか
        
        Returns
        -------
        List[Dict[str, Any]]
            ループデータのリスト
        """
        loops = []
        cutoff_date = datetime.now() - timedelta(days=days)
        
        # 最近のファイルを読み込む
        for i in range(days):
            date = (datetime.now() - timedelta(days=i)).strftime("%Y%m%d")
            file_path = self.storage_dir / f"loops_{date}.jsonl"
            
            if file_path.exists():
                try:
                    with open(file_path, "r", encoding="utf-8") as f:
                        for line in f:
                            if line.strip():
                                loop = json.loads(line)
                                if task_type is None or loop.get("task_type") == task_type:
                                    loops.append(loop)
                except Exception as e:
                    logger.error(f"[DetailedMemory] Failed to read {file_path}: {e}")
        
        # 日時でソート（新しい順）
        loops.sort(key=lambda x: x.get("started_at", ""), reverse=True)
        
        return loops[:limit]


class AggregatedMemory:
    """
    中層：集約記憶
    
    日次/週次サマリ、Pattern 統計、タスクタイプ別統計
    """
    
    def __init__(self, storage_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        storage_dir : Optional[Path]
            ストレージディレクトリ
        """
        if storage_dir is None:
            base = Path(__file__).resolve().parent.parent
            storage_dir = base / "logs" / "hsa" / "aggregated"
        
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
    
    def aggregate_daily(self, date: str) -> Dict[str, Any]:
        """
        日次サマリを生成
        
        Parameters
        ----------
        date : str
            日付（YYYYMMDD）
        
        Returns
        -------
        Dict[str, Any]
            日次サマリ
        """
        # 詳細記憶からデータを取得
        detailed = DetailedMemory()
        loops = detailed.get_recent_loops(days=1)
        
        # 集約
        summary = {
            "date": date,
            "total_loops": len(loops),
            "successful_loops": sum(1 for l in loops if l.get("status") == "done"),
            "task_type_stats": defaultdict(lambda: {"count": 0, "successful": 0}),
            "mini_usage": defaultdict(int),
            "pattern_usage": defaultdict(int),
        }
        
        for loop in loops:
            task_type = loop.get("task_type", "unknown")
            summary["task_type_stats"][task_type]["count"] += 1
            if loop.get("status") == "done":
                summary["task_type_stats"][task_type]["successful"] += 1
            
            # Mini 使用状況
            steps = loop.get("steps", [])
            for step in steps:
                mini = step.get("mini", "unknown")
                summary["mini_usage"][mini] += 1
            
            # Pattern 使用状況
            for step in steps:
                if step.get("pattern_applied"):
                    pattern_hash = step.get("pattern_hash", "unknown")
                    summary["pattern_usage"][pattern_hash] += 1
        
        # ファイルに保存
        file_path = self.storage_dir / f"daily_{date}.json"
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(summary, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"[AggregatedMemory] Failed to save daily summary: {e}")
        
        return summary
    
    def aggregate_weekly(self, week: str) -> Dict[str, Any]:
        """
        週次サマリを生成
        
        Parameters
        ----------
        week : str
            週（YYYY-WW形式）
        
        Returns
        -------
        Dict[str, Any]
            週次サマリ
        """
        # 日次サマリを集約
        summary = {
            "week": week,
            "daily_summaries": [],
            "total_loops": 0,
            "successful_loops": 0,
            "task_type_trends": defaultdict(list),
            "mini_trends": defaultdict(list),
        }
        
        # 過去7日分の日次サマリを読み込む
        for i in range(7):
            date = (datetime.now() - timedelta(days=i)).strftime("%Y%m%d")
            daily_file = self.storage_dir / f"daily_{date}.json"
            
            if daily_file.exists():
                try:
                    with open(daily_file, "r", encoding="utf-8") as f:
                        daily = json.load(f)
                        summary["daily_summaries"].append(daily)
                        summary["total_loops"] += daily.get("total_loops", 0)
                        summary["successful_loops"] += daily.get("successful_loops", 0)
                except Exception as e:
                    logger.error(f"[AggregatedMemory] Failed to read {daily_file}: {e}")
        
        # ファイルに保存
        file_path = self.storage_dir / f"weekly_{week}.json"
        try:
            with open(file_path, "w", encoding="utf-8") as f:
                json.dump(summary, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.error(f"[AggregatedMemory] Failed to save weekly summary: {e}")
        
        return summary
    
    def get_pattern_stats(self, pattern_hash: str) -> Dict[str, Any]:
        """
        パターン統計を取得
        
        Parameters
        ----------
        pattern_hash : str
            パターンハッシュ
        
        Returns
        -------
        Dict[str, Any]
            パターン統計
        """
        # 日次サマリから集計
        stats = {
            "pattern_hash": pattern_hash,
            "usage_count": 0,
            "usage_dates": [],
            "task_types": set(),
        }
        
        for i in range(30):  # 過去30日分
            date = (datetime.now() - timedelta(days=i)).strftime("%Y%m%d")
            daily_file = self.storage_dir / f"daily_{date}.json"
            
            if daily_file.exists():
                try:
                    with open(daily_file, "r", encoding="utf-8") as f:
                        daily = json.load(f)
                        pattern_usage = daily.get("pattern_usage", {})
                        if pattern_hash in pattern_usage:
                            stats["usage_count"] += pattern_usage[pattern_hash]
                            stats["usage_dates"].append(date)
                except Exception as e:
                    logger.error(f"[AggregatedMemory] Failed to read {daily_file}: {e}")
        
        return stats


class MetaMemory:
    """
    上層：メタ記憶
    
    Mini パフォーマンストレンド、Pattern 寿命、OS 成長曲線
    """
    
    def __init__(self, storage_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        storage_dir : Optional[Path]
            ストレージディレクトリ
        """
        if storage_dir is None:
            base = Path(__file__).resolve().parent.parent
            storage_dir = base / "logs" / "hsa" / "meta"
        
        self.storage_dir = Path(storage_dir)
        self.storage_dir.mkdir(parents=True, exist_ok=True)
    
    def get_mini_trend(
        self,
        mini_name: str,
        days: int = 30,
    ) -> Dict[str, Any]:
        """
        Mini のパフォーマンストレンドを取得
        
        Parameters
        ----------
        mini_name : str
            Mini 名
        days : int
            過去何日分を取得するか
        
        Returns
        -------
        Dict[str, Any]
            トレンド情報
        """
        aggregated = AggregatedMemory()
        
        trend = {
            "mini_name": mini_name,
            "usage_counts": [],
            "success_rates": [],
            "dates": [],
        }
        
        for i in range(days):
            date = (datetime.now() - timedelta(days=i)).strftime("%Y%m%d")
            daily_file = aggregated.storage_dir / f"daily_{date}.json"
            
            if daily_file.exists():
                try:
                    with open(daily_file, "r", encoding="utf-8") as f:
                        daily = json.load(f)
                        mini_usage = daily.get("mini_usage", {})
                        usage_count = mini_usage.get(mini_name, 0)
                        
                        trend["usage_counts"].append(usage_count)
                        trend["dates"].append(date)
                except Exception as e:
                    logger.error(f"[MetaMemory] Failed to read {daily_file}: {e}")
        
        # トレンドを計算
        if trend["usage_counts"]:
            trend["avg_usage"] = statistics.mean(trend["usage_counts"])
            trend["trend_direction"] = (
                "increasing" if trend["usage_counts"][0] > trend["usage_counts"][-1]
                else "decreasing" if trend["usage_counts"][0] < trend["usage_counts"][-1]
                else "stable"
            )
        
        return trend
    
    def get_pattern_lifespan(self, pattern_hash: str) -> Dict[str, Any]:
        """
        パターンの寿命情報を取得
        
        Parameters
        ----------
        pattern_hash : str
            パターンハッシュ
        
        Returns
        -------
        Dict[str, Any]
            寿命情報
        """
        aggregated = AggregatedMemory()
        pattern_stats = aggregated.get_pattern_stats(pattern_hash)
        
        lifespan = {
            "pattern_hash": pattern_hash,
            "first_seen": None,
            "last_seen": None,
            "total_usage": pattern_stats.get("usage_count", 0),
            "lifespan_days": 0,
            "status": "active",  # active, decaying, retired
        }
        
        usage_dates = pattern_stats.get("usage_dates", [])
        if usage_dates:
            lifespan["first_seen"] = min(usage_dates)
            lifespan["last_seen"] = max(usage_dates)
            
            # 寿命を計算
            first = datetime.strptime(lifespan["first_seen"], "%Y%m%d")
            last = datetime.strptime(lifespan["last_seen"], "%Y%m%d")
            lifespan["lifespan_days"] = (last - first).days
            
            # 最近の使用状況からステータスを判定
            recent_days = 7
            recent_usage = sum(
                1 for date in usage_dates
                if (datetime.now() - datetime.strptime(date, "%Y%m%d")).days <= recent_days
            )
            
            if recent_usage == 0:
                lifespan["status"] = "retired"
            elif recent_usage < lifespan["total_usage"] / 10:
                lifespan["status"] = "decaying"
        
        return lifespan
    
    def get_os_growth_curve(self, metric: str = "success_rate") -> Dict[str, Any]:
        """
        OS 全体の成長曲線を取得
        
        Parameters
        ----------
        metric : str
            メトリクス（"success_rate", "pattern_count", "mini_experience"）
        
        Returns
        -------
        Dict[str, Any]
            成長曲線データ
        """
        aggregated = AggregatedMemory()
        
        curve = {
            "metric": metric,
            "values": [],
            "dates": [],
        }
        
        for i in range(30):  # 過去30日分
            date = (datetime.now() - timedelta(days=i)).strftime("%Y%m%d")
            daily_file = aggregated.storage_dir / f"daily_{date}.json"
            
            if daily_file.exists():
                try:
                    with open(daily_file, "r", encoding="utf-8") as f:
                        daily = json.load(f)
                        
                        if metric == "success_rate":
                            total = daily.get("total_loops", 0)
                            successful = daily.get("successful_loops", 0)
                            value = (successful / total * 100) if total > 0 else 0.0
                        elif metric == "pattern_count":
                            value = len(daily.get("pattern_usage", {}))
                        else:
                            value = 0.0
                        
                        curve["values"].append(value)
                        curve["dates"].append(date)
                except Exception as e:
                    logger.error(f"[MetaMemory] Failed to read {daily_file}: {e}")
        
        # 成長率を計算
        if len(curve["values"]) >= 2:
            first_value = curve["values"][-1]  # 最も古い値
            last_value = curve["values"][0]  # 最も新しい値
            if first_value > 0:
                curve["growth_rate"] = ((last_value - first_value) / first_value) * 100
            else:
                curve["growth_rate"] = 0.0
        
        return curve


class HSAMemory:
    """
    Hierarchical Sparse Attention Memory
    
    階層的スパースアテンション記憶システム
    """
    
    def __init__(self):
        self.lower_layer = DetailedMemory()
        self.middle_layer = AggregatedMemory()
        self.upper_layer = MetaMemory()
        self._auto_aggregate = True  # 自動集約を有効化
    
    def query(
        self,
        query: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        階層的にクエリを実行
        
        Parameters
        ----------
        query : Dict[str, Any]
            クエリ
            {
                "type": "mini_trend" | "pattern_lifespan" | "os_growth" | "recent_loops",
                "params": {...},
            }
        
        Returns
        -------
        Dict[str, Any]
            クエリ結果
        """
        query_type = query.get("type", "recent_loops")
        params = query.get("params", {})
        
        if query_type == "mini_trend":
            return self.upper_layer.get_mini_trend(
                mini_name=params.get("mini_name", ""),
                days=params.get("days", 30),
            )
        elif query_type == "pattern_lifespan":
            return self.upper_layer.get_pattern_lifespan(
                pattern_hash=params.get("pattern_hash", ""),
            )
        elif query_type == "os_growth":
            return self.upper_layer.get_os_growth_curve(
                metric=params.get("metric", "success_rate"),
            )
        elif query_type == "recent_loops":
            return {
                "loops": self.lower_layer.get_recent_loops(
                    task_type=params.get("task_type"),
                    limit=params.get("limit", 100),
                    days=params.get("days", 7),
                ),
            }
        else:
            return {"error": f"Unknown query type: {query_type}"}
    
    def append_event(
        self,
        task_type: str,
        mini_sequence: List[str],
        success: bool,
        patterns_used: Optional[List[str]] = None,
        self_correct_stats: Optional[Dict[str, Any]] = None,
        duration_ms: float = 0.0,
        loop_id: Optional[str] = None,
        **kwargs,
    ) -> None:
        """
        イベントを追加（Commander統合用の簡易API）
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        mini_sequence : List[str]
            Mini の実行シーケンス
        success : bool
            成功したかどうか
        patterns_used : Optional[List[str]]
            使用されたパターンのハッシュリスト
        self_correct_stats : Optional[Dict[str, Any]]
            Self-Correct 統計
        duration_ms : float
            実行時間（ミリ秒）
        loop_id : Optional[str]
            ループID
        **kwargs
            その他のメタデータ
        """
        if loop_id is None:
            import uuid
            loop_id = str(uuid.uuid4())[:16]
        
        # ループデータを構築
        loop_data = {
            "loop_id": loop_id,
            "started_at": datetime.now().isoformat(),
            "finished_at": datetime.now().isoformat(),
            "task_type": task_type,
            "status": "done" if success else "failed",
            "step_count": len(mini_sequence),
            "step_sequence": mini_sequence,
            "duration_ms": duration_ms,
            "patterns_used": patterns_used or [],
            "self_correct_stats": self_correct_stats or {},
            **kwargs,
        }
        
        # 下層に詳細を記録
        self.lower_layer.store_loop(loop_data)
        
        # 自動集約が有効な場合は中層を更新
        if self._auto_aggregate:
            date = datetime.now().strftime("%Y%m%d")
            self.middle_layer.aggregate_daily(date)
        
        logger.info(f"[HSAMemory] Stored event: {task_type}, success={success}, steps={len(mini_sequence)}")
    
    def update(self, event: Dict[str, Any]) -> None:
        """
        階層的に記憶を更新（従来のAPI、後方互換性のため保持）
        
        Parameters
        ----------
        event : Dict[str, Any]
            イベント
            {
                "type": "loop_completed" | "pattern_used" | "mini_executed",
                "data": {...},
            }
        """
        event_type = event.get("type", "")
        data = event.get("data", {})
        
        if event_type == "loop_completed":
            # 下層に詳細を記録
            self.lower_layer.store_loop(data)
            
            # 中層を集約更新（日次サマリを再生成）
            if self._auto_aggregate:
                date = datetime.now().strftime("%Y%m%d")
                self.middle_layer.aggregate_daily(date)
        
        elif event_type == "pattern_used":
            # 中層のパターン統計を更新
            if self._auto_aggregate:
                date = datetime.now().strftime("%Y%m%d")
                self.middle_layer.aggregate_daily(date)
        
        elif event_type == "mini_executed":
            # 中層のMini使用統計を更新
            if self._auto_aggregate:
                date = datetime.now().strftime("%Y%m%d")
                self.middle_layer.aggregate_daily(date)
    
    def rebuild_aggregates(self, days: int = 30) -> None:
        """
        集約を再構築
        
        Parameters
        ----------
        days : int
            過去何日分を再構築するか
        """
        logger.info(f"[HSAMemory] Rebuilding aggregates for {days} days")
        
        # 日次サマリを再生成
        for i in range(days):
            date = (datetime.now() - timedelta(days=i)).strftime("%Y%m%d")
            self.middle_layer.aggregate_daily(date)
        
        # 週次サマリを再生成
        from datetime import datetime as dt
        current_week = dt.now().strftime("%Y-W%V")
        self.middle_layer.aggregate_weekly(current_week)
        
        logger.info("[HSAMemory] Aggregates rebuilt")
    
    def get_task_summary(self, task_type: str) -> Dict[str, Any]:
        """
        タスクタイプ別のサマリを取得（ReActPlanner用）
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        
        Returns
        -------
        Dict[str, Any]
            タスクサマリ
            {
                "typical_steps": [...],  # 典型的なステップ列
                "top_minis": [...],  # よく使われるMini
                "bad_patterns": [...],  # 失敗しがちなパターン
                "success_rate": 0.8,
            }
        """
        # 最近のループを取得
        recent_loops = self.lower_layer.get_recent_loops(
            task_type=task_type,
            limit=100,
            days=30,
        )
        
        if not recent_loops:
            return {
                "typical_steps": [],
                "top_minis": [],
                "bad_patterns": [],
                "success_rate": 0.0,
            }
        
        # 成功率を計算
        successful_loops = [l for l in recent_loops if l.get("status") == "done"]
        success_rate = len(successful_loops) / len(recent_loops) if recent_loops else 0.0
        
        # 典型的なステップ列を抽出（成功したループから）
        step_sequences = []
        for loop in successful_loops:
            step_seq = loop.get("step_sequence", [])
            if step_seq:
                step_sequences.append(step_seq)
        
        # 最も頻繁なステップ列を取得
        typical_steps = []
        if step_sequences:
            from collections import Counter
            # ステップ列を文字列に変換してカウント
            seq_strings = [" → ".join(seq) for seq in step_sequences]
            most_common = Counter(seq_strings).most_common(1)
            if most_common:
                typical_steps = most_common[0][0].split(" → ")
        
        # よく使われるMiniを抽出
        mini_usage = defaultdict(int)
        for loop in successful_loops:
            step_seq = loop.get("step_sequence", [])
            for mini in step_seq:
                mini_usage[mini] += 1
        
        top_minis = [mini for mini, count in sorted(mini_usage.items(), key=lambda x: x[1], reverse=True)[:5]]
        
        # 失敗しがちなパターンを抽出
        failed_loops = [l for l in recent_loops if l.get("status") != "done"]
        bad_patterns = []
        for loop in failed_loops:
            patterns = loop.get("patterns_used", [])
            bad_patterns.extend(patterns)
        
        bad_patterns = list(set(bad_patterns))  # 重複除去
        
        return {
            "typical_steps": typical_steps,
            "top_minis": top_minis,
            "bad_patterns": bad_patterns,
            "success_rate": success_rate,
        }
    
    def get_mini_trend_for_scorer(
        self,
        mini_name: str,
        task_type: str,
        days: int = 30,
    ) -> Dict[str, Any]:
        """
        MiniScorer用のMiniトレンドを取得
        
        Parameters
        ----------
        mini_name : str
            Mini 名
        task_type : str
            タスクタイプ
        days : int
            過去何日分を取得するか
        
        Returns
        -------
        Dict[str, Any]
            トレンド情報
            {
                "long_term_success": 0.8,  # 長期成功率
                "stability": 0.9,  # 安定度（変動の少なさ）
                "recent_trend": "increasing",  # 最近の傾向
            }
        """
        trend = self.upper_layer.get_mini_trend(mini_name, days=days)
        
        # タスクタイプ別の成功率を計算
        recent_loops = self.lower_layer.get_recent_loops(
            task_type=task_type,
            limit=100,
            days=days,
        )
        
        mini_success_count = 0
        mini_total_count = 0
        
        for loop in recent_loops:
            step_seq = loop.get("step_sequence", [])
            if mini_name in step_seq:
                mini_total_count += 1
                if loop.get("status") == "done":
                    mini_success_count += 1
        
        long_term_success = (
            mini_success_count / mini_total_count
            if mini_total_count > 0 else 0.0
        )
        
        # 安定度を計算（使用回数の変動係数）
        usage_counts = trend.get("usage_counts", [])
        if len(usage_counts) > 1:
            avg_usage = statistics.mean(usage_counts)
            if avg_usage > 0:
                std_usage = statistics.stdev(usage_counts)
                cv = std_usage / avg_usage  # 変動係数
                stability = max(0.0, 1.0 - cv)  # 変動が少ないほど安定度が高い
            else:
                stability = 0.0
        else:
            stability = 0.5  # データが少ない場合は中間値
        
        return {
            "long_term_success": long_term_success,
            "stability": stability,
            "recent_trend": trend.get("trend_direction", "stable"),
            "usage_counts": usage_counts,
        }
    
    def get_context_for_planning(
        self,
        task_type: str,
        target: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        計画生成用のコンテキストを取得（従来のAPI、後方互換性のため保持）
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        target : Optional[str]
            ターゲット
        
        Returns
        -------
        Dict[str, Any]
            計画生成用コンテキスト
            {
                "recent_successful_patterns": [...],
                "mini_trends": {...},
                "task_type_stats": {...},
            }
        """
        # get_task_summary を使用
        summary = self.get_task_summary(task_type)
        
        context = {
            "recent_successful_patterns": [],
            "mini_trends": {},
            "task_type_stats": {
                "success_rate": summary.get("success_rate", 0.0),
                "typical_steps": summary.get("typical_steps", []),
            },
        }
        
        # 最近の成功したループを取得
        recent_loops = self.lower_layer.get_recent_loops(
            task_type=task_type,
            limit=50,
            days=7,
        )
        
        # 成功したパターンを抽出
        for loop in recent_loops:
            if loop.get("status") == "done":
                patterns_used = loop.get("patterns_used", [])
                if patterns_used:
                    context["recent_successful_patterns"].append({
                        "pattern_sequence": patterns_used,
                        "success_rate": 1.0,
                        "loop_id": loop.get("loop_id"),
                    })
        
        # Mini トレンドを取得（主要なMiniのみ）
        for mini_name in summary.get("top_minis", ["clarify", "generate", "check", "fix"]):
            trend = self.get_mini_trend_for_scorer(mini_name, task_type, days=7)
            context["mini_trends"][mini_name] = trend
        
        return context

