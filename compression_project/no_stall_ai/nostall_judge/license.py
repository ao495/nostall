"""
license.py - ライセンス管理（完全ローカル版）

ライセンスファイル形式:
{
  "license_key": "xxx",
  "issued_at": "2025-12-16",
  "expires_at": "2026-01-16",
  "max_judgments_per_month": 5000
}

使用回数ファイル形式（usage.json）:
{
  "2025-12": 123,
  "2025-11": 456
}
"""
import json
from pathlib import Path
from datetime import datetime, timezone, timedelta
from typing import Optional, Dict, Tuple


def get_license_path() -> Path:
    """ライセンスファイルのパスを返す（ホームディレクトリ）"""
    return Path.home() / ".nostall_license"


def get_usage_path() -> Path:
    """使用回数ファイルのパスを返す"""
    return Path.home() / ".nostall_usage.json"


def load_license() -> Optional[Dict]:
    """
    ライセンスファイルを読み込む
    
    Returns:
        Dict: ライセンス情報（存在しない場合はNone）
    """
    license_path = get_license_path()
    
    if not license_path.exists():
        return None
    
    try:
        with open(license_path, "r", encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, IOError):
        return None


def load_usage() -> Dict[str, int]:
    """
    使用回数ファイルを読み込む
    
    Returns:
        Dict[str, int]: 月ごとの使用回数
    """
    usage_path = get_usage_path()
    
    if not usage_path.exists():
        return {}
    
    try:
        with open(usage_path, "r", encoding="utf-8") as f:
            usage = json.load(f)
            # 古い月を削除（現在の月と前月のみ保持）
            now = datetime.now(timezone.utc)
            current_month = now.strftime("%Y-%m")
            # 前月を計算
            if now.month == 1:
                prev_month = f"{now.year - 1}-12"
            else:
                prev_month = f"{now.year}-{now.month - 1:02d}"
            return {k: v for k, v in usage.items() if k in [current_month, prev_month]}
    except (json.JSONDecodeError, IOError):
        return {}


def save_usage(usage: Dict[str, int]):
    """
    使用回数ファイルを保存
    """
    usage_path = get_usage_path()
    usage_path.parent.mkdir(parents=True, exist_ok=True)
    
    try:
        with open(usage_path, "w", encoding="utf-8") as f:
            json.dump(usage, f, indent=2)
    except IOError:
        pass  # 保存失敗は静かに無視


def increment_usage() -> bool:
    """
    使用回数を1増やす（成功時True）
    """
    license_data = load_license()
    if not license_data:
        return False
    
    max_per_month = license_data.get("max_judgments_per_month", 0)
    
    # 現在の月を取得
    current_month = datetime.now(timezone.utc).strftime("%Y-%m")
    
    # 使用回数を読み込む
    usage = load_usage()
    
    # 現在の月の使用回数
    current_count = usage.get(current_month, 0)
    
    # 上限チェック
    if max_per_month > 0 and current_count >= max_per_month:
        return False
    
    # 使用回数を増やす
    usage[current_month] = current_count + 1
    save_usage(usage)
    
    return True


def verify_license() -> Tuple[bool, Optional[str]]:
    """
    ライセンスを検証する
    
    Returns:
        tuple[bool, Optional[str]]: (有効かどうか, エラーメッセージ)
    """
    license_data = load_license()
    
    if not license_data:
        return (False, "ライセンスファイルが見つかりません")
    
    # 期限チェック
    expires_at_str = license_data.get("expires_at")
    if not expires_at_str:
        return (False, "ライセンス期限が設定されていません")
    
    try:
        expires_at = datetime.fromisoformat(expires_at_str.replace("Z", "+00:00"))
        if expires_at.tzinfo is None:
            expires_at = expires_at.replace(tzinfo=timezone.utc)
    except (ValueError, AttributeError):
        return (False, "ライセンス期限の形式が不正です")
    
    now = datetime.now(timezone.utc)
    if now > expires_at:
        return (False, "ライセンス期限が切れています")
    
    # 使用回数チェック
    max_per_month = license_data.get("max_judgments_per_month", 0)
    if max_per_month > 0:
        current_month = datetime.now(timezone.utc).strftime("%Y-%m")
        usage = load_usage()
        current_count = usage.get(current_month, 0)
        
        if current_count >= max_per_month:
            return (False, f"今月の使用上限（{max_per_month}回）に達しています")
    
    return (True, None)

