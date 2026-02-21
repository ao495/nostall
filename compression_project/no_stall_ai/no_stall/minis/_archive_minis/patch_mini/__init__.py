"""PatchMini - 進化を記録する脳（修復ログ分析＋再発防止ルール生成）"""

from .patch_core import analyze_logs, save_life_pack
from .life_pack import load_life_pack, get_preventive_rules
from .service import app

__all__ = ["analyze_logs", "save_life_pack", "load_life_pack", "get_preventive_rules", "app"]

