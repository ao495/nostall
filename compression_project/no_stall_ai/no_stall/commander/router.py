"""
router.py
NoStall Commander - Mini Router

Mini一覧を管理し、各Miniへのルーティングを提供します。
"""
from typing import Dict, Type, Optional
import logging

logger = logging.getLogger("commander.router")

# Miniクラスのインポート
try:
    from no_stall.clarify_mini import ClarifyMini
except ImportError:
    logger.warning("[Router] ClarifyMini not available")
    ClarifyMini = None

try:
    from no_stall.commit_mini import CommitMini
except ImportError:
    logger.warning("[Router] CommitMini not available")
    CommitMini = None

try:
    from no_stall.mini_services.envfix_mini import EnvFixMini
except ImportError:
    logger.warning("[Router] EnvFixMini not available")
    EnvFixMini = None

try:
    from no_stall.mini_services.toolcheck_mini import ToolCheckMini
except ImportError:
    logger.warning("[Router] ToolCheckMini not available")
    ToolCheckMini = None

try:
    from no_stall.mini_services.installguide_mini import InstallGuideMini
except ImportError:
    logger.warning("[Router] InstallGuideMini not available")
    InstallGuideMini = None

try:
    from no_stall.mini_services.autofix_mini import AutoFixMini
except ImportError:
    logger.warning("[Router] AutoFixMini not available")
    AutoFixMini = None

# Mini一覧マップ
MINI_MAP: Dict[str, Optional[Type]] = {}

# ClarifyMini を登録
if ClarifyMini is not None:
    MINI_MAP["clarify"] = ClarifyMini
    logger.info("[Router] ClarifyMini registered")

# CommitMini を登録
if CommitMini is not None:
    MINI_MAP["commit"] = CommitMini
    logger.info("[Router] CommitMini registered")

# EnvFixMini を登録
if EnvFixMini is not None:
    MINI_MAP["envfix"] = EnvFixMini
    logger.info("[Router] EnvFixMini registered")

# ToolCheckMini を登録
if ToolCheckMini is not None:
    MINI_MAP["toolcheck"] = ToolCheckMini
    logger.info("[Router] ToolCheckMini registered")

# InstallGuideMini を登録
if InstallGuideMini is not None:
    MINI_MAP["installguide"] = InstallGuideMini
    logger.info("[Router] InstallGuideMini registered")

# AutoFixMini を登録
if AutoFixMini is not None:
    MINI_MAP["autofix"] = AutoFixMini
    logger.info("[Router] AutoFixMini registered")


def get_mini_class(mini_name: str) -> Optional[Type]:
    """
    Mini名からMiniクラスを取得
    
    Parameters
    ----------
    mini_name : str
        Mini名（"clarify", "commit", "envfix" など）
    
    Returns
    -------
    Optional[Type]
        Miniクラス、見つからない場合はNone
    """
    return MINI_MAP.get(mini_name)


def list_available_minis() -> list[str]:
    """
    利用可能なMiniのリストを取得
    
    Returns
    -------
    list[str]
        Mini名のリスト
    """
    return list(MINI_MAP.keys())


def register_mini(name: str, mini_class: Type):
    """
    Miniを手動で登録
    
    Parameters
    ----------
    name : str
        Mini名
    mini_class : Type
        Miniクラス
    """
    MINI_MAP[name] = mini_class
    logger.info(f"[Router] Mini '{name}' registered manually")

