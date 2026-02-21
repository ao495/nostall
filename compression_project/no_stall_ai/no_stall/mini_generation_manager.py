"""
mini_generation_manager.py
Mini世代管理システム

Miniに「世代」「適応」「淘汰」「繁殖」を実装し、
群知能の進化ループを実現する
"""

import json
import time
import random
import os
from pathlib import Path
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
import logging
from mini_core.persona_mixer.integration import record_persona_generation

logger = logging.getLogger("mini_generation")

# Persona profile environment override
DEFAULT_PERSONA_PROFILE = os.getenv("NOSTALL_PERSONA_PROFILE", "master")

# 進化イベント記録用のコールバック（hub_api.pyから設定される）
_evolution_event_callback: Optional[callable] = None

def set_evolution_event_callback(callback: callable):
    """進化イベント記録用のコールバックを設定"""
    global _evolution_event_callback
    _evolution_event_callback = callback

def log_evolution_event(event_type: str, mini_id: str, data: Dict[str, Any]):
    """進化イベントを記録（コールバック経由）"""
    if _evolution_event_callback:
        try:
            _evolution_event_callback(event_type, mini_id, data)
        except Exception as e:
            logger.warning(f"Failed to log evolution event: {e}")


class MiniMetaInfo:
    """
    Miniメタ情報クラス
    
    各Miniの進化メタ情報を管理
    """
    
    def __init__(
        self,
        mini_id: str,
        generation: int = 0,
        fitness: float = 0.0,
        success_rate: float = 0.5,
        recent_errors: int = 0,
        avg_latency: float = 0.0,
        mutation_history: List[str] = None,
        last_update_ts: float = None,
        parent_mini_id: Optional[str] = None,
        created_at: Optional[str] = None,
        short_bias: float = 0.5,
        long_bias: float = 0.5,
        recent_dispatch_count: int = 0,
        dispatch_per_min: float = 0.0,
        recent_latency_spike: float = 0.0,
        cooldown_until_ts: float = 0.0,
        fatigue: float = 0.0,
    ):
        """
        初期化
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        generation : int
            世代番号
        fitness : float
            適応度スコア
        success_rate : float
            成功率
        recent_errors : int
            直近のエラー数
        avg_latency : float
            平均レイテンシ（ms）
        mutation_history : List[str]
            変異履歴
        last_update_ts : float
            最終更新時刻
        parent_mini_id : Optional[str]
            親Mini ID（繁殖元）
        created_at : Optional[str]
            作成日時
        short_bias : float
            短文適性スコア（0.0-1.0）
        long_bias : float
            長文適性スコア（0.0-1.0）
        recent_dispatch_count : int
            直近60秒のdispatch件数
        dispatch_per_min : float
            1分あたりのdispatch件数
        recent_latency_spike : float
            最近のレイテンシスパイク（ms）
        cooldown_until_ts : float
            クールダウン終了時刻（Unix timestamp）
        fatigue : float
            疲労度（0.0-1.0、0.0=元気、1.0=疲労困憊）
        """
        self.mini_id = mini_id
        self.generation = generation
        self.fitness = fitness
        self.success_rate = success_rate
        self.recent_errors = recent_errors
        self.avg_latency = avg_latency
        self.mutation_history = mutation_history or []
        self.last_update_ts = last_update_ts or time.time()
        self.parent_mini_id = parent_mini_id
        self.created_at = created_at or datetime.now().isoformat()
        self.short_bias = short_bias
        self.long_bias = long_bias
        self.recent_dispatch_count = recent_dispatch_count
        self.dispatch_per_min = dispatch_per_min
        self.recent_latency_spike = recent_latency_spike
        self.cooldown_until_ts = cooldown_until_ts
        self.fatigue = fatigue
    
    def to_dict(self) -> Dict[str, Any]:
        """辞書形式に変換"""
        return {
            "mini_id": self.mini_id,
            "generation": self.generation,
            "fitness": self.fitness,
            "success_rate": self.success_rate,
            "recent_errors": self.recent_errors,
            "avg_latency": self.avg_latency,
            "mutation_history": self.mutation_history,
            "last_update_ts": self.last_update_ts,
            "parent_mini_id": self.parent_mini_id,
            "created_at": self.created_at,
            "short_bias": self.short_bias,
            "long_bias": self.long_bias,
            "recent_dispatch_count": self.recent_dispatch_count,
            "dispatch_per_min": self.dispatch_per_min,
            "recent_latency_spike": self.recent_latency_spike,
            "cooldown_until_ts": self.cooldown_until_ts,
            "fatigue": self.fatigue,
        }
    
    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "MiniMetaInfo":
        """辞書から作成"""
        # 後方互換性のため、存在しないフィールドにデフォルト値を設定
        defaults = {
            "short_bias": 0.5,
            "long_bias": 0.5,
            "recent_dispatch_count": 0,
            "dispatch_per_min": 0.0,
            "recent_latency_spike": 0.0,
            "cooldown_until_ts": 0.0,
            "fatigue": 0.0,
        }
        for key, default_value in defaults.items():
            if key not in data:
                data[key] = default_value
        return cls(**data)
    
    def update_fitness(
        self,
        success_rate: float,
        stability_score: float,
        latency_inverse: float,
        is_scout: bool = False,
    ):
        """
        適応度を更新
        
        Parameters
        ----------
        success_rate : float
            成功率
        stability_score : float
            安定性スコア
        latency_inverse : float
            レイテンシ逆数（正規化済み）
        is_scout : bool
            Scout Miniかどうか
        """
        # Scout Miniは低ペナルティで計算（新案が浮上しやすくする）
        if is_scout:
            self.fitness = (
                success_rate * 0.4 +
                stability_score * 0.3 +
                latency_inverse * 0.3
            )
        else:
            self.fitness = (
                success_rate * 0.5 +
                stability_score * 0.3 +
                latency_inverse * 0.2
            )
        
        self.success_rate = success_rate
        self.last_update_ts = time.time()


