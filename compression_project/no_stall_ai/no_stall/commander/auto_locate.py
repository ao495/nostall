"""
auto_locate.py
Commander用自動ファイル検索モジュール

ProjectMap Miniと連携して、ファイル名から自動でファイルパスを解決する。
"""
import requests
from pathlib import Path
import os
import logging

logger = logging.getLogger("commander.auto_locate")

# プロジェクトルート（commander.pyと同じ計算方法）
PROJECT_ROOT = Path(__file__).resolve().parents[3]  # compression_project

# ProjectMap MiniのURL
MAP_URL = os.environ.get("PROJECT_MAP_URL", "http://127.0.0.1:8302")


def locate_file(name: str, ext: str = ".py") -> Path | None:
    """
    ProjectMap Miniを使ってファイルを自動検索
    
    Parameters
    ----------
    name : str
        検索するファイル名（部分一致）
    ext : str
        拡張子フィルタ（デフォルト: ".py"）
    
    Returns
    -------
    Path | None
        見つかったファイルのPath、見つからない場合はNone
    """
    try:
        r = requests.post(
            f"{MAP_URL}/find",
            json={"name": name, "ext": ext},
            timeout=2
        )
        r.raise_for_status()
        j = r.json()
        
        if j.get("count", 0) == 0:
            logger.debug(f"[AutoLocate] No file found: {name}{ext}")
            return None
        
        # 最初の結果（ベストマッチ）を使用
        result_path = j["results"][0]["path"]
        full_path = PROJECT_ROOT / result_path
        
        if full_path.exists():
            logger.info(f"[AutoLocate] Found: {name} -> {full_path}")
            return full_path
        else:
            logger.warning(f"[AutoLocate] Path not exists: {full_path}")
            return None
            
    except requests.exceptions.RequestException as e:
        logger.warning(f"[AutoLocate] Failed to query ProjectMap Mini: {e}")
        return None
    except Exception as e:
        logger.error(f"[AutoLocate] Unexpected error: {e}")
        return None


def locate_multiple(name: str, ext: str = ".py", limit: int = 5) -> list[Path]:
    """
    複数のファイルを検索（最大limit件）
    
    Parameters
    ----------
    name : str
        検索するファイル名（部分一致）
    ext : str
        拡張子フィルタ（デフォルト: ".py"）
    limit : int
        最大取得件数（デフォルト: 5）
    
    Returns
    -------
    list[Path]
        見つかったファイルのPathリスト
    """
    try:
        r = requests.post(
            f"{MAP_URL}/find",
            json={"name": name, "ext": ext},
            timeout=2
        )
        r.raise_for_status()
        j = r.json()
        
        results = []
        for item in j.get("results", [])[:limit]:
            result_path = item["path"]
            full_path = PROJECT_ROOT / result_path
            if full_path.exists():
                results.append(full_path)
        
        logger.info(f"[AutoLocate] Found {len(results)} files for: {name}")
        return results
        
    except Exception as e:
        logger.warning(f"[AutoLocate] Failed to query multiple: {e}")
        return []


def get_file_content(file_name: str, ext: str = ".py") -> str | None:
    """
    ファイル名から自動でファイル内容を取得
    
    Parameters
    ----------
    file_name : str
        ファイル名（部分一致）
    ext : str
        拡張子フィルタ（デフォルト: ".py"）
    
    Returns
    -------
    str | None
        ファイル内容、見つからない場合はNone
    """
    path = locate_file(file_name, ext)
    if path and path.exists():
        try:
            return path.read_text(encoding="utf-8", errors="ignore")
        except Exception as e:
            logger.error(f"[AutoLocate] Failed to read file {path}: {e}")
            return None
    return None


def resolve_target_file(operation: str, user_text: str) -> Path | None:
    """
    操作名とユーザーテキストから対象ファイルを自動解決
    
    Parameters
    ----------
    operation : str
        操作名（例: "summarize", "modify"）
    user_text : str
        ユーザーの入力テキスト
    
    Returns
    -------
    Path | None
        解決されたファイルパス、見つからない場合はNone
    """
    # キーワードからファイル名を抽出
    keywords = [
        "clarify", "commit", "hub", "router", "commander",
        "project_map", "ecosystem", "dependency", "auto_clean"
    ]
    
    user_lower = user_text.lower()
    
    for keyword in keywords:
        if keyword in user_lower:
            path = locate_file(keyword)
            if path:
                logger.info(f"[AutoLocate] Resolved target: {keyword} -> {path}")
                return path
    
    # ファイル名パターンを直接検索
    import re
    # "xxx.py" や "xxx_mini" などのパターンを抽出
    patterns = re.findall(r'\b(\w+_mini|\w+\.py|\w+_mini\.py)\b', user_lower)
    for pattern in patterns:
        # .pyを除去して検索
        name = pattern.replace(".py", "")
        path = locate_file(name)
        if path:
            return path
    
    return None













