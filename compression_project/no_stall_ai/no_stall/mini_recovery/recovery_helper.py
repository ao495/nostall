"""
recovery_helper.py
Mini Recovery Helper - Mini エラー時のリカバリ支援

ClarifyMini や CommitMini がエラーを返したとき、
ユーザーへの提案文を生成し、推奨アクションを返す。
"""
import logging
from typing import Dict, Any, Optional, List
from dataclasses import dataclass
from datetime import datetime


@dataclass
class RecoverySuggestion:
    """リカバリ提案"""
    action: str  # "retry_with_other_mini" | "fallback_to_parallel" | "manual_review" | "skip"
    message: str  # ユーザーへの提案文
    reason: str  # 提案理由
    priority: int  # 優先度（1-5、1が最高優先度）
    metadata: Optional[Dict[str, Any]] = None


class RecoveryHelper:
    """
    Mini Recovery Helper
    
    ClarifyMini や CommitMini がエラーを返したとき、
    元のテキストとエラー内容から「ユーザーへの提案文」を生成する。
    """
    
    def __init__(self, logger: Optional[logging.Logger] = None):
        """
        初期化
        
        Parameters
        ----------
        logger : logging.Logger, optional
            ロガー。None の場合は自動生成
        """
        if logger is None:
            self.logger = logging.getLogger(__name__)
        else:
            self.logger = logger
        self.logger.info("RecoveryHelper initialized")
    
    def analyze_clarify_error(
        self,
        original_text: str,
        error_response: Dict[str, Any],
        mini_id: Optional[str] = None,
        operation: str = "summarize"
    ) -> List[RecoverySuggestion]:
        """
        ClarifyMini エラーを分析してリカバリ提案を生成
        
        Parameters
        ----------
        original_text : str
            元のテキスト
        error_response : Dict[str, Any]
            エラーレスポンス
        mini_id : str, optional
            エラーを返した Mini ID
        operation : str
            操作名
        
        Returns
        -------
        List[RecoverySuggestion]
            リカバリ提案のリスト（優先度順）
        """
        suggestions = []
        
        error_status = error_response.get("status", "error")
        error_message = error_response.get("message", "")
        error_detail = error_response.get("detail", {})
        
        # エラータイプに応じた提案を生成
        if "timeout" in error_message.lower() or "timeout" in str(error_detail).lower():
            suggestions.append(RecoverySuggestion(
                action="retry_with_other_mini",
                message=f"ClarifyMini '{mini_id or 'unknown'}' がタイムアウトしました。別の Mini で再試行することをお勧めします。",
                reason="timeout_error",
                priority=1,
                metadata={"error_type": "timeout", "mini_id": mini_id}
            ))
            suggestions.append(RecoverySuggestion(
                action="fallback_to_parallel",
                message="並列実行モードにフォールバックすることで、複数の Mini で同時に処理できます。",
                reason="parallel_fallback",
                priority=2,
                metadata={"error_type": "timeout"}
            ))
        
        elif "connection" in error_message.lower() or "unreachable" in error_message.lower():
            suggestions.append(RecoverySuggestion(
                action="retry_with_other_mini",
                message=f"ClarifyMini '{mini_id or 'unknown'}' に接続できませんでした。別の Mini で再試行してください。",
                reason="connection_error",
                priority=1,
                metadata={"error_type": "connection", "mini_id": mini_id}
            ))
            suggestions.append(RecoverySuggestion(
                action="manual_review",
                message="ネットワーク接続を確認してください。問題が続く場合は、手動で処理を確認することをお勧めします。",
                reason="network_issue",
                priority=3,
                metadata={"error_type": "connection"}
            ))
        
        elif "no active" in error_message.lower() or "not available" in error_message.lower():
            suggestions.append(RecoverySuggestion(
                action="fallback_to_parallel",
                message="ClarifyMini が利用できません。並列実行モードにフォールバックします。",
                reason="no_mini_available",
                priority=1,
                metadata={"error_type": "no_mini", "mini_id": mini_id}
            ))
            suggestions.append(RecoverySuggestion(
                action="skip",
                message="Clarify をスキップして、直接 CommitMini で処理することもできます。",
                reason="skip_clarify",
                priority=2,
                metadata={"operation": operation}
            ))
        
        else:
            # その他のエラー
            suggestions.append(RecoverySuggestion(
                action="retry_with_other_mini",
                message=f"ClarifyMini '{mini_id or 'unknown'}' でエラーが発生しました: {error_message}。別の Mini で再試行してください。",
                reason="generic_error",
                priority=2,
                metadata={"error_type": "generic", "mini_id": mini_id, "error_message": error_message}
            ))
            suggestions.append(RecoverySuggestion(
                action="fallback_to_parallel",
                message="並列実行モードにフォールバックすることで、複数の Mini で同時に処理できます。",
                reason="parallel_fallback",
                priority=3,
                metadata={"error_type": "generic"}
            ))
            suggestions.append(RecoverySuggestion(
                action="manual_review",
                message="問題が続く場合は、手動で処理を確認することをお勧めします。",
                reason="manual_fallback",
                priority=4,
                metadata={"error_type": "generic"}
            ))
        
        return suggestions
    
    def analyze_commit_error(
        self,
        original_text: str,
        error_response: Dict[str, Any],
        mini_id: Optional[str] = None,
        operation: str = "summarize"
    ) -> List[RecoverySuggestion]:
        """
        CommitMini エラーを分析してリカバリ提案を生成
        
        Parameters
        ----------
        original_text : str
            元のテキスト
        error_response : Dict[str, Any]
            エラーレスポンス
        mini_id : str, optional
            エラーを返した Mini ID
        operation : str
            操作名
        
        Returns
        -------
        List[RecoverySuggestion]
            リカバリ提案のリスト（優先度順）
        """
        suggestions = []
        
        error_status = error_response.get("status", "error")
        error_message = error_response.get("message", "")
        error_detail = error_response.get("detail", {})
        
        # エラータイプに応じた提案を生成
        if "timeout" in error_message.lower() or "timeout" in str(error_detail).lower():
            suggestions.append(RecoverySuggestion(
                action="retry_with_other_mini",
                message=f"CommitMini '{mini_id or 'unknown'}' がタイムアウトしました。別の Mini で再試行することをお勧めします。",
                reason="timeout_error",
                priority=1,
                metadata={"error_type": "timeout", "mini_id": mini_id}
            ))
            suggestions.append(RecoverySuggestion(
                action="fallback_to_parallel",
                message="並列実行モードにフォールバックすることで、複数の Mini で同時に処理できます。",
                reason="parallel_fallback",
                priority=2,
                metadata={"error_type": "timeout"}
            ))
        
        elif "connection" in error_message.lower() or "unreachable" in error_message.lower():
            suggestions.append(RecoverySuggestion(
                action="retry_with_other_mini",
                message=f"CommitMini '{mini_id or 'unknown'}' に接続できませんでした。別の Mini で再試行してください。",
                reason="connection_error",
                priority=1,
                metadata={"error_type": "connection", "mini_id": mini_id}
            ))
            suggestions.append(RecoverySuggestion(
                action="manual_review",
                message="ネットワーク接続を確認してください。問題が続く場合は、手動で処理を確認することをお勧めします。",
                reason="network_issue",
                priority=3,
                metadata={"error_type": "connection"}
            ))
        
        elif "no active" in error_message.lower() or "not available" in error_message.lower():
            suggestions.append(RecoverySuggestion(
                action="fallback_to_parallel",
                message="CommitMini が利用できません。並列実行モードにフォールバックします。",
                reason="no_mini_available",
                priority=1,
                metadata={"error_type": "no_mini", "mini_id": mini_id}
            ))
        
        else:
            # その他のエラー
            suggestions.append(RecoverySuggestion(
                action="retry_with_other_mini",
                message=f"CommitMini '{mini_id or 'unknown'}' でエラーが発生しました: {error_message}。別の Mini で再試行してください。",
                reason="generic_error",
                priority=2,
                metadata={"error_type": "generic", "mini_id": mini_id, "error_message": error_message}
            ))
            suggestions.append(RecoverySuggestion(
                action="fallback_to_parallel",
                message="並列実行モードにフォールバックすることで、複数の Mini で同時に処理できます。",
                reason="parallel_fallback",
                priority=3,
                metadata={"error_type": "generic"}
            ))
            suggestions.append(RecoverySuggestion(
                action="manual_review",
                message="問題が続く場合は、手動で処理を確認することをお勧めします。",
                reason="manual_fallback",
                priority=4,
                metadata={"error_type": "generic"}
            ))
        
        return suggestions
    
    def generate_user_message(
        self,
        suggestions: List[RecoverySuggestion],
        error_type: str = "clarify"
    ) -> str:
        """
        ユーザーへの提案文を生成
        
        Parameters
        ----------
        suggestions : List[RecoverySuggestion]
            リカバリ提案のリスト
        error_type : str
            エラータイプ（"clarify" または "commit"）
        
        Returns
        -------
        str
            ユーザーへの提案文
        """
        if not suggestions:
            return f"{error_type.capitalize()}Mini でエラーが発生しました。詳細を確認してください。"
        
        # 優先度順にソート
        sorted_suggestions = sorted(suggestions, key=lambda x: x.priority)
        top_suggestion = sorted_suggestions[0]
        
        message = f"{error_type.capitalize()}Mini でエラーが発生しました。\n\n"
        message += f"推奨アクション: {top_suggestion.message}\n\n"
        
        if len(sorted_suggestions) > 1:
            message += "その他の選択肢:\n"
            for suggestion in sorted_suggestions[1:]:
                message += f"- {suggestion.message}\n"
        
        return message
    
    def get_best_action(self, suggestions: List[RecoverySuggestion]) -> Optional[str]:
        """
        最適なアクションを取得
        
        Parameters
        ----------
        suggestions : List[RecoverySuggestion]
            リカバリ提案のリスト
        
        Returns
        -------
        Optional[str]
            最適なアクション（"retry_with_other_mini" | "fallback_to_parallel" | "manual_review" | "skip"）
        """
        if not suggestions:
            return None
        
        # 優先度順にソート
        sorted_suggestions = sorted(suggestions, key=lambda x: x.priority)
        return sorted_suggestions[0].action

