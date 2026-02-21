"""
zero_token_v2.py
Zero-Token Communication v2 - Latent直結通信

記号 -> ID -> 短トークン に圧縮し, 将来的には hidden state / KV-cache を直接転送
"""
from __future__ import annotations

from typing import Dict, Any, List, Optional
import json
import hashlib
import logging
import time

from .compression_telemetry import log_compression_run

logger = logging.getLogger("zero_token_v2")


class LatentEncoder:
    """
    Latent エンコーダー
    
    記号 -> ID -> 短トークン に圧縮
    """
    
    def __init__(self):
        self.symbol_to_id: Dict[str, int] = {}
        self.id_to_symbol: Dict[int, str] = {}
        self.next_id = 1
        self.compression_ratio = 0.1  # 10%に圧縮(目標)
        
        # よく使われる記号を事前登録
        self._initialize_common_symbols()
    
    def _initialize_common_symbols(self) -> None:
        """よく使われる記号を事前登録"""
        common_symbols = [
            "op", "intent", "result", "next", "confidence",
            "clarify", "generate", "check", "fix", "execute",
            "ok", "error", "done", "abort",
            "task_type", "target", "metadata",
            "create_mini", "fix_error", "analyze", "verify",
            "partial", "success", "failure",
        ]
        
        for symbol in common_symbols:
            self._register_symbol(symbol)
    
    def encode_task(
        self,
        task_type: str,
        subtask: Optional[str] = None,
        meta: Optional[Dict[str, Any]] = None,
    ) -> int:
        """
        タスク情報をLatent IDにエンコード
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        subtask : Optional[str]
            サブタスク
        meta : Optional[Dict[str, Any]]
            メタデータ
        
        Returns
        -------
        int
            Latent ID
        """
        # タスク情報を記号列に変換
        parts = [task_type]
        if subtask:
            parts.append(subtask)
        if meta:
            # メタデータの重要なキーを追加
            important_keys = ["pattern_hint", "mini_name", "target"]
            for key in important_keys:
                if key in meta:
                    parts.append(f"{key}:{meta[key]}")
        
        key = "|".join(parts)
        return self._register_symbol(key)
    
    def decode_task(self, token_id: int) -> Optional[Dict[str, Any]]:
        """
        Latent IDからタスク情報をデコード
        
        Parameters
        ----------
        token_id : int
            Latent ID
        
        Returns
        -------
        Optional[Dict[str, Any]]
            タスク情報(task_type, subtask, meta)
        """
        symbol = self.id_to_symbol.get(token_id)
        if not symbol:
            return None
        
        parts = symbol.split("|")
        result = {"task_type": parts[0] if parts else ""}
        
        if len(parts) > 1:
            result["subtask"] = parts[1]
        
        if len(parts) > 2:
            meta = {}
            for part in parts[2:]:
                if ":" in part:
                    key, value = part.split(":", 1)
                    meta[key] = value
            if meta:
                result["meta"] = meta
        
        return result
    
    def _register_symbol(self, symbol: str) -> int:
        """
        記号を登録
        
        Parameters
        ----------
        symbol : str
            記号
        
        Returns
        -------
        int
            記号ID
        """
        if symbol not in self.symbol_to_id:
            symbol_id = self.next_id
            self.symbol_to_id[symbol] = symbol_id
            self.id_to_symbol[symbol_id] = symbol
            self.next_id += 1
            return symbol_id
        return self.symbol_to_id[symbol]
    
    def encode(self, symbolic_json: Dict[str, Any]) -> Dict[str, Any]:
        """
        記号JSONをLatent表現にエンコード
        
        Parameters
        ----------
        symbolic_json : Dict[str, Any]
            記号JSON
        
        Returns
        -------
        Dict[str, Any]
            {
                "latent_ids": [1, 2, 3, ...],
                "short_tokens": ["op", "intent", ...],
                "compression_ratio": 0.1,
                "original_size": 100,
                "compressed_size": 10,
            }
        """
        # 記号を抽出してIDに変換
        latent_ids = []
        short_tokens = []
        
        def encode_value(value: Any) -> Any:
            """値を再帰的にエンコード"""
            if isinstance(value, str):
                # 記号として登録
                symbol_id = self._register_symbol(value)
                latent_ids.append(symbol_id)
                short_tokens.append(value[:3])  # 最初の3文字
                return symbol_id
            elif isinstance(value, dict):
                return {k: encode_value(v) for k, v in value.items()}
            elif isinstance(value, list):
                return [encode_value(v) for v in value]
            else:
                return value
        
        encoded = encode_value(symbolic_json)
        
        # 圧縮率を計算
        original_size = len(json.dumps(symbolic_json, ensure_ascii=False))
        compressed_size = len(json.dumps(encoded, ensure_ascii=False))
        compression_ratio = compressed_size / original_size if original_size > 0 else 0.0
        
        return {
            "latent_ids": latent_ids,
            "short_tokens": short_tokens,
            "encoded_data": encoded,
            "compression_ratio": compression_ratio,
            "original_size": original_size,
            "compressed_size": compressed_size,
        }
    
    def decode(self, latent_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Latent表現を記号JSONにデコード
        
        Parameters
        ----------
        latent_data : Dict[str, Any]
            Latent表現
        
        Returns
        -------
        Dict[str, Any]
            記号JSON
        """
        encoded_data = latent_data.get("encoded_data", {})
        
        def decode_value(value: Any) -> Any:
            """値を再帰的にデコード"""
            if isinstance(value, int) and value in self.id_to_symbol:
                return self.id_to_symbol[value]
            elif isinstance(value, dict):
                return {k: decode_value(v) for k, v in value.items()}
            elif isinstance(value, list):
                return [decode_value(v) for v in value]
            else:
                return value
        
        return decode_value(encoded_data)

class ZeroTokenRouterV2:
    """
    Zero-Token Router v2
    
    Latent 通信を使用したルーティング
    既存の ZeroTokenRouter をラップして, 通信コストを削減
    """
    
    def __init__(self, base_router: Optional[Any] = None):
        """
        Parameters
        ----------
        base_router : Optional[Any]
            ベースとなる ZeroTokenRouter(v1)
        """
        self.encoder = LatentEncoder()
        self.base_router = base_router
        self.token_stats: List[Dict[str, Any]] = []  # トークン削減統計
    
    def __getattr__(self, name: str):
        """
        未定義の属性は base_router に委譲
        (dispatch, select_mini, route など)
        """
        if self.base_router:
            return getattr(self.base_router, name)
        raise AttributeError(f"'{type(self).__name__}' object has no attribute '{name}'")
    
    def dispatch(self, request, timeout: float = 10.0):
        """
        dispatch を明示的に委譲（op を mini_name に変換してから委譲）
        """
        if not self.base_router:
            raise ValueError("base_router is required for dispatch")
        
        # op を mini_name に変換
        mini_name = self.select_mini(request.op)
        
        if not mini_name:
            # ZeroTokenResponse を返す
            from .zero_token_types import ZeroTokenResponse
            return ZeroTokenResponse(
                result="error",
                next="abort",
                confidence=0.0,
                error={
                    "code": "UNKNOWN_OP",
                    "message": f"Unknown operation: {request.op}",
                    "suggestion": "abort"
                }
            )
        
        # request.op を mini_name に変換した新しいリクエストを作成
        # Pydanticモデルなので、copy() または model_copy() を使用
        if hasattr(request, 'model_copy'):
            # Pydantic v2
            modified_request = request.model_copy(update={"op": mini_name})
        elif hasattr(request, 'copy'):
            # Pydantic v1
            modified_request = request.copy(update={"op": mini_name})
        else:
            # フォールバック: 辞書として扱う
            request_dict = request.model_dump() if hasattr(request, 'model_dump') else request.dict()
            request_dict["op"] = mini_name
            from .zero_token_types import ZeroTokenRequest
            modified_request = ZeroTokenRequest(**request_dict)
        
        # base_router に委譲
        return self.base_router.dispatch(modified_request, timeout=timeout)
    
    def select_mini(self, op: str):
        """
        select_mini を明示的に委譲（デバッグ用）
        """
        if not self.base_router:
            raise ValueError("base_router is required for select_mini")
        return self.base_router.select_mini(op)
    
    def route_latent(
        self,
        latent_request: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Latent リクエストをルーティング
        
        Parameters
        ----------
        latent_request : Dict[str, Any]
            Latent リクエスト
        
        Returns
        -------
        Dict[str, Any]
            Latent レスポンス
        """
        # Latent をデコード
        decoded_request = self.encoder.decode(latent_request)
        
        # v1 Router でルーティング(既存のロジックを使用)
        if self.base_router:
            response = self.base_router.route(decoded_request)
        else:
            # フォールバック
            response = {"result": "ok", "next": "done"}
        
        # レスポンスを Latent にエンコード
        latent_response = self.encoder.encode(response)
        
        return latent_response
    
    def encode_request(self, request: Dict[str, Any]) -> Dict[str, Any]:
        """
        リクエストをLatent表現にエンコード
        
        Parameters
        ----------
        request : Dict[str, Any]
            通常のリクエスト
        
        Returns
        -------
        Dict[str, Any]
            Latent表現
        """
        return self.encoder.encode(request)
    
    def decode_response(self, latent_response: Dict[str, Any]) -> Dict[str, Any]:
        """
        Latentレスポンスをデコード
        
        Parameters
        ----------
        latent_response : Dict[str, Any]
            Latent表現
        
        Returns
        -------
        Dict[str, Any]
            通常のレスポンス
        """
        return self.encoder.decode(latent_response)
    
    def _estimate_tokens(self, data: Dict[str, Any]) -> int:
        """
        データのトークン数を推定(簡易版)
        
        Parameters
        ----------
        data : Dict[str, Any]
            データ
        
        Returns
        -------
        int
            推定トークン数
        """
        # 簡易版: 文字数 / 4 で推定(1トークン ≈ 4文字)
        json_str = json.dumps(data, ensure_ascii=False)
        return len(json_str) // 4
    
    def _estimate_tokens_latent(self, latent_data: Dict[str, Any]) -> int:
        """
        Latentデータのトークン数を推定
        
        Parameters
        ----------
        latent_data : Dict[str, Any]
            Latentデータ
        
        Returns
        -------
        int
            推定トークン数
        """
        # Latent IDの数 + メタデータのトークン数
        latent_ids = latent_data.get("latent_ids", [])
        meta_tokens = len(json.dumps(latent_data.get("encoded_data", {}), ensure_ascii=False)) // 4
        return len(latent_ids) + meta_tokens
    
    def execute_loop(
        self,
        initial_request: Any,
        max_iterations: int = 10,
        use_planning: bool = True,
    ) -> tuple:
        """
        Zero-Token Loop を実行(v2版: Latent圧縮付き)
        
        Parameters
        ----------
        initial_request : Any
            初期リクエスト(ZeroTokenRequest)
        max_iterations : int
            最大反復回数
        use_planning : bool
            プランニングを使用するか
        
        Returns
        -------
        tuple
            (history, step_durations, pattern_usage, plan_info, zero_token_stats)
        """
        if not self.base_router:
            raise ValueError("base_router is required for execute_loop")

        start_time = time.monotonic()
        
        # 1. 元のリクエストから planning context を構築
        try:
            planning_context = self.base_router._build_planning_context(initial_request)
        except Exception as e:
            logger.warning(f"[ZeroTokenRouterV2] Failed to build planning context: {e}")
            planning_context = None
        
        # 2. 圧縮前トークン推定(リクエスト全体)
        request_dict = initial_request.model_dump() if hasattr(initial_request, 'model_dump') else initial_request.dict() if hasattr(initial_request, 'dict') else {}
        original_token_est = self._estimate_tokens(request_dict)
        
        # 3. Latent にエンコード(planning context の主要部分)
        if planning_context:
            context_dict = {
                "task_type": getattr(planning_context, 'task_type', ''),
                "target": getattr(planning_context, 'target', ''),
                "initial_context": getattr(planning_context, 'initial_context', {}),
            }
        else:
            # planning_context が取得できない場合はリクエストから直接取得
            context_dict = {
                "task_type": getattr(initial_request, 'intent', ''),
                "target": request_dict.get('args', {}).get('target', '') if isinstance(request_dict.get('args'), dict) else '',
                "initial_context": request_dict.get('args', {}),
            }
        
        latent_plan = self.encoder.encode(context_dict)
        
        # 4. 既存の execute_loop を呼び出し
        result = self.base_router.execute_loop(
            initial_request,
            max_iterations=max_iterations,
            use_planning=use_planning,
        )
        
        # 5. 圧縮後トークン推定
        compressed_token_est = self._estimate_tokens_latent(latent_plan)
        
        # 6. トークン削減統計を計算
        saving_ratio = (original_token_est - compressed_token_est) / original_token_est if original_token_est > 0 else 0.0
        task_type = context_dict.get("task_type", "unknown")
        elapsed_ms = int((time.monotonic() - start_time) * 1000)

        zero_token_stats = {
            "original_tokens": original_token_est,
            "compressed_tokens": compressed_token_est,
            "saving_ratio": saving_ratio,
            "saved_tokens": original_token_est - compressed_token_est,
            "elapsed_ms": elapsed_ms,
        }

        # 7. 統計を記録
        log_compression_run(
            source="ZeroTokenRouterV2.execute_loop",
            input_tokens=original_token_est,
            output_tokens=compressed_token_est,
            compression_mode="latent_plan",
            elapsed_ms=elapsed_ms,
            extra={
                "task_type": task_type,
                "use_planning": use_planning,
                "max_iterations": max_iterations,
            },
        )

        self.token_stats.append({
            "task_type": task_type,
            **zero_token_stats,
        })
        
        logger.info(
            f"[ZeroTokenRouterV2] Token compression: "
            f"{original_token_est} -> {compressed_token_est} "
            f"(saving: {saving_ratio:.2%})"
        )
        
        # 8. 結果に zero_token_stats を追加
        # result は (history, step_durations, pattern_usage) または (history, step_durations, pattern_usage, plan_info)
        if len(result) == 4:
            return (*result, zero_token_stats)
        elif len(result) == 3:
            return (*result, None, zero_token_stats)
        else:
            return result + (zero_token_stats,)
    
    def get_token_statistics(self) -> Dict[str, Any]:
        """
        トークン削減統計を取得
        
        Returns
        -------
        Dict[str, Any]
            統計情報
        """
        if not self.token_stats:
            return {
                "total_loops": 0,
                "avg_saving_ratio": 0.0,
                "total_saved_tokens": 0,
            }
        
        total_loops = len(self.token_stats)
        avg_saving_ratio = sum(s["saving_ratio"] for s in self.token_stats) / total_loops
        total_saved_tokens = sum(s["saved_tokens"] for s in self.token_stats)
        
        # タスクタイプ別統計
        task_type_stats: Dict[str, List[float]] = {}
        for stat in self.token_stats:
            task_type = stat.get("task_type", "unknown")
            if task_type not in task_type_stats:
                task_type_stats[task_type] = []
            task_type_stats[task_type].append(stat["saving_ratio"])
        
        task_type_avg = {
            task_type: sum(ratios) / len(ratios)
            for task_type, ratios in task_type_stats.items()
        }
        
        return {
            "total_loops": total_loops,
            "avg_saving_ratio": avg_saving_ratio,
            "total_saved_tokens": total_saved_tokens,
            "task_type_stats": task_type_avg,
        }


class HiddenStateTransfer:
    """
    Hidden State / KV-Cache 転送(将来実装)
    
    ローカルLLMの hidden state を直接転送
    """
    
    def __init__(self):
        self.transfer_enabled = False  # 将来的に有効化
    
    def transfer_hidden_state(
        self,
        source_mini: str,
        target_mini: str,
        hidden_state: Any,
    ) -> bool:
        """
        Hidden State を転送
        
        将来的にローカルLLM間で直接転送
        
        Parameters
        ----------
        source_mini : str
            送信元Mini
        target_mini : str
            送信先Mini
        hidden_state : Any
            Hidden State データ
        
        Returns
        -------
        bool
            転送成功
        """
        if not self.transfer_enabled:
            logger.warning("[HiddenStateTransfer] Transfer not enabled yet")
            return False
        
        # 将来的な実装
        # 1. source_mini から hidden state を取得
        # 2. target_mini に hidden state を転送
        # 3. target_mini が hidden state を利用して処理を継続
        
        return False
    
    def decode_response(self, latent_response: Dict[str, Any]) -> Dict[str, Any]:
        """
        Latentレスポンスをデコード
        
        Parameters
        ----------
        latent_response : Dict[str, Any]
            Latent表現
        
        Returns
        -------
        Dict[str, Any]
            通常のレスポンス
        """
        return self.encoder.decode(latent_response)
    
    def _estimate_tokens(self, data: Dict[str, Any]) -> int:
        """
        データのトークン数を推定(簡易版)
        
        Parameters
        ----------
        data : Dict[str, Any]
            データ
        
        Returns
        -------
        int
            推定トークン数
        """
        # 簡易版: 文字数 / 4 で推定(1トークン ≈ 4文字)
        json_str = json.dumps(data, ensure_ascii=False)
        return len(json_str) // 4
    
    def _estimate_tokens_latent(self, latent_data: Dict[str, Any]) -> int:
        """
        Latentデータのトークン数を推定
        
        Parameters
        ----------
        latent_data : Dict[str, Any]
            Latentデータ
        
        Returns
        -------
        int
            推定トークン数
        """
        # Latent IDの数 + メタデータのトークン数
        latent_ids = latent_data.get("latent_ids", [])
        meta_tokens = len(json.dumps(latent_data.get("encoded_data", {}), ensure_ascii=False)) // 4
        return len(latent_ids) + meta_tokens
    
    def execute_loop(
        self,
        initial_request: Any,
        max_iterations: int = 10,
        use_planning: bool = True,
    ) -> tuple:
        """
        Zero-Token Loop を実行(v2版: Latent圧縮付き)
        
        Parameters
        ----------
        initial_request : Any
            初期リクエスト(ZeroTokenRequest)
        max_iterations : int
            最大反復回数
        use_planning : bool
            プランニングを使用するか
        
        Returns
        -------
        tuple
            (history, step_durations, pattern_usage, plan_info, zero_token_stats)
        """
        if not self.base_router:
            raise ValueError("base_router is required for execute_loop")
        
        # 1. 元のリクエストから planning context を構築
        try:
            planning_context = self.base_router._build_planning_context(initial_request)
        except Exception as e:
            logger.warning(f"[ZeroTokenRouterV2] Failed to build planning context: {e}")
            planning_context = None
        
        # 2. 圧縮前トークン推定(リクエスト全体)
        request_dict = initial_request.model_dump() if hasattr(initial_request, 'model_dump') else initial_request.dict() if hasattr(initial_request, 'dict') else {}
        original_token_est = self._estimate_tokens(request_dict)
        
        # 3. Latent にエンコード(planning context の主要部分)
        if planning_context:
            context_dict = {
                "task_type": getattr(planning_context, 'task_type', ''),
                "target": getattr(planning_context, 'target', ''),
                "initial_context": getattr(planning_context, 'initial_context', {}),
            }
        else:
            # planning_context が取得できない場合はリクエストから直接取得
            context_dict = {
                "task_type": getattr(initial_request, 'intent', ''),
                "target": request_dict.get('args', {}).get('target', '') if isinstance(request_dict.get('args'), dict) else '',
                "initial_context": request_dict.get('args', {}),
            }
        
        latent_plan = self.encoder.encode(context_dict)
        
        # 4. 既存の execute_loop を呼び出し
        result = self.base_router.execute_loop(
            initial_request,
            max_iterations=max_iterations,
            use_planning=use_planning,
        )
        
        # 5. 圧縮後トークン推定
        compressed_token_est = self._estimate_tokens_latent(latent_plan)
        
        # 6. トークン削減統計を計算
        saving_ratio = (original_token_est - compressed_token_est) / original_token_est if original_token_est > 0 else 0.0
        
        zero_token_stats = {
            "original_tokens": original_token_est,
            "compressed_tokens": compressed_token_est,
            "saving_ratio": saving_ratio,
            "saved_tokens": original_token_est - compressed_token_est,
        }
        
        # 7. 統計を記録
        task_type = context_dict.get("task_type", "unknown")
        self.token_stats.append({
            "task_type": task_type,
            **zero_token_stats,
        })
        
        logger.info(
            f"[ZeroTokenRouterV2] Token compression: "
            f"{original_token_est} -> {compressed_token_est} "
            f"(saving: {saving_ratio:.2%})"
        )
        
        # 8. 結果に zero_token_stats を追加
        # result は (history, step_durations, pattern_usage) または (history, step_durations, pattern_usage, plan_info)
        if len(result) == 4:
            return (*result, zero_token_stats)
        elif len(result) == 3:
            return (*result, None, zero_token_stats)
        else:
            return result + (zero_token_stats,)
    
    def get_token_statistics(self) -> Dict[str, Any]:
        """
        トークン削減統計を取得
        
        Returns
        -------
        Dict[str, Any]
            統計情報
        """
        if not self.token_stats:
            return {
                "total_loops": 0,
                "avg_saving_ratio": 0.0,
                "total_saved_tokens": 0,
            }
        
        total_loops = len(self.token_stats)
        avg_saving_ratio = sum(s["saving_ratio"] for s in self.token_stats) / total_loops
        total_saved_tokens = sum(s["saved_tokens"] for s in self.token_stats)
        
        # タスクタイプ別統計
        task_type_stats: Dict[str, List[float]] = {}
        for stat in self.token_stats:
            task_type = stat.get("task_type", "unknown")
            if task_type not in task_type_stats:
                task_type_stats[task_type] = []
            task_type_stats[task_type].append(stat["saving_ratio"])
        
        task_type_avg = {
            task_type: sum(ratios) / len(ratios)
            for task_type, ratios in task_type_stats.items()
        }
        
        return {
            "total_loops": total_loops,
            "avg_saving_ratio": avg_saving_ratio,
            "total_saved_tokens": total_saved_tokens,
            "task_type_stats": task_type_avg,
        }
