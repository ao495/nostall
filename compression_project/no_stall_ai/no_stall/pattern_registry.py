"""
pattern_registry.py
Pattern Registry - 成功パターンの登録と管理

AIループの成功パターンを記録し、ルーティング最適化に活用
"""
from __future__ import annotations

import json
import hashlib
from pathlib import Path
from typing import Dict, Any, List, Optional
from datetime import datetime, timezone
import logging

logger = logging.getLogger("pattern_registry")


class PatternRegistry:
    """
    成功パターンの登録と管理クラス
    """
    
    def __init__(self, registry_file: Optional[Path] = None):
        """
        Parameters
        ----------
        registry_file : Optional[Path]
            レジストリファイルのパス
            デフォルト: プロジェクトルート / pattern_registry.json
        """
        if registry_file is None:
            base = Path(__file__).resolve().parent.parent
            registry_file = base / "pattern_registry.json"
        
        self.registry_file = Path(registry_file)
        self.patterns: Dict[str, Dict[str, Any]] = {}
        self._load()
        
        # Pattern Evolution Logger の初期化
        try:
            from .pattern_evolution_logger import PatternEvolutionLogger
            self.evolution_logger = PatternEvolutionLogger()
        except ImportError:
            self.evolution_logger = None
            logger.warning("[PatternRegistry] Pattern Evolution Logger not available")
    
    def _load(self) -> None:
        """レジストリを読み込む"""
        if self.registry_file.exists():
            try:
                with open(self.registry_file, "r", encoding="utf-8") as f:
                    self.patterns = json.load(f)
                logger.info(f"[PatternRegistry] Loaded {len(self.patterns)} patterns")
            except Exception as e:
                logger.error(f"[PatternRegistry] Failed to load registry: {e}")
                self.patterns = {}
        else:
            self.patterns = {}
    
    def _save(self) -> None:
        """レジストリを保存"""
        try:
            with open(self.registry_file, "w", encoding="utf-8") as f:
                json.dump(self.patterns, f, indent=2, ensure_ascii=False)
            logger.info(f"[PatternRegistry] Saved {len(self.patterns)} patterns")
        except Exception as e:
            logger.error(f"[PatternRegistry] Failed to save registry: {e}")
    
    def _hash_pattern(self, step_sequence: List[str], commander: Optional[str] = None) -> str:
        """
        ステップシーケンスとcommanderからハッシュを生成
        
        Parameters
        ----------
        step_sequence : List[str]
            ステップシーケンス
        commander : Optional[str]
            Commander名（意味的差分を分けるため）
        
        Returns
        -------
        str
            パターンハッシュ
        """
        # 意味的差分をハッシュに含める（step_sequence + commander）
        hash_source = {
            "steps": step_sequence,
            "commander": commander or "unknown",
        }
        # 安定したハッシュ生成（辞書の順序を保証）
        pattern_str = json.dumps(hash_source, sort_keys=True, ensure_ascii=False)
        return hashlib.md5(pattern_str.encode()).hexdigest()[:16]
    
    def register_pattern(
        self,
        step_sequence: List[str],
        success_rate: float,
        avg_duration_ms: float,
        avg_confidence: float,
        execution_count: int,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> str:
        """
        パターンを登録または更新
        
        Parameters
        ----------
        step_sequence : List[str]
            ステップシーケンス
        success_rate : float
            成功率（0.0-1.0）
        avg_duration_ms : float
            平均実行時間（ミリ秒）
        avg_confidence : float
            平均Confidence
        execution_count : int
            実行回数
        metadata : Optional[Dict[str, Any]]
            追加メタデータ
        
        Returns
        -------
        str
            パターンハッシュ
        """
        # commanderをmetadataから取得
        commander = (metadata or {}).get("commander", None) if metadata else None
        pattern_hash = self._hash_pattern(step_sequence, commander)
        
        # ログ追加: 呼ばれているか、existsかどうかを確認
        exists = pattern_hash in self.patterns
        logger.info(f"[REGISTER] pattern_hash={pattern_hash[:16]}..., step_sequence={step_sequence}, commander={commander}, exists={exists}, current_patterns_count={len(self.patterns)}")
        
        # 既存パターンの場合は更新
        if exists:
            existing = self.patterns[pattern_hash]
            
            # C-1 & C-2: GOODとBADの完全分離 + BADの重みを下げる
            existing_is_good = existing.get("is_good_pattern", False)
            existing_is_bad = existing.get("metadata", {}).get("is_bad_pattern", False)
            new_is_bad = (metadata or {}).get("is_bad_pattern", False)
            
            # 完全分離ルール: GoodPatternとBADPatternは統合しない
            if existing_is_good and new_is_bad:
                # 既存がGoodPatternで、新規がBADPattern → 統合しない（BADは無視）
                logger.debug(f"[PatternRegistry] Ignoring BAD pattern update for GoodPattern {pattern_hash[:16]}...")
                self._save()
                return pattern_hash
            elif existing_is_bad and not new_is_bad:
                # Clarify優遇: clarifyを含むパターンは+5%の優遇を適用
                adjusted_success_rate = success_rate
                step_seq_str = '-'.join(existing.get("step_sequence", []))
                if "clarify" in step_seq_str.lower():
                    adjusted_success_rate = success_rate * 1.05
                    logger.debug(f"[PatternRegistry] Clarify優遇適用（BAD→GOOD変換）: {success_rate:.3f} → {adjusted_success_rate:.3f}")
                
                if adjusted_success_rate > 0.16:
                    # 既存がBADPatternで、新規がGoodPattern候補 → GoodPatternとして再登録
                    logger.info(f"[PatternRegistry] Converting BADPattern to GoodPattern: {pattern_hash[:16]}... (success_rate={success_rate:.3f})")
                    existing["is_good_pattern"] = True
                    if "metadata" in existing:
                        existing["metadata"]["is_bad_pattern"] = False
                    existing["success_rate"] = success_rate
                    existing["execution_count"] = execution_count
                    existing["last_updated"] = datetime.now(timezone.utc).isoformat()
                    self._save()
                    return pattern_hash
            
            # 通常の統合（同じタイプ同士）
            # C-1: BADPatternの重みを0.3にする
            if existing_is_bad or new_is_bad:
                # BADPatternの場合、重みを0.3に
                bad_weight = 0.3
                effective_execution_count = execution_count * bad_weight
                total_count = existing["execution_count"] + effective_execution_count
                new_success_rate = (
                    existing["success_rate"] * existing["execution_count"] +
                    success_rate * effective_execution_count
                ) / total_count if total_count > 0 else existing["success_rate"]
            else:
                # GoodPatternまたは通常パターンの場合、通常の重み付け
                total_count = existing["execution_count"] + execution_count
                new_success_rate = (
                    existing["success_rate"] * existing["execution_count"] +
                    success_rate * execution_count
                ) / total_count
            
            existing["success_rate"] = new_success_rate
            existing["avg_duration_ms"] = (
                existing["avg_duration_ms"] * existing["execution_count"] +
                avg_duration_ms * execution_count
            ) / (existing["execution_count"] + execution_count) if (existing["execution_count"] + execution_count) > 0 else existing["avg_duration_ms"]
            existing["avg_confidence"] = (
                existing["avg_confidence"] * existing["execution_count"] +
                avg_confidence * execution_count
            ) / (existing["execution_count"] + execution_count) if (existing["execution_count"] + execution_count) > 0 else existing["avg_confidence"]
            existing["execution_count"] = total_count if not (existing_is_bad or new_is_bad) else existing["execution_count"] + execution_count
            existing["last_updated"] = datetime.now(timezone.utc).isoformat()
            
            # 更新後のsuccess_rateが0.16以上ならGoodPatternとしてマーク（さらに緩和: 0.18 → 0.16）
            # Clarify優遇: clarifyを含むパターンは+5%の優遇を適用
            adjusted_success_rate = new_success_rate
            step_seq_str = '-'.join(existing.get("step_sequence", []))
            if "clarify" in step_seq_str.lower():
                adjusted_success_rate = new_success_rate * 1.05
                logger.debug(f"[PatternRegistry] Clarify優遇適用: {new_success_rate:.3f} → {adjusted_success_rate:.3f}")
            
            if adjusted_success_rate > 0.16 and not existing.get("is_good_pattern", False) and not existing_is_bad:
                existing["is_good_pattern"] = True
                logger.info(f"[PatternRegistry] Pattern {pattern_hash} upgraded to GoodPattern (success_rate={new_success_rate:.3f})")
            
            # パターンの成長を記録
            if self.evolution_logger:
                success_rate_delta = success_rate - existing.get("success_rate", 0.0)
                self.evolution_logger.log_pattern_growth(
                    pattern_hash=pattern_hash,
                    success_rate_delta=success_rate_delta,
                    execution_count=execution_count,
                )
        else:
            # 新規パターン
            # Clarify優遇: clarifyを含むパターンは+5%の優遇を適用（登録時）
            adjusted_success_rate_for_registration = success_rate
            step_seq_str = '-'.join(step_sequence).lower()
            if "clarify" in step_seq_str:
                adjusted_success_rate_for_registration = success_rate * 1.05
                logger.debug(f"[PatternRegistry] Clarify優遇適用（新規登録）: {success_rate:.3f} → {adjusted_success_rate_for_registration:.3f}")
            
            # 新規パターンとして登録（success_rateは元の値を保持）
            is_good_initial = False
            # 登録時の優遇スコアで初期判定（閾値0.16）
            if adjusted_success_rate_for_registration > 0.16:
                is_good_initial = True
                logger.info(f"[PatternRegistry] New pattern {pattern_hash[:16]}... marked as GoodPattern at registration (success_rate={success_rate:.3f}, adjusted={adjusted_success_rate_for_registration:.3f})")
            
            self.patterns[pattern_hash] = {
                "pattern_hash": pattern_hash,
                "step_sequence": step_sequence,
                "success_rate": success_rate,  # 元のsuccess_rateを保持
                "avg_duration_ms": avg_duration_ms,
                "avg_confidence": avg_confidence,
                "execution_count": execution_count,
                "is_good_pattern": is_good_initial,  # 登録時の優遇スコアで初期判定
                "created_at": datetime.now(timezone.utc).isoformat(),
                "last_updated": datetime.now(timezone.utc).isoformat(),
                "metadata": metadata or {},
                "decay_score": 0.0,  # 衰退スコア（0.0 = 健全、1.0 = 完全衰退）
            }
            
            # パターンの誕生を記録
            if self.evolution_logger:
                task_type = metadata.get("task_type", "unknown") if metadata else "unknown"
                self.evolution_logger.log_pattern_birth(
                    pattern_hash=pattern_hash,
                    step_sequence=step_sequence,
                    task_type=task_type,
                    initial_success_rate=success_rate,
                )
        
        self._save()
        logger.info(f"[PatternRegistry] Registered pattern: {pattern_hash} ({'-'.join(step_sequence)})")
        return pattern_hash
    
    def mark_as_good_pattern(self, pattern_hash: str) -> None:
        """
        パターンを「Good Pattern」としてマーク
        
        Parameters
        ----------
        pattern_hash : str
            パターンハッシュ
        """
        if pattern_hash in self.patterns:
            self.patterns[pattern_hash]["is_good_pattern"] = True
            self.patterns[pattern_hash]["last_updated"] = datetime.now(timezone.utc).isoformat()
            self._save()
            logger.info(f"[PatternRegistry] Marked pattern as good: {pattern_hash}")
    
    def get_good_patterns(self) -> List[Dict[str, Any]]:
        """
        Good Pattern のリストを取得
        
        Returns
        -------
        List[Dict[str, Any]]
            Good Pattern のリスト
        """
        return [
            pattern for pattern in self.patterns.values()
            if pattern.get("is_good_pattern", False)
        ]
    
    def find_pattern(self, step_sequence: List[str]) -> Optional[Dict[str, Any]]:
        """
        ステップシーケンスからパターンを検索
        
        Parameters
        ----------
        step_sequence : List[str]
            ステップシーケンス
        
        Returns
        -------
        Optional[Dict[str, Any]]
            パターン情報（見つからない場合は None）
        """
        pattern_hash = self._hash_pattern(step_sequence)
        return self.patterns.get(pattern_hash)
    
    def auto_mark_good_patterns(
        self,
        min_success_rate: float = 0.8,
        min_execution_count: int = 3,
        max_avg_duration_ms: Optional[float] = None,
        min_avg_confidence: float = 0.85,
    ) -> List[str]:
        """
        条件を満たすパターンを自動的に Good Pattern としてマーク
        
        Parameters
        ----------
        min_success_rate : float
            最小成功率（デフォルト: 0.8）
        min_execution_count : int
            最小実行回数（デフォルト: 3）
        max_avg_duration_ms : Optional[float]
            最大平均実行時間（ミリ秒、None の場合は制限なし）
        min_avg_confidence : float
            最小平均Confidence（デフォルト: 0.85）
        
        Returns
        -------
        List[str]
            マークされたパターンハッシュのリスト
        """
        marked = []
        for pattern_hash, pattern in self.patterns.items():
            if pattern.get("is_good_pattern", False):
                continue  # 既にマーク済み
            
            if (pattern["success_rate"] >= min_success_rate and
                pattern["execution_count"] >= min_execution_count and
                pattern["avg_confidence"] >= min_avg_confidence):
                
                if max_avg_duration_ms is None or pattern["avg_duration_ms"] <= max_avg_duration_ms:
                    self.mark_as_good_pattern(pattern_hash)
                    marked.append(pattern_hash)
        
        logger.info(f"[PatternRegistry] Auto-marked {len(marked)} patterns as good")
        return marked
    
    def detect_and_mark_decay(
        self,
        recent_usage_stats: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> List[str]:
        """
        衰退しているパターンを検出してマーク
        
        Parameters
        ----------
        recent_usage_stats : Optional[Dict[str, Dict[str, Any]]]
            最近の使用統計
        
        Returns
        -------
        List[str]
            衰退としてマークされたパターンハッシュのリスト
        """
        try:
            from .pattern_decay import PatternDecay
            
            decay_detector = PatternDecay()
            
            if recent_usage_stats is None:
                # 使用統計がない場合は空の辞書を使用
                recent_usage_stats = {}
            
            decaying = decay_detector.detect_decaying_patterns(
                patterns=self.patterns,
                recent_usage_stats=recent_usage_stats,
            )
            
            decayed_hashes = []
            for decay_info in decaying:
                pattern_hash = decay_info["pattern_hash"]
                decay_reason = decay_info["decay_reason"]
                pattern = decay_info["pattern"]
                
                # パターンに衰退スコアを記録
                if pattern_hash in self.patterns:
                    self.patterns[pattern_hash]["decay_score"] = decay_info["decay_score"]
                    self.patterns[pattern_hash]["decay_reason"] = decay_reason
                    self.patterns[pattern_hash]["decayed_at"] = datetime.now(timezone.utc).isoformat()
                
                # 進化ログに記録
                if self.evolution_logger:
                    decay_detector.mark_pattern_as_decayed(
                        pattern_hash=pattern_hash,
                        decay_reason=decay_reason,
                        final_success_rate=pattern.get("success_rate", 0.0),
                        evolution_logger=self.evolution_logger,
                    )
                
                decayed_hashes.append(pattern_hash)
            
            if decayed_hashes:
                self._save()
                logger.info(f"[PatternRegistry] Marked {len(decayed_hashes)} patterns as decayed")
            
            return decayed_hashes
        except ImportError:
            logger.warning("[PatternRegistry] Pattern Decay not available")
            return []
    
    def abstract_pattern(self, step_sequence: List[str]) -> List[str]:
        """
        パターンを抽象化（具体的な Mini 名を汎用的な操作タイプに変換）
        
        Parameters
        ----------
        step_sequence : List[str]
            ステップシーケンス
        
        Returns
        -------
        List[str]
            抽象化されたステップシーケンス
        """
        # Mini 名から操作タイプへのマッピング
        mini_to_op = {
            "clarify": "analyze",
            "check": "validate",
            "fix": "repair",
            "generate": "create",
            "execute": "run",
        }
        
        abstracted = []
        for step in step_sequence:
            # Mini 名を操作タイプに変換（見つからない場合はそのまま）
            op = mini_to_op.get(step.lower(), step)
            abstracted.append(op)
        
        # 抽象化レベルを計算（1-5）
        abstraction_level = self._calculate_abstraction_level(step_sequence, abstracted)
        
        # 抽象化を記録
        if self.evolution_logger and step_sequence:
            pattern_hash = self._hash_pattern(step_sequence)
            self.evolution_logger.log_pattern_abstraction(
                pattern_hash=pattern_hash,
                abstracted_sequence=abstracted,
                abstraction_level=abstraction_level,
            )
        
        return abstracted
    
    def _calculate_abstraction_level(self, original: List[str], abstracted: List[str]) -> int:
        """
        抽象化レベルを計算（1-5）
        
        Parameters
        ----------
        original : List[str]
            元のシーケンス
        abstracted : List[str]
            抽象化されたシーケンス
        
        Returns
        -------
        int
            抽象化レベル（1-5）
        """
        if not original or not abstracted:
            return 1
        
        # 抽象化された要素の割合
        abstracted_count = sum(1 for o, a in zip(original, abstracted) if o != a)
        abstraction_ratio = abstracted_count / len(original) if original else 0.0
        
        # レベルを決定
        if abstraction_ratio >= 0.8:
            return 5
        elif abstraction_ratio >= 0.6:
            return 4
        elif abstraction_ratio >= 0.4:
            return 3
        elif abstraction_ratio >= 0.2:
            return 2
        else:
            return 1
    
    def find_transferable_patterns(
        self,
        target_task_type: str,
        current_step_history: List[str],
    ) -> List[Dict[str, Any]]:
        """
        転移可能なパターンを検索（他のタスクタイプから）
        
        Parameters
        ----------
        target_task_type : str
            ターゲットタスクタイプ
        current_step_history : List[str]
            現在のステップ履歴
        
        Returns
        -------
        List[Dict[str, Any]]
            転移可能なパターンのリスト
        """
        transferable = []
        
        # 現在のステップ履歴を抽象化
        abstracted_history = self.abstract_pattern(current_step_history)
        
        for pattern in self.get_good_patterns():
            pattern_seq = pattern.get("step_sequence", [])
            if not pattern_seq:
                continue
            
            # パターンを抽象化
            abstracted_pattern = self.abstract_pattern(pattern_seq)
            
            # 現在の履歴がパターンの先頭と一致するかチェック
            if len(abstracted_history) < len(abstracted_pattern):
                if abstracted_history == abstracted_pattern[:len(abstracted_history)]:
                    # 転移可能性スコアを計算
                    transfer_score = pattern.get("success_rate", 0.0) * pattern.get("avg_confidence", 0.0)
                    
                    transferable.append({
                        **pattern,
                        "transfer_score": transfer_score,
                        "abstracted_sequence": abstracted_pattern,
                    })
        
        # 転移スコアでソート
        transferable.sort(key=lambda x: x.get("transfer_score", 0.0), reverse=True)
        return transferable
    
    def get_pattern_compatibility_matrix(self) -> Dict[str, Dict[str, float]]:
        """
        タスクごとのパターン適用互換表を生成
        
        Returns
        -------
        Dict[str, Dict[str, float]]
            タスクタイプ → パターンハッシュ → 互換性スコア
        """
        compatibility = {}
        
        # すべての Good Pattern を取得
        good_patterns = self.get_good_patterns()
        
        # 各パターンのメタデータからタスクタイプを抽出
        for pattern in good_patterns:
            pattern_hash = pattern.get("pattern_hash", "")
            metadata = pattern.get("metadata", {})
            task_types = metadata.get("task_types", [])
            
            if not task_types:
                # メタデータにタスクタイプがない場合は、パターン自体を汎用として扱う
                task_types = ["*"]  # ワイルドカード
            
            for task_type in task_types:
                if task_type not in compatibility:
                    compatibility[task_type] = {}
                
                # 互換性スコア = 成功率 × 信頼度
                compatibility[task_type][pattern_hash] = (
                    pattern.get("success_rate", 0.0) * pattern.get("avg_confidence", 0.0)
                )
        
        return compatibility

