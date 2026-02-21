"""
dispatcher.py
NoStall Commander - Task Dispatcher

自然言語入力からタスクを判定し、適切なMiniにルーティングします。
"""
from typing import Dict, Any, Optional
import logging

logger = logging.getLogger("commander.dispatcher")

# Router のインポート
try:
    from .router import get_mini_class
except ImportError:
    logger.warning("[Dispatcher] router not available")
    get_mini_class = None


def detect_envfix_intent(user_input: str) -> Optional[Dict[str, Any]]:
    """
    PATH系の意図を検出
    
    Parameters
    ----------
    user_input : str
        ユーザー入力テキスト
    
    Returns
    -------
    Optional[Dict[str, Any]]
        検出された意図情報、見つからない場合はNone
        {
            "mini": "envfix",
            "task": "diagnose" | "plan" | "fix",
            "aggressive": bool (fixの場合のみ)
        }
    """
    text = user_input.lower()
    
    # PATH診断
    if "path" in text and ("diagnose" in text or "check" in text):
        return {"mini": "envfix", "task": "diagnose"}
    
    # 修復案のプレビュー
    if "path" in text and ("plan" in text or "preview" in text):
        return {"mini": "envfix", "task": "plan"}
    
    # PATH修復
    if "fix path" in text or ("path" in text and "fix" in text):
        # 攻め or 安全判定
        aggressive = "aggressive" in text
        return {"mini": "envfix", "task": "fix", "aggressive": aggressive}
    
    return None


def detect_toolcheck_intent(user_input: str) -> Optional[Dict[str, Any]]:
    """
    ツールチェック系の意図を検出
    
    Parameters
    ----------
    user_input : str
        ユーザー入力テキスト
    
    Returns
    -------
    Optional[Dict[str, Any]]
        検出された意図情報、見つからない場合はNone
        {
            "mini": "toolcheck",
            "task": "check" | "check_all" | "conflicts",
            "tool": str (checkの場合のみ)
        }
    """
    text = user_input.lower()
    
    # ツールチェック関連のキーワード
    tool_keywords = [
        "tool", "tools", "check tool", "check tools",
        "env status", "environment status", "env check",
        "ngrok", "python", "git", "node", "npm", "ffmpeg"
    ]
    
    # ツールチェック全般
    if any(kw in text for kw in ["check tool", "check tools", "env status", "environment status", "env check"]):
        return {"mini": "toolcheck", "task": "check_all"}
    
    # パス衝突検出
    if "conflict" in text or ("path" in text and "conflict" in text):
        return {"mini": "toolcheck", "task": "conflicts"}
    
    # 特定ツールのチェック
    tool_names = ["python", "pip", "git", "node", "npm", "ngrok", "ffmpeg", "7zip", "powershell", "code", "cursor"]
    for tool_name in tool_names:
        if tool_name in text and ("check" in text or "status" in text or "find" in text):
            return {"mini": "toolcheck", "task": "check", "tool": tool_name}
    
    return None


def detect_installguide_intent(user_input: str) -> Optional[Dict[str, Any]]:
    """
    インストール誘導系の意図を検出
    
    Parameters
    ----------
    user_input : str
        ユーザー入力テキスト
    
    Returns
    -------
    Optional[Dict[str, Any]]
        検出された意図情報、見つからない場合はNone
        {
            "mini": "installguide",
            "task": "guide" | "guide_all" | "batch" | "auto",
            "tool": str (guideの場合のみ)
        }
    """
    text = user_input.lower()
    
    # インストール誘導関連のキーワード
    if "install guide" in text or "install guide" in text:
        # 特定ツールのインストール手順
        tool_names = ["python", "pip", "git", "node", "npm", "ngrok", "ffmpeg", "7zip", "powershell", "code", "cursor"]
        for tool_name in tool_names:
            if tool_name in text:
                return {"mini": "installguide", "task": "guide", "tool": tool_name}
        
        # 全ツールのインストール手順
        return {"mini": "installguide", "task": "guide_all"}
    
    # 自動インストール手順生成
    if "install guide" in text or ("install" in text and "guide" in text):
        return {"mini": "installguide", "task": "auto"}
    
    # バッチインストールコマンド
    if "batch install" in text or ("install" in text and "batch" in text):
        return {"mini": "installguide", "task": "batch"}
    
    return None


def detect_autofix_intent(user_input: str) -> Optional[Dict[str, Any]]:
    """
    競合解消系の意図を検出
    
    Parameters
    ----------
    user_input : str
        ユーザー入力テキスト
    
    Returns
    -------
    Optional[Dict[str, Any]]
        検出された意図情報、見つからない場合はNone
        {
            "mini": "autofix",
            "task": "apply" | "plan" | "diagnose",
            "mode": str,
            "dry_run": bool
        }
    """
    text = user_input.lower()
    
    if "autofix" in text or "fix conflicts" in text:
        # 一括競合修正
        return {
            "mini": "autofix",
            "task": "apply",
            "mode": "safe",
            "dry_run": False,
        }
    
    if "plan conflicts" in text or "conflict plan" in text:
        # 修正案プレビュー
        return {
            "mini": "autofix",
            "task": "plan",
            "mode": "safe",
        }
    
    if "diagnose conflicts" in text:
        return {
            "mini": "autofix",
            "task": "diagnose",
        }
    
    return None


def detect_task_intent(user_input: str) -> Optional[Dict[str, Any]]:
    """
    ユーザー入力からタスク意図を検出
    
    Parameters
    ----------
    user_input : str
        ユーザー入力テキスト
    
    Returns
    -------
    Optional[Dict[str, Any]]
        検出されたタスク情報、見つからない場合はNone
        {
            "mini": str,
            "task": str,
            **kwargs
        }
    """
    # AutoFix系の意図を先に検出（conflicts キーワードが ToolCheck と競合するため）
    autofix = detect_autofix_intent(user_input)
    if autofix:
        return autofix
    
    # EnvFix系の意図を検出
    envfix = detect_envfix_intent(user_input)
    if envfix:
        return envfix
    
    # ToolCheck系の意図を検出
    toolcheck = detect_toolcheck_intent(user_input)
    if toolcheck:
        return toolcheck
    
    # InstallGuide系の意図を検出
    installguide = detect_installguide_intent(user_input)
    if installguide:
        return installguide
    
    # 将来的に他のMiniの意図判定をここに追加
    # clarify = detect_clarify_intent(user_input)
    # commit = detect_commit_intent(user_input)
    
    return None


def dispatch_task(user_input: str) -> Optional[Dict[str, Any]]:
    """
    ユーザー入力からタスクをディスパッチ
    
    Parameters
    ----------
    user_input : str
        ユーザー入力テキスト
    
    Returns
    -------
    Optional[Dict[str, Any]]
        ディスパッチ結果、見つからない場合はNone
        {
            "mini": str,
            "task": str,
            **kwargs
        }
    """
    intent = detect_task_intent(user_input)
    if intent:
        logger.info(f"[Dispatcher] Detected intent: mini={intent.get('mini')}, task={intent.get('task')}")
        return intent
    
    logger.debug(f"[Dispatcher] No intent detected for: {user_input[:50]}...")
    return None

