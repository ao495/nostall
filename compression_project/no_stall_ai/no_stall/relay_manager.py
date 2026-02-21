"""
relay_manager.py
Relay Manager - Mini → Commander → Meta リレー管理

各レベルの処理を順に試し、解決したらそこで止めて返す。
"""
import logging
import os
from typing import Dict, Any, Optional
from datetime import datetime

# ====== ログ設定 ======
# 詳細ログモード（True: 詳細出力, False: 軽量出力）
VERBOSE_LOG = True  # 環境変数 VERBOSE_LOG で上書き可能

if "VERBOSE_LOG" in os.environ:
    VERBOSE_LOG = os.environ["VERBOSE_LOG"].lower() in ("true", "1", "yes")

# commander.py から関数をインポート
# importlib を使用してファイルを直接ロード（commander/ フォルダとの名前衝突を回避）
import importlib.util
from pathlib import Path

# Connectivity Checker import
from no_stall_ai.no_stall.mini_connectivity import ConnectivityChecker

# commander.py を遅延インポート（循環インポートを回避）
_commander_module = None
_commander_file_path = Path(__file__).parent / "commander.py"

def _get_commander_module():
    """
    commander.py モジュールを遅延ロード
    
    Returns
    -------
    module
        commander.py モジュール
    """
    global _commander_module
    if _commander_module is None:
        spec = importlib.util.spec_from_file_location("no_stall_ai.no_stall.commander", _commander_file_path)
        _commander_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(_commander_module)
    return _commander_module

def _get_commander_function(func_name: str, fallback_name: Optional[str] = None):
    """
    commander.py から関数を取得（遅延ロード）
    
    Parameters
    ----------
    func_name : str
        関数名
    fallback_name : Optional[str]
        フォールバック関数名
    
    Returns
    -------
    callable or None
        関数（存在しない場合はNone）
    """
    try:
        commander_module = _get_commander_module()
        func = getattr(commander_module, func_name, None)
        if func is None and fallback_name:
            func = getattr(commander_module, fallback_name, None)
        return func
    except Exception as e:
        logging.getLogger(__name__).warning(f"[RelayManager] Failed to load commander function {func_name}: {e}")
        return None

# 関数を遅延ロード用のラッパーとして定義
def run_clarify_commit_flow(*args, **kwargs):
    """run_clarify_commit_flow の遅延ロードラッパー"""
    func = _get_commander_function('run_clarify_commit_pipeline', 'run_clarify_commit_flow')
    if func is None:
        raise ImportError("run_clarify_commit_flow function not found in commander.py")
    return func(*args, **kwargs)

def run_parallel_commit_flow(*args, **kwargs):
    """run_parallel_commit_flow の遅延ロードラッパー"""
    func = _get_commander_function('run_parallel_commit_flow')
    if func is None:
        raise ImportError("run_parallel_commit_flow function not found in commander.py")
    return func(*args, **kwargs)

def run_clarify_commit_finalize_flow(*args, **kwargs):
    """run_clarify_commit_finalize_flow の遅延ロードラッパー"""
    func = _get_commander_function('run_clarify_commit_finalize_flow')
    if func is None:
        raise ImportError("run_clarify_commit_finalize_flow function not found in commander.py")
    return func(*args, **kwargs)