class GenerationManager:
    """
    Mini世代管理マネージャー
    
    世代交代、繁殖、淘汰を管理
    """
    
    def __init__(self, base_dir: Optional[Path] = None):
        """
        初期化
        
        Parameters
        ----------
        base_dir : Path, optional
            Miniメタ情報の保存ディレクトリ
        """
        if base_dir is None:
            base_dir = Path(__file__).parent / "minis" / "meta"
        self.base_dir = Path(base_dir)
        self.base_dir.mkdir(parents=True, exist_ok=True)
        
        # メタ情報のキャッシュ
        self.meta_cache: Dict[str, MiniMetaInfo] = {}
        
        # 世代交代設定
        self.generation_interval_seconds = 600  # 10分ごと
        self.generation_interval_dispatches = 100  # 100 dispatchごと
        self.last_generation_time = time.time()
        self.dispatch_count = 0
        
        # 世代交代比率
        self.top_percent = 0.2  # 上位20%
        self.middle_percent = 0.6  # 中間60%
        self.bottom_percent = 0.2  # 下位20%
    
    def get_meta_path(self, mini_id: str) -> Path:
        """Miniメタ情報のファイルパスを取得"""
        return self.base_dir / f"{mini_id}.json"
    
    def load_meta(self, mini_id: str) -> Optional[MiniMetaInfo]:
        """Miniメタ情報を読み込む"""
        if mini_id in self.meta_cache:
            return self.meta_cache[mini_id]
        
        meta_path = self.get_meta_path(mini_id)
        if meta_path.exists():
            try:
                with open(meta_path, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    meta = MiniMetaInfo.from_dict(data)
                    self.meta_cache[mini_id] = meta
                    return meta
            except Exception as e:
                logger.warning(f"Failed to load meta for {mini_id}: {e}")
        
        # 新規作成
        meta = MiniMetaInfo(mini_id=mini_id, generation=0)
        self.meta_cache[mini_id] = meta
        return meta
    
    def save_meta(self, meta: MiniMetaInfo):
        """Miniメタ情報を保存"""
        try:
            meta_path = self.get_meta_path(meta.mini_id)
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(meta.to_dict(), f, indent=2, ensure_ascii=False)
            self.meta_cache[meta.mini_id] = meta
        except Exception as e:
            logger.warning(f"Failed to save meta for {meta.mini_id}: {e}")
    
    def calculate_fitness(
        self,
        mini_id: str,
        mini_info: Dict[str, Any],
        dispatch_logs: List[Dict[str, Any]],
        is_scout: bool = False,
    ) -> float:
        """
        適応度を計算
        
        Parameters
        ----------
        mini_id : str
            Mini ID
        mini_info : Dict[str, Any]
            Mini情報
        dispatch_logs : List[Dict[str, Any]]
            Dispatchログ
        is_scout : bool
            Scout Miniかどうか
        
        Returns
        -------
        float
            適応度スコア
        """
        # メタ情報を取得
        meta = self.load_meta(mini_id)
        
        # 成功率を計算（直近50件 or 直近300秒）
        recent_logs = [
            log for log in dispatch_logs
            if log.get("mini_id") == mini_id
        ]
        
        # 時間フィルタ（直近300秒）
        current_time = time.time()
        time_window_logs = [
            log for log in recent_logs
            if current_time - datetime.fromisoformat(
                log.get("timestamp", datetime.now().isoformat())
            ).timestamp() <= 300
        ]
        
        # 最新50件に制限
        recent_logs = (time_window_logs or recent_logs)[-50:]
        
        if recent_logs:
            success_count = sum(
                1 for log in recent_logs
                if log.get("result", {}).get("status") == "ok"
            )
            success_rate = success_count / len(recent_logs)
        else:
            success_rate = 0.5  # デフォルト値
        
        # エラー率から安定性スコアを計算
        error_count = sum(
            1 for log in recent_logs
            if log.get("result", {}).get("status") != "ok"
        )
        error_rate = error_count / len(recent_logs) if recent_logs else 0.0
        stability_score = 1.0 - error_rate
        
        # 平均レイテンシを計算
        latencies = [
            mini_info.get("delay_sec", 0) * 1000
            for _ in recent_logs
        ]
        if latencies:
            avg_latency = sum(latencies) / len(latencies)
        else:
            avg_latency = mini_info.get("delay_sec", 5.0) * 1000
        
        # レイテンシ逆数を正規化（0-1の範囲に）
        # 1000msを基準として正規化
        latency_inverse = 1.0 / (avg_latency / 1000.0 + 0.1)
        latency_inverse = min(1.0, latency_inverse)  # 上限1.0
        
        # 短文/長文適性を計算
        short_text_logs = []
        long_text_logs = []
        for log in recent_logs:
            # テキスト長を取得（paramsから取得を試みる）
            params = log.get("params", {})
            text_length = params.get("text_length") or params.get("length") or 0
            if text_length > 0:
                if text_length < 500:
                    short_text_logs.append(log)
                else:
                    long_text_logs.append(log)
        
        # 短文適性スコアを計算
        if short_text_logs:
            short_success_count = sum(
                1 for log in short_text_logs
                if log.get("result", {}).get("status") == "ok"
            )
            meta.short_bias = short_success_count / len(short_text_logs)
        else:
            # デフォルト値はレイテンシから推定（低レイテンシなら短文向き）
            meta.short_bias = latency_inverse * 0.5 + 0.5
        
        # 長文適性スコアを計算
        if long_text_logs:
            long_success_count = sum(
                1 for log in long_text_logs
                if log.get("result", {}).get("status") == "ok"
            )
            meta.long_bias = long_success_count / len(long_text_logs)
        else:
            # デフォルト値は安定性から推定（高安定性なら長文向き）
            meta.long_bias = stability_score * 0.5 + 0.5
        
        # 適応度を更新
        meta.update_fitness(
            success_rate=success_rate,
            stability_score=stability_score,
            latency_inverse=latency_inverse,
            is_scout=is_scout,
        )
        
        # メタ情報を保存
        meta.avg_latency = avg_latency
        meta.recent_errors = error_count
        self.save_meta(meta)
        
        return meta.fitness
    
    def should_run_generation(self) -> bool:
        """
        世代交代を実行すべきか判定
        
        Returns
        -------
        bool
            実行すべき場合True
        """
        current_time = time.time()
        
        # 時間ベースのチェック（10分ごと）
        if current_time - self.last_generation_time >= self.generation_interval_seconds:
            return True
        
        # Dispatch回数ベースのチェック（100回ごと）
        if self.dispatch_count >= self.generation_interval_dispatches:
            return True
        
        return False
    
    def increment_dispatch_count(self):
        """Dispatch回数をインクリメント"""
        self.dispatch_count += 1
    
    def run_generation(
        self,
        mini_registry: Dict[str, Dict[str, Any]],
        dispatch_logs: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        世代交代を実行
        
        Parameters
        ----------
        mini_registry : Dict[str, Dict[str, Any]]
            Miniレジストリ
        dispatch_logs : List[Dict[str, Any]]
            Dispatchログ
        
        Returns
        -------
        Dict[str, Any]
            世代交代結果
        """
        logger.info("Starting generation cycle...")
        
        # すべてのMiniの適応度を計算
        fitness_scores = []
        for mini_id, mini_info in mini_registry.items():
            is_scout = "scout" in mini_id.lower() or mini_info.get("role") == "scout"
            fitness = self.calculate_fitness(mini_id, mini_info, dispatch_logs, is_scout)
            fitness_scores.append((mini_id, fitness, mini_info))
        
        # 適応度でソート（高い順）
        fitness_scores.sort(key=lambda x: x[1], reverse=True)
        
        total_count = len(fitness_scores)
        top_count = max(1, int(total_count * self.top_percent))
        middle_count = max(0, int(total_count * self.middle_percent))
        bottom_count = max(0, int(total_count * self.bottom_percent))
        
        # 分類
        top_minis = fitness_scores[:top_count]
        middle_minis = fitness_scores[top_count:top_count + middle_count]
        bottom_minis = fitness_scores[top_count + middle_count:]
        
        top_ids = [m[0] for m in top_minis]
        middle_ids = [m[0] for m in middle_minis]
        bottom_ids = [m[0] for m in bottom_minis]

        persona_blend = None
        try:
            persona_blend = record_persona_generation(
                mini_registry,
                persona_name=DEFAULT_PERSONA_PROFILE,
                goal="generation_cycle",
                extra={
                    "total_minis": total_count,
                    "top_minis": top_ids,
                    "persona_profile": DEFAULT_PERSONA_PROFILE,
                },
            )
        except Exception as exc:
            logger.warning("Persona blend logging failed: %s", exc)

        result = {
            "generation_time": datetime.now().isoformat(),
            "total_minis": total_count,
            "top_minis": top_ids,
            "middle_minis": middle_ids,
            "bottom_minis": bottom_ids,
            "actions": {
                "reproduced": [],
                "maintained": middle_ids,
                "eliminated": [],
            },
        }
        if persona_blend:
            result["persona"] = persona_blend.persona
            result["persona_contributions"] = persona_blend.contributions
            result["persona_centroid"] = persona_blend.centroid
        
        # 上位20% → 繁殖（コピー＋変異強化）
        strong_mutation_rate = 0.1  # 10%の確率で強変異
        for mini_id, fitness, mini_info in top_minis:
            # 突然変異スロット（5-10%）を追加
            is_strong_mutation = random.random() < strong_mutation_rate
            
            # 親のメタ情報を取得
            parent_meta = self.load_meta(mini_id)
            
            # 繁殖処理を実行
            child_mini_id = self.reproduce_mini(
                parent_mini_id=mini_id,
                parent_mini_info=mini_info,
                mini_registry=mini_registry,
                is_strong_mutation=is_strong_mutation,
            )
            
            if child_mini_id:
                result["actions"]["reproduced"].append({
                    "mini_id": mini_id,
                    "child_mini_id": child_mini_id,
                    "fitness": fitness,
                    "mutation_type": "strong" if is_strong_mutation else "normal",
                })
                
                # 進化イベントを記録
                log_evolution_event(
                    event_type="generation",
                    mini_id=child_mini_id,
                    data={
                        "parent_mini_id": mini_id,
                        "generation": parent_meta.generation + 1,
                        "fitness": fitness,
                        "mutation_type": "strong" if is_strong_mutation else "normal",
                    }
                )
                
                # 変異イベントを記録
                log_evolution_event(
                    event_type="mutation",
                    mini_id=child_mini_id,
                    data={
                        "parent_mini_id": mini_id,
                        "mutation_type": "strong" if is_strong_mutation else "normal",
                        "generation": parent_meta.generation + 1,
                    }
                )
        
        # 下位20% → 淘汰
        for mini_id, fitness, mini_info in bottom_minis:
            # 淘汰処理（次のステップで実装）
            # ここでは記録のみ
            result["actions"]["eliminated"].append({
                "mini_id": mini_id,
                "fitness": fitness,
            })
            
            # 淘汰イベントを記録
            log_evolution_event(
                event_type="elimination",
                mini_id=mini_id,
                data={
                    "fitness": fitness,
                    "generation": self.load_meta(mini_id).generation,
                    "reason": "low_fitness",
                }
            )
        
        # 世代交代時刻を更新
        self.last_generation_time = time.time()
        self.dispatch_count = 0
        
        logger.info(f"Generation cycle completed: {len(top_minis)} top, {len(middle_minis)} middle, {len(bottom_minis)} bottom")
        
        return result
    
    def calculate_global_avg_fitness(
        self,
        mini_registry: Dict[str, Dict[str, Any]],
    ) -> float:
        """
        全Miniの平均適応度を計算
        
        Parameters
        ----------
        mini_registry : Dict[str, Dict[str, Any]]
            Miniレジストリ
        
        Returns
        -------
        float
            平均適応度
        """
        fitness_scores = []
        for mini_id in mini_registry.keys():
            meta = self.load_meta(mini_id)
            fitness_scores.append(meta.fitness)
        
        if fitness_scores:
            return sum(fitness_scores) / len(fitness_scores)
        return 0.5  # デフォルト値
    
    def calculate_load_factor(
        self,
        parent_mini_id: str,
        mini_registry: Dict[str, Dict[str, Any]],
    ) -> float:
        """
        親Miniの負荷係数を計算（負荷ベースmutation用）
        
        Parameters
        ----------
        parent_mini_id : str
            親Mini ID
        mini_registry : Dict[str, Dict[str, Any]]
            Miniレジストリ
        
        Returns
        -------
        float
            負荷係数（0.0-1.0）
        """
        try:
            meta = self.load_meta(parent_mini_id)
            MAX_LOAD = 20  # 60秒で20 dispatch = 最大負荷
            load_factor = min(1.0, meta.recent_dispatch_count / MAX_LOAD)
            return load_factor
        except Exception:
            return 0.0
    
    def reproduce_mini(
        self,
        parent_mini_id: str,
        parent_mini_info: Dict[str, Any],
        mini_registry: Optional[Dict[str, Dict[str, Any]]] = None,
        is_strong_mutation: bool = False,
    ) -> Optional[str]:
        """
        Miniを繁殖（コピー＋変異強化）
        
        Parameters
        ----------
        parent_mini_id : str
            親Mini ID
        parent_mini_info : Dict[str, Any]
            親Mini情報
        mini_registry : Optional[Dict[str, Dict[str, Any]]]
            Miniレジストリ（fitnessベースmutation用）
        is_strong_mutation : bool
            強変異フラグ（突然変異スロット）
        
        Returns
        -------
        Optional[str]
            生成された子Mini ID（失敗時None）
        """
        try:
            # 親のメタ情報を取得
            parent_meta = self.load_meta(parent_mini_id)
            
            # mutation強度を計算（fitnessベース）
            mutation_strength = 0.15  # デフォルト値
            if mini_registry:
                global_avg_fitness = self.calculate_global_avg_fitness(mini_registry)
                if parent_meta.fitness < global_avg_fitness:
                    # fitnessが平均以下なら変異を強める
                    mutation_strength = 0.3
                else:
                    mutation_strength = 0.15
            
            # 負荷ベースのmutation強化
            if mini_registry:
                load_factor = self.calculate_load_factor(parent_mini_id, mini_registry)
                mutation_strength *= (1.0 + load_factor * 0.5)  # 負荷が高いほど変異を強める
            
            # 強変異の場合はさらに強化
            if is_strong_mutation:
                mutation_strength *= 2.0  # 強変異は2倍
            
            # mutation範囲を計算
            mutation_range_low = 1.0 - mutation_strength
            mutation_range_high = 1.0 + mutation_strength
            
            # 新しいMini IDを生成
            generation = parent_meta.generation + 1
            timestamp = int(time.time())
            child_mini_id = f"{parent_mini_id}_gen{generation}_{timestamp}"
            
            # 基本パラメータの変異
            mutation_changes = {
                "timeout_ms": parent_mini_info.get("timeout_ms", 5000) * random.uniform(mutation_range_low, mutation_range_high),
                "probing_frequency": max(1, int(
                    parent_mini_info.get("probing_frequency", 10) * random.uniform(mutation_range_low, mutation_range_high)
                )),
                "heuristic_weight": parent_mini_info.get("heuristic_weight", 1.0) * random.uniform(mutation_range_low, mutation_range_high),
            }
            
            # 新しいパラメータの変異（Step 4C）
            # exploration_bias: 探索寄り(0.0) or 保守寄り(1.0)
            exploration_bias = random.uniform(0.0, 1.0)
            mutation_changes["exploration_bias"] = exploration_bias
            
            # clarify_loop_limit: ループ制限回数
            base_loop_limit = parent_mini_info.get("clarify_loop_limit", 3)
            mutation_changes["clarify_loop_limit"] = max(1, int(
                base_loop_limit * random.uniform(mutation_range_low, mutation_range_high)
            ))
            
            # retry_backoff_ms: リトライバックオフ時間
            base_backoff = parent_mini_info.get("retry_backoff_ms", 1000)
            mutation_changes["retry_backoff_ms"] = max(100, int(
                base_backoff * random.uniform(mutation_range_low, mutation_range_high)
            ))
            
            # input_chunk_size: 入力チャンクサイズ
            base_chunk_size = parent_mini_info.get("input_chunk_size", 1000)
            mutation_changes["input_chunk_size"] = max(100, int(
                base_chunk_size * random.uniform(mutation_range_low, mutation_range_high)
            ))
            
            # strict_mode: 厳密モード（boolean）
            mutation_changes["strict_mode"] = random.random() < 0.3  # 30%の確率でTrue
            
            # llm_temperature: LLM温度パラメータ（使える場合）
            base_temperature = parent_mini_info.get("llm_temperature", 0.7)
            mutation_changes["llm_temperature"] = max(0.1, min(2.0, 
                base_temperature * random.uniform(mutation_range_low, mutation_range_high)
            ))
            
            # 強変異の場合はさらに極端な値を生成
            if is_strong_mutation:
                mutation_changes["exploration_bias"] = random.choice([0.0, 1.0])  # 極端な値
                mutation_changes["strict_mode"] = random.choice([True, False])  # 極端な値
            
            # 子Miniのメタ情報を作成
            mutation_type = "strong" if is_strong_mutation else "normal"
            child_meta = MiniMetaInfo(
                mini_id=child_mini_id,
                generation=generation,
                parent_mini_id=parent_mini_id,
                mutation_history=parent_meta.mutation_history + [
                    f"reproduced_from_{parent_mini_id}",
                    f"mutation_strength={mutation_strength:.2f}",
                    f"mutation_type={mutation_type}",
                ],
            )
            
            # メタ情報を保存
            self.save_meta(child_meta)
            
            logger.info(
                f"Reproduced {parent_mini_id} -> {child_mini_id} "
                f"(generation {generation}, mutation_strength={mutation_strength:.2f}, "
                f"type={mutation_type})"
            )
            
            return child_mini_id
            
        except Exception as e:
            logger.error(f"Failed to reproduce {parent_mini_id}: {e}")
            return None
    
    def check_scout_elite_promotion(
        self,
        scout_mini_id: str,
        scout_mini_info: Dict[str, Any],
        dispatch_logs: List[Dict[str, Any]],
    ) -> bool:
        """
        Scout Miniのエリート昇格判定
        
        Parameters
        ----------
        scout_mini_id : str
            Scout Mini ID
        scout_mini_info : Dict[str, Any]
            Scout Mini情報
        dispatch_logs : List[Dict[str, Any]]
            Dispatchログ
        
        Returns
        -------
        bool
            昇格条件を満たしている場合True
        """
        try:
            # 直近のログを取得
            recent_logs = [
                log for log in dispatch_logs
                if log.get("mini_id") == scout_mini_id
            ][-20:]  # 直近20件
            
            if len(recent_logs) < 10:
                return False
            
            # 成功率を計算
            success_count = sum(
                1 for log in recent_logs
                if log.get("result", {}).get("status") == "ok"
            )
            success_rate = success_count / len(recent_logs)
            
            # エラー率を計算
            error_count = sum(
                1 for log in recent_logs
                if log.get("result", {}).get("status") != "ok"
            )
            error_rate = error_count / len(recent_logs)
            
            # 平均レイテンシを計算
            latencies = [
                scout_mini_info.get("delay_sec", 5.0) * 1000
                for _ in recent_logs
            ]
            avg_latency = sum(latencies) / len(latencies) if latencies else 5000.0
            
            # フェロモン重みを計算
            meta = self.load_meta(scout_mini_id)
            pheromone_gain = meta.fitness
            
            # 昇格条件をチェック
            conditions = {
                "success_rate_ok": success_rate > 0.80,
                "error_rate_ok": error_rate < 0.05,
                "latency_ok": avg_latency < 2000.0,  # 2000ms以下
                "pheromone_ok": pheromone_gain > 0.6,  # 適応度0.6以上
            }
            
            # すべての条件を満たしているか
            all_conditions_met = all(conditions.values())
            
            if all_conditions_met:
                logger.info(f"Scout {scout_mini_id} is eligible for elite promotion: {conditions}")
            
            return all_conditions_met
            
        except Exception as e:
            logger.warning(f"Failed to check scout elite promotion for {scout_mini_id}: {e}")
            return False


# グローバルインスタンス
_generation_manager: Optional[GenerationManager] = None


def get_generation_manager() -> GenerationManager:
    """世代管理マネージャーのシングルトンインスタンスを取得"""
    global _generation_manager
    if _generation_manager is None:
        _generation_manager = GenerationManager()
    return _generation_manager
