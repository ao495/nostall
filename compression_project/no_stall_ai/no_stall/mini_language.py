"""
mini_language.py
Mini Language - NoStall OS 内部記号言語

ZeroToken v2 を基盤とした、最適化された内部記号言語
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional, Tuple
from dataclasses import dataclass
from enum import Enum
import json
import hashlib
import logging

logger = logging.getLogger("mini_language")


class SymbolType(Enum):
    """記号タイプ"""
    MINI_CALL = "mini_call"  # Mini呼び出し
    PATTERN_REF = "pattern_ref"  # パターン参照
    CONTEXT = "context"  # コンテキスト
    RESULT = "result"  # 結果
    METADATA = "metadata"  # メタデータ


@dataclass
class MiniSymbol:
    """
    Mini Language の記号
    
    ZeroToken v2 と統合された最適化された記号表現
    """
    symbol_type: SymbolType
    symbol_id: str  # 短いID（例: "m1", "p2", "c3"）
    content: Dict[str, Any]  # 記号の内容
    compressed: bool = False  # 圧縮済みかどうか
    latent_id: Optional[int] = None  # Latent ID（ZeroToken v2用）


class MiniLanguage:
    """
    Mini Language - NoStall OS 内部記号言語
    
    ZeroToken v2 / Pattern Registry / HSA と統合された記号言語
    """
    
    def __init__(
        self,
        pattern_registry: Optional[Any] = None,
        hsa_memory: Optional[Any] = None,
    ):
        """
        Parameters
        ----------
        pattern_registry : Optional[Any]
            PatternRegistry インスタンス
        hsa_memory : Optional[Any]
            HSAMemory インスタンス
        """
        self.pattern_registry = pattern_registry
        self.hsa_memory = hsa_memory
        
        # 記号辞書（symbol_id → MiniSymbol）
        self.symbol_dict: Dict[str, MiniSymbol] = {}
        
        # 逆引き辞書（content hash → symbol_id）
        self.content_to_symbol: Dict[str, str] = {}
        
        # 記号カウンター
        self._mini_counter = 0
        self._pattern_counter = 0
        self._context_counter = 0
        
        # ZeroToken v2 エンコーダー
        self._latent_encoder = None
        try:
            from .zero_token_v2 import LatentEncoder
            self._latent_encoder = LatentEncoder()
            logger.info("[MiniLanguage] ZeroToken v2 encoder initialized")
        except ImportError:
            logger.warning("[MiniLanguage] ZeroToken v2 encoder not available")
    
    def encode_mini_call(
        self,
        mini_name: str,
        operation: str,
        params: Dict[str, Any],
    ) -> MiniSymbol:
        """
        Mini呼び出しを記号化
        
        Parameters
        ----------
        mini_name : str
            Mini名
        operation : str
            操作
        params : Dict[str, Any]
            パラメータ
        
        Returns
        -------
        MiniSymbol
            記号化されたMini呼び出し
        """
        content = {
            "mini": mini_name,
            "op": operation,
            "params": params,
        }
        
        # 既存の記号を検索
        content_hash = self._hash_content(content)
        if content_hash in self.content_to_symbol:
            symbol_id = self.content_to_symbol[content_hash]
            return self.symbol_dict[symbol_id]
        
        # 新しい記号を作成
        self._mini_counter += 1
        symbol_id = f"m{self._mini_counter}"
        
        # Latent IDを取得（ZeroToken v2統合）
        latent_id = None
        if self._latent_encoder:
            try:
                latent_data = self._latent_encoder.encode(content)
                latent_id = latent_data.get("latent_ids", [0])[0] if latent_data.get("latent_ids") else None
            except Exception:
                pass
        
        symbol = MiniSymbol(
            symbol_type=SymbolType.MINI_CALL,
            symbol_id=symbol_id,
            content=content,
            latent_id=latent_id,
        )
        
        self.symbol_dict[symbol_id] = symbol
        self.content_to_symbol[content_hash] = symbol_id
        
        return symbol
    
    def encode_pattern_ref(
        self,
        pattern_hash: str,
        pattern_metadata: Optional[Dict[str, Any]] = None,
    ) -> MiniSymbol:
        """
        パターン参照を記号化
        
        Parameters
        ----------
        pattern_hash : str
            パターンハッシュ
        pattern_metadata : Optional[Dict[str, Any]]
            パターンメタデータ
        
        Returns
        -------
        MiniSymbol
            記号化されたパターン参照
        """
        content = {
            "pattern_hash": pattern_hash,
            "metadata": pattern_metadata or {},
        }
        
        # 既存の記号を検索
        content_hash = self._hash_content(content)
        if content_hash in self.content_to_symbol:
            symbol_id = self.content_to_symbol[content_hash]
            return self.symbol_dict[symbol_id]
        
        # 新しい記号を作成
        self._pattern_counter += 1
        symbol_id = f"p{self._pattern_counter}"
        
        # Pattern Registryから情報を取得
        if self.pattern_registry and pattern_hash in self.pattern_registry.patterns:
            pattern = self.pattern_registry.patterns[pattern_hash]
            content["success_rate"] = pattern.get("success_rate", 0.0)
            content["avg_confidence"] = pattern.get("avg_confidence", 0.0)
        
        symbol = MiniSymbol(
            symbol_type=SymbolType.PATTERN_REF,
            symbol_id=symbol_id,
            content=content,
        )
        
        self.symbol_dict[symbol_id] = symbol
        self.content_to_symbol[content_hash] = symbol_id
        
        return symbol
    
    def encode_context(
        self,
        context_data: Dict[str, Any],
        task_type: Optional[str] = None,
    ) -> MiniSymbol:
        """
        コンテキストを記号化
        
        Parameters
        ----------
        context_data : Dict[str, Any]
            コンテキストデータ
        task_type : Optional[str]
            タスクタイプ（HSA統合用）
        
        Returns
        -------
        MiniSymbol
            記号化されたコンテキスト
        """
        content = context_data.copy()
        
        # HSA Memoryから関連情報を取得
        if self.hsa_memory and task_type:
            try:
                task_summary = self.hsa_memory.get_task_summary(task_type)
                if task_summary:
                    content["hsa_hints"] = {
                        "typical_steps": task_summary.get("typical_steps", []),
                        "recommended_minis": task_summary.get("top_minis", []),
                    }
            except Exception:
                pass
        
        # 既存の記号を検索
        content_hash = self._hash_content(content)
        if content_hash in self.content_to_symbol:
            symbol_id = self.content_to_symbol[content_hash]
            return self.symbol_dict[symbol_id]
        
        # 新しい記号を作成
        self._context_counter += 1
        symbol_id = f"c{self._context_counter}"
        
        symbol = MiniSymbol(
            symbol_type=SymbolType.CONTEXT,
            symbol_id=symbol_id,
            content=content,
        )
        
        self.symbol_dict[symbol_id] = symbol
        self.content_to_symbol[content_hash] = symbol_id
        
        return symbol
    
    def decode_symbol(self, symbol_id: str) -> Optional[MiniSymbol]:
        """
        記号をデコード
        
        Parameters
        ----------
        symbol_id : str
            記号ID
        
        Returns
        -------
        Optional[MiniSymbol]
            記号（見つからない場合 None）
        """
        return self.symbol_dict.get(symbol_id)
    
    def encode_sequence(
        self,
        sequence: List[Dict[str, Any]],
        task_type: Optional[str] = None,
    ) -> List[MiniSymbol]:
        """
        シーケンスを記号化
        
        Parameters
        ----------
        sequence : List[Dict[str, Any]]
            シーケンス（Mini呼び出し、パターン参照など）
        task_type : Optional[str]
            タスクタイプ
        
        Returns
        -------
        List[MiniSymbol]
            記号化されたシーケンス
        """
        symbols = []
        
        for item in sequence:
            if "mini" in item and "op" in item:
                # Mini呼び出し
                symbol = self.encode_mini_call(
                    mini_name=item["mini"],
                    operation=item["op"],
                    params=item.get("params", {}),
                )
                symbols.append(symbol)
            elif "pattern_hash" in item:
                # パターン参照
                symbol = self.encode_pattern_ref(
                    pattern_hash=item["pattern_hash"],
                    pattern_metadata=item.get("metadata"),
                )
                symbols.append(symbol)
            elif "context" in item:
                # コンテキスト
                symbol = self.encode_context(
                    context_data=item["context"],
                    task_type=task_type,
                )
                symbols.append(symbol)
        
        return symbols
    
    def compress_sequence(self, symbols: List[MiniSymbol]) -> Dict[str, Any]:
        """
        シーケンスを圧縮（ZeroToken v2統合）
        
        Parameters
        ----------
        symbols : List[MiniSymbol]
            記号シーケンス
        
        Returns
        -------
        Dict[str, Any]
            圧縮されたシーケンス
        """
        if not self._latent_encoder:
            # Latentエンコーダーがない場合は簡易圧縮
            return {
                "symbol_ids": [s.symbol_id for s in symbols],
                "compressed": False,
            }
        
        # 各記号の内容をエンコード
        latent_ids = []
        for symbol in symbols:
            if symbol.latent_id:
                latent_ids.append(symbol.latent_id)
            else:
                # Latent IDがない場合は新規エンコード
                latent_data = self._latent_encoder.encode(symbol.content)
                latent_id = latent_data.get("latent_ids", [0])[0] if latent_data.get("latent_ids") else None
                symbol.latent_id = latent_id
                if latent_id:
                    latent_ids.append(latent_id)
        
        return {
            "symbol_ids": [s.symbol_id for s in symbols],
            "latent_ids": latent_ids,
            "compressed": True,
            "compression_ratio": len(latent_ids) / (sum(len(json.dumps(s.content, ensure_ascii=False)) for s in symbols) or 1) if symbols else 0.0,
        }
    
    def _hash_content(self, content: Dict[str, Any]) -> str:
        """コンテンツのハッシュを生成"""
        content_str = json.dumps(content, sort_keys=True, ensure_ascii=False)
        return hashlib.md5(content_str.encode()).hexdigest()[:16]
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        統計情報を取得
        
        Returns
        -------
        Dict[str, Any]
            統計情報
        """
        return {
            "total_symbols": len(self.symbol_dict),
            "mini_calls": self._mini_counter,
            "pattern_refs": self._pattern_counter,
            "contexts": self._context_counter,
            "compression_available": self._latent_encoder is not None,
        }