class RelayManager:
    """
    Relay Manager
    
    リレー実行フロー:
    L0: Connectivity Check → L1: Commander Clarify → L2: Commander Parallel → L3: Meta
    
    各レベルを順に試し、「解決したらそこで止めて返す」。
    
    Level 0 (L0): Connectivity Check
        - Hub に繋がるか確認
        - 稼働中 Mini 数を確認
        - ClarifyMini / CommitMini の有無を確認
        - 重大な問題がある場合は L1〜L3 をスキップする（設定可能）
    
    Level 1 (L1): Commander Clarify
        - ClarifyMini を使用して Clarify → Commit フローを実行
    
    Level 2 (L2): Commander Parallel
        - 複数の CommitMini を並列実行して最適な結果を選択
    
    Level 3 (L3): Meta / Recovery
        - メタレイヤーでのリカバリ処理（将来実装予定）
    """
    
    def __init__(
        self,
        logger=None,
        enable_meta: bool = True,
        enable_connectivity_check: bool = True,
        hub_api_url: str = "http://127.0.0.1:8100",
        skip_on_connectivity_failure: bool = False
    ):
        """
        初期化
        
        Parameters
        ----------
        logger : logging.Logger, optional
            ロガー。None の場合は自動生成
        enable_meta : bool
            Meta レイヤー呼び出しの ON/OFF フラグ（デフォルト: True）
        enable_connectivity_check : bool
            Connectivity Check の ON/OFF フラグ（デフォルト: True）
        hub_api_url : str
            Hub API の URL（デフォルト: "http://127.0.0.1:8100"）
        skip_on_connectivity_failure : bool
            Connectivity Check が失敗した場合に L1〜L3 をスキップするフラグ（デフォルト: False）
        """
        if logger is None:
            self.logger = logging.getLogger(__name__)
        else:
            self.logger = logger
        self.enable_meta = enable_meta
        self.enable_connectivity_check = enable_connectivity_check
        self.skip_on_connectivity_failure = skip_on_connectivity_failure
        
        # ConnectivityChecker インスタンスの生成
        if enable_connectivity_check:
            self.connectivity_checker = ConnectivityChecker(
                hub_api_url=hub_api_url,
                logger=self.logger
            )
        else:
            self.connectivity_checker = None
        
        self.logger.info(
            f"RelayManager initialized: enable_meta={enable_meta}, "
            f"enable_connectivity_check={enable_connectivity_check}, "
            f"skip_on_connectivity_failure={skip_on_connectivity_failure}"
        )
    
    def _is_resolved(self, result: dict) -> bool:
        """
        結果が解決済みか判定
        
        Parameters
        ----------
        result : dict
            commander の戻り値
        
        Returns
        -------
        bool
            解決済みなら True
        """
        if not isinstance(result, dict):
            return False
        
        # status が "ok" なら解決済み
        if result.get("status") == "ok":
            return True
        
        # clarify_needed が False で、result があれば解決済み
        if result.get("clarify_needed") is False and result.get("result"):
            return True
        
        return False
    
    def _build_history_entry(
        self,
        level: str,
        status: str,
        detail: Optional[dict] = None,
        error: Optional[str] = None
    ) -> dict:
        """
        履歴ログ 1件分の dict を組み立て
        
        Parameters
        ----------
        level : str
            レベル名（"commander.clarify", "commander.parallel", "meta"）
        status : str
            ステータス（"ok", "error", "skipped"）
        detail : dict, optional
            詳細情報
        error : str, optional
            エラーメッセージ
        
        Returns
        -------
        dict
            履歴エントリ
        """
        entry = {
            "level": level,
            "status": status,
            "timestamp": datetime.now().isoformat(),
        }
        
        if detail:
            entry["detail"] = detail
            # raw_status があれば追加
            if isinstance(detail, dict) and "status" in detail:
                entry["raw_status"] = detail.get("status")
        
        if error:
            entry["error"] = error
        
        return entry
    
    def _run_meta_recovery(
        self,
        text: str,
        operation: str,
        last_result: Optional[dict]
    ) -> dict:
        """
        Meta レイヤーのリカバリ処理（v1 はダミー）
        
        将来的に auto_pdca / nostall_core などに接続する予定
        
        Parameters
        ----------
        text : str
            入力テキスト
        operation : str
            操作名
        last_result : dict, optional
            前のレベルの結果
        
        Returns
        -------
        dict
            Meta レイヤーの結果
        """
        # 未実装のダミー
        return {
            "status": "skipped",
            "reason": "meta_recovery_not_implemented",
            "message": "Meta recovery layer is not yet implemented. Will connect to auto_pdca / nostall_core in the future."
        }
    
    def _check_internal_relay(
        self,
        level: str,
        func,
        *args,
        **kwargs
    ) -> Dict[str, Any]:
        """
        内部リレーチェック（L1, L2, L3 へ正常にリレーするかの確認）
        
        Parameters
        ----------
        level : str
            レベル名
        func : callable
            実行する関数
        *args, **kwargs
            関数に渡す引数
        
        Returns
        -------
        Dict[str, Any]
            チェック結果
        """
        try:
            result = func(*args, **kwargs)
            return {
                "status": "ok",
                "level": level,
                "result": result,
                "error": None
            }
        except Exception as e:
            error_msg = str(e)
            self.logger.error(f"[RelayManager] Internal relay check failed for {level}: {error_msg}")
            return {
                "status": "error",
                "level": level,
                "result": None,
                "error": error_msg
            }
    
    def run(
        self,
        text: str,
        operation: str = "summarize",
        max_retries: int = 3
    ) -> dict:
        """
        リレー実行
        
        L0: ConnectivityCheck → L1: Clarify + Commit → L2: Parallel Dispatch → L3: Meta
        
        各レベルを順に試し、解決したらそこで止めて返す。
        
        Parameters
        ----------
        text : str
            入力テキスト
        operation : str
            操作名（デフォルト: "summarize"）
        max_retries : int
            最大リトライ回数（デフォルト: 3）
        
        Returns
        -------
        dict
            リレー実行結果
            - status: "ok" | "error"
            - resolved_at: 解決したレベル（"connectivity.check" | "commander.clarify" | "commander.parallel" | "meta" | None）
            - result: 解決結果（dict | None）
            - history: 履歴リスト
        """
        history = []
        resolved_at = None
        final_result = None
        used_strategy = None  # "single" | "parallel"
        selected_mini_ids = []  # 使用したMini IDのリスト
        
        if VERBOSE_LOG:
            self.logger.info(f"[RelayManager] Starting relay: operation={operation}, text_length={len(text)}")
        else:
            self.logger.info(f"[RelayManager] Starting relay: operation={operation}")
        
        # ====== Level 0: Connectivity Check ======
        if self.enable_connectivity_check and self.connectivity_checker:
            try:
                if VERBOSE_LOG:
                    self.logger.debug("[RelayManager] Level 0: Running Connectivity Check")
                connectivity_result = self.connectivity_checker.check_overall_connectivity()
                
                # 詳細なチェック結果を記録
                connectivity_dict = connectivity_result.to_dict()
                history.append(self._build_history_entry(
                    level="connectivity.check",
                    status=connectivity_result.status,
                    detail={
                        "hub_reachable": connectivity_result.status != "error" or connectivity_result.error_type != "hub_unreachable",
                        "total_minis": connectivity_result.total_minis,
                        "available_minis": connectivity_result.available_minis,
                        "clarify_minis": connectivity_result.clarify_minis,
                        "commit_minis": connectivity_result.commit_minis,
                        "error_type": connectivity_result.error_type,
                        "message": connectivity_result.message,
                        **connectivity_dict
                    },
                    error=connectivity_result.error_summary
                ))
                
                # 重大な問題がある場合の処理
                if connectivity_result.status == "error":
                    # Hub が落ちている場合
                    if connectivity_result.error_type == "hub_unreachable":
                        self.logger.error(
                            f"[RelayManager] Hub unreachable: {connectivity_result.error_summary}"
                        )
                        if self.skip_on_connectivity_failure:
                            self.logger.warning("[RelayManager] Skipping L1-L3 due to connectivity failure")
                            return {
                                "status": "error",
                                "resolved_at": "",
                                "result": None,
                                "history": history,
                                "message": "connectivity_check_failed",
                                "error_type": "hub_unreachable",
                                "error_detail": connectivity_result.error_summary
                            }
                    # Mini が0件の場合
                    elif connectivity_result.error_type == "no_minis":
                        self.logger.error(
                            f"[RelayManager] No minis available: {connectivity_result.error_summary}"
                        )
                        if self.skip_on_connectivity_failure:
                            self.logger.warning("[RelayManager] Skipping L1-L3 due to no minis")
                            return {
                                "status": "error",
                                "resolved_at": "",
                                "result": None,
                                "history": history,
                                "message": "connectivity_check_failed",
                                "error_type": "no_minis",
                                "error_detail": connectivity_result.error_summary
                            }
                    else:
                        self.logger.warning(
                            f"[RelayManager] Connectivity check failed: {connectivity_result.error_summary}. "
                            "Continuing with relay..."
                        )
                elif connectivity_result.status == "partial":
                    self.logger.warning(
                        f"[RelayManager] Partial connectivity: {connectivity_result.available_minis}/{connectivity_result.total_minis} minis available "
                        f"(Clarify: {connectivity_result.clarify_minis}, Commit: {connectivity_result.commit_minis})"
                    )
            except Exception as e:
                error_msg = str(e)
                self.logger.error(f"[RelayManager] Level 0 (Connectivity Check) failed: {error_msg}")
                history.append(self._build_history_entry(
                    level="connectivity.check",
                    status="error",
                    error=error_msg
                ))
                if self.skip_on_connectivity_failure:
                    self.logger.warning("[RelayManager] Skipping L1-L3 due to connectivity check exception")
                    return {
                        "status": "error",
                        "resolved_at": "",
                        "result": None,
                        "history": history,
                        "message": "connectivity_check_failed",
                        "error_type": "exception",
                        "error_detail": error_msg
                    }
        
        # ====== Level 1: Clarify → Commit → Finalize (3段階パイプライン) ======
        try:
            if VERBOSE_LOG:
                self.logger.debug("[RelayManager] Level 1: Trying Clarify → Commit → Finalize Pipeline")
            
            # 内部リレーチェック（3段階パイプラインを使用）
            internal_check = self._check_internal_relay(
                "commander.clarify_commit_finalize",
                run_clarify_commit_finalize_flow,
                text=text,
                operation=operation,
                max_retries=max_retries
            )
            
            pipeline_result = internal_check.get("result")
            
            if internal_check["status"] == "error":
                # 内部チェックエラーを履歴に記録
                history.append(self._build_history_entry(
                    level="commander.clarify_commit_finalize",
                    status="error",
                    error=internal_check["error"],
                    detail={"debug": "Internal relay check failed"}
                ))
            else:
                # パイプライン結果を解析
                stage_info = pipeline_result.get("stage", {}) if isinstance(pipeline_result, dict) else {}
                clarify_stage = stage_info.get("clarify", {})
                commit_stage = stage_info.get("commit", {})
                finalize_stage = stage_info.get("finalize", {})
                
                # 各ステージの詳細ログ
                if VERBOSE_LOG:
                    self.logger.info(
                        f"[RelayManager] Pipeline stages - "
                        f"Clarify: {clarify_stage.get('status', 'unknown')} "
                        f"({clarify_stage.get('elapsed_ms', 0)}ms), "
                        f"Commit: {commit_stage.get('status', 'unknown')} "
                        f"({commit_stage.get('elapsed_ms', 0)}ms), "
                        f"Finalize: {finalize_stage.get('status', 'unknown')} "
                        f"({finalize_stage.get('elapsed_ms', 0)}ms)"
                    )
                
                # 選択されたMini IDを記録
                clarify_mini_id = clarify_stage.get("mini_id")
                commit_mini_id = commit_stage.get("mini_id")
                finalize_mini_id = finalize_stage.get("mini_id")
                
                if clarify_mini_id:
                    selected_mini_ids.append(clarify_mini_id)
                    self.logger.info(f"[RelayManager] Selected ClarifyMini: {clarify_mini_id}")
                if commit_mini_id:
                    selected_mini_ids.append(commit_mini_id)
                    self.logger.info(f"[RelayManager] Selected CommitMini: {commit_mini_id}")
                if finalize_mini_id:
                    selected_mini_ids.append(finalize_mini_id)
                    self.logger.info(f"[RelayManager] Selected FinalizeMini: {finalize_mini_id}")
                
                history.append(self._build_history_entry(
                    level="commander.clarify_commit_finalize",
                    status="ok" if self._is_resolved(pipeline_result) else "error",
                    detail={
                        "stage": stage_info,
                        "result": pipeline_result.get("result"),
                        "operation": operation,
                        "metrics": pipeline_result.get("_metrics", {})
                    },
                    error=None if self._is_resolved(pipeline_result) else pipeline_result.get("message", "Unknown error")
                ))
                
                if self._is_resolved(pipeline_result):
                    resolved_at = "commander.clarify_commit_finalize"
                    final_result = pipeline_result
                    used_strategy = "pipeline"
                    
                    # パイプライン全体の処理時間をログに記録
                    pipeline_elapsed_ms = pipeline_result.get("_metrics", {}).get("pipeline_elapsed_ms", 0)
                    self.logger.info(
                        f"[RelayManager] Resolved at Level 1 (Clarify → Commit → Finalize Pipeline) "
                        f"in {pipeline_elapsed_ms}ms"
                    )
                    
                    return {
                        "status": "ok",
                        "resolved_at": resolved_at,
                        "result": final_result,
                        "history": history,
                        "used_strategy": used_strategy,
                        "selected_mini_ids": selected_mini_ids,
                        "stage": stage_info,  # 各ステージの詳細情報
                    }
        except Exception as e:
            error_msg = str(e)
            self.logger.error(f"[RelayManager] Level 1 (Pipeline) failed: {error_msg}")
            history.append(self._build_history_entry(
                level="commander.clarify_commit_finalize",
                status="error",
                error=error_msg,
                detail={"debug": "Exception during Level 1 (Pipeline) execution"}
            ))
        
        # ====== Level 2: Parallel Dispatch ======
        try:
            if VERBOSE_LOG:
                self.logger.debug("[RelayManager] Level 2: Trying Parallel Dispatch")
            
            # 内部リレーチェック
            internal_check = self._check_internal_relay(
                "commander.parallel",
                run_parallel_commit_flow,
                text=text,
                operation=operation,
                max_candidates=2,
                max_retries=max_retries
            )
            
            parallel_result = internal_check.get("result")
            
            if internal_check["status"] == "error":
                # 内部チェックエラーを履歴に記録
                history.append(self._build_history_entry(
                    level="commander.parallel",
                    status="error",
                    error=internal_check["error"],
                    detail={"debug": "Internal relay check failed"}
                ))
            else:
                history.append(self._build_history_entry(
                    level="commander.parallel",
                    status="ok" if self._is_resolved(parallel_result) else "error",
                    detail=parallel_result,
                    error=None if self._is_resolved(parallel_result) else parallel_result.get("message", "Unknown error")
                ))
                
                if self._is_resolved(parallel_result):
                    resolved_at = "commander.parallel"
                    final_result = parallel_result
                    used_strategy = "parallel"
                    # Mini IDを取得
                    if isinstance(parallel_result, dict):
                        parallel_data = parallel_result.get("_parallel", {})
                        winner_mini = parallel_data.get("parallel_winner_mini")
                        candidates = parallel_data.get("parallel_candidates", [])
                        if winner_mini:
                            selected_mini_ids.append(winner_mini)
                        # 候補Mini IDも記録（簡易版）
                        if isinstance(candidates, list):
                            selected_mini_ids.extend([c for c in candidates if c not in selected_mini_ids])
                    self.logger.info("[RelayManager] Resolved at Level 2 (Parallel Dispatch)")
                    return {
                        "status": "ok",
                        "resolved_at": resolved_at,
                        "result": final_result,
                        "history": history,
                        "used_strategy": used_strategy,
                        "selected_mini_ids": selected_mini_ids,
                    }
        except Exception as e:
            error_msg = str(e)
            self.logger.error(f"[RelayManager] Level 2 failed: {error_msg}")
            history.append(self._build_history_entry(
                level="commander.parallel",
                status="error",
                error=error_msg,
                detail={"debug": "Exception during Level 2 execution"}
            ))
        
        # ====== Level 3: Meta / Recovery ======
        if self.enable_meta:
            try:
                if VERBOSE_LOG:
                    self.logger.debug("[RelayManager] Level 3: Trying Meta Recovery")
                meta_result = self._run_meta_recovery(
                    text=text,
                    operation=operation,
                    last_result=final_result
                )
                
                history.append(self._build_history_entry(
                    level="meta",
                    status=meta_result.get("status", "skipped"),
                    detail=meta_result,
                    error=None if meta_result.get("status") == "ok" else meta_result.get("reason", "Unknown")
                ))
                
                if self._is_resolved(meta_result):
                    resolved_at = "meta"
                    final_result = meta_result
                    self.logger.info("[RelayManager] Resolved at Level 3 (Meta Recovery)")
                    return {
                        "status": "ok",
                        "resolved_at": resolved_at,
                        "result": final_result,
                        "history": history,
                    }
            except Exception as e:
                error_msg = str(e)
                self.logger.error(f"[RelayManager] Level 3 failed: {error_msg}")
                history.append(self._build_history_entry(
                    level="meta",
                    status="error",
                    error=error_msg
                ))
        else:
            history.append(self._build_history_entry(
                level="meta",
                status="skipped",
                detail={"reason": "meta_disabled"}
            ))
        
        # すべてのレベルで解決しなかった場合
        self.logger.warning("[RelayManager] All levels tried but unresolved")
        return {
            "status": "error",
            "resolved_at": None,
            "result": None,
            "history": history,
            "message": "all levels tried but unresolved",
            "used_strategy": used_strategy or "unknown",
            "selected_mini_ids": selected_mini_ids,
        }

