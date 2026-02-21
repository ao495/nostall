"""
envfix_mini.py
EnvFix Mini - PATH環境変数診断・修復Mini

PATH環境変数の診断と安全な修復を提供します。
"""

import os
import json
import shutil
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from datetime import datetime
from ..mini_base import MiniBase

# Windows用のレジストリ操作
try:
    import winreg
    HAS_WINREG = True
except ImportError:
    HAS_WINREG = False


class EnvFixMini(MiniBase):
    """
    PATH環境変数診断・修復Mini
    
    PATHの異常を検出し、安全に修復する機能を提供します。
    """
    
    def __init__(self, mini_id: str = None, heartbeat_interval: int = 5, hub_api_url: str = None, skill: str = None):
        """
        EnvFixMiniの初期化
        
        Parameters
        ----------
        mini_id : str, optional
            既存のmini_idを指定。Noneの場合は自動生成
        heartbeat_interval : int
            心拍送信間隔（秒）
        hub_api_url : str, optional
            Hub APIのURL。Noneの場合はデフォルト値を使用
        skill : str, optional
            Miniのスキル（得意分野）。デフォルトは"envfix"
        """
        super().__init__(
            mini_id=mini_id or "envfix_mini_001",
            capabilities=["heartbeat", "monitor", "task", "diagnose", "fix"],
            heartbeat_interval=heartbeat_interval,
            hub_api_url=hub_api_url,
            skill=skill or "envfix"
        )
        self.logger.info(f"EnvFixMini initialized (skill={self.skill})")
    
    def get_path(self) -> str:
        """
        PATH環境変数を取得
        
        Returns
        -------
        str
            PATH環境変数の値
        """
        return os.environ.get("PATH", "")
    
    def parse_path(self, path_str: str) -> List[str]:
        """
        PATH文字列をパスリストに分割
        
        Parameters
        ----------
        path_str : str
            PATH環境変数の値
        
        Returns
        -------
        List[str]
            パスのリスト
        """
        if not path_str:
            return []
        
        # Windowsの場合はセミコロン、Unixの場合はコロンで分割
        separator = ";" if os.name == "nt" else ":"
        paths = path_str.split(separator)
        
        # 空文字列を除去
        return [p.strip() for p in paths if p.strip()]
    
    def analyze_path_format(self, path_str: str) -> Dict[str, Any]:
        """
        PATHの形式を解析（旧式/新式）
        
        Parameters
        ----------
        path_str : str
            PATH環境変数の値
        
        Returns
        -------
        Dict[str, Any]
            形式解析結果
        """
        result = {
            "format": "unknown",
            "length": len(path_str),
            "separator": ";" if os.name == "nt" else ":",
            "path_count": 0,
            "is_legacy": False,
            "is_registry_based": False
        }
        
        if not path_str:
            result["format"] = "empty"
            return result
        
        paths = self.parse_path(path_str)
        result["path_count"] = len(paths)
        
        # Windowsの場合
        if os.name == "nt":
            # レジストリベース（環境変数GUIから設定）かどうかを判定
            # 通常は長さが8191文字を超えるとレジストリベースになる
            if len(path_str) > 8191:
                result["is_registry_based"] = True
                result["format"] = "registry_based"
            else:
                result["format"] = "user_env"
            
            # 旧式（長すぎる、重複が多い）かどうか
            if len(path_str) > 2048 or len(paths) > 100:
                result["is_legacy"] = True
        
        return result
    
    def validate_path_entry(self, path_entry: str) -> Dict[str, Any]:
        """
        個別のPATHエントリを検証
        
        Parameters
        ----------
        path_entry : str
            パスエントリ
        
        Returns
        -------
        Dict[str, Any]
            検証結果
        """
        result = {
            "path": path_entry,
            "is_valid": True,
            "exists": False,
            "is_directory": False,
            "is_file": False,
            "issues": []
        }
        
        if not path_entry:
            result["is_valid"] = False
            result["issues"].append("empty_path")
            return result
        
        # パスが存在するか確認
        path_obj = Path(path_entry)
        
        try:
            if path_obj.exists():
                result["exists"] = True
                if path_obj.is_dir():
                    result["is_directory"] = True
                elif path_obj.is_file():
                    result["is_file"] = True
                    result["issues"].append("path_is_file_not_directory")
            else:
                result["is_valid"] = False
                result["issues"].append("path_not_exists")
        except Exception as e:
            result["is_valid"] = False
            result["issues"].append(f"validation_error: {str(e)}")
        
        # パスが長すぎる場合
        if len(path_entry) > 260:  # WindowsのMAX_PATH
            result["issues"].append("path_too_long")
        
        # 相対パスの場合（通常は絶対パスが推奨）
        if not path_obj.is_absolute():
            result["issues"].append("relative_path")
        
        return result
    
    def diagnose_path(self) -> Dict[str, Any]:
        """
        PATH環境変数を診断
        
        Returns
        -------
        Dict[str, Any]
            診断レポート
        """
        path_str = self.get_path()
        paths = self.parse_path(path_str)
        format_info = self.analyze_path_format(path_str)
        
        # 各パスを検証
        validated_paths = []
        issues = []
        duplicate_paths = []
        invalid_paths = []
        missing_paths = []
        
        seen_paths = set()
        
        for path_entry in paths:
            validation = self.validate_path_entry(path_entry)
            validated_paths.append(validation)
            
            # 重複チェック
            normalized_path = str(Path(path_entry).resolve()) if Path(path_entry).exists() else path_entry.lower()
            if normalized_path in seen_paths:
                duplicate_paths.append(path_entry)
            else:
                seen_paths.add(normalized_path)
            
            # 問題があるパスを記録
            if validation["issues"]:
                if "path_not_exists" in validation["issues"]:
                    missing_paths.append(path_entry)
                else:
                    invalid_paths.append(path_entry)
                issues.extend(validation["issues"])
        
        # 診断サマリー
        diagnosis = {
            "timestamp": datetime.now().isoformat(),
            "path_string": path_str,
            "path_length": len(path_str),
            "path_count": len(paths),
            "format_info": format_info,
            "summary": {
                "total_paths": len(paths),
                "valid_paths": len([p for p in validated_paths if p["is_valid"] and p["exists"]]),
                "invalid_paths": len(invalid_paths),
                "missing_paths": len(missing_paths),
                "duplicate_paths": len(duplicate_paths),
                "total_issues": len(issues)
            },
            "validated_paths": validated_paths,
            "duplicate_paths": duplicate_paths,
            "invalid_paths": invalid_paths,
            "missing_paths": missing_paths,
            "issues": list(set(issues)),  # 重複を除去
            "recommendations": []
        }
        
        # 推奨事項を生成
        if missing_paths:
            diagnosis["recommendations"].append({
                "type": "remove_missing",
                "message": f"{len(missing_paths)}個の存在しないパスを削除することを推奨します",
                "paths": missing_paths
            })
        
        if duplicate_paths:
            diagnosis["recommendations"].append({
                "type": "remove_duplicates",
                "message": f"{len(duplicate_paths)}個の重複パスを削除することを推奨します",
                "paths": duplicate_paths
            })
        
        if format_info["is_legacy"]:
            diagnosis["recommendations"].append({
                "type": "reformat",
                "message": "PATHが長すぎるか、形式が古い可能性があります。再構築を推奨します"
            })
        
        return diagnosis
    
    def generate_report(self, diagnosis: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        """
        診断レポートを生成
        
        Parameters
        ----------
        diagnosis : Dict[str, Any], optional
            診断結果。Noneの場合は新規に診断を実行
        
        Returns
        -------
        Dict[str, Any]
            診断レポート（JSON形式）
        """
        if diagnosis is None:
            diagnosis = self.diagnose_path()
        
        report = {
            "report_type": "path_diagnosis",
            "generated_at": datetime.now().isoformat(),
            "mini_id": self.mini_id,
            "diagnosis": diagnosis
        }
        
        return report
    
    def save_report(self, report: Dict[str, Any], output_path: Optional[str] = None) -> Path:
        """
        診断レポートをJSONファイルに保存
        
        Parameters
        ----------
        report : Dict[str, Any]
            診断レポート
        output_path : str, optional
            出力パス。Noneの場合はデフォルトパスを使用
        
        Returns
        -------
        Path
            保存されたファイルのパス
        """
        if output_path is None:
            # デフォルト: logs/envfix_diagnosis_YYYYMMDD_HHMMSS.json
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_dir = Path(__file__).resolve().parent.parent.parent / "logs"
            output_dir.mkdir(parents=True, exist_ok=True)
            output_path = output_dir / f"envfix_diagnosis_{timestamp}.json"
        
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(report, f, ensure_ascii=False, indent=2)
        
        self.logger.info(f"Diagnosis report saved: {output_file}")
        return output_file
    
    # ====== STEP2: PATH修復エンジン ======
    
    def backup_path(self, backup_dir: Optional[str] = None) -> Path:
        """
        現在のPATHをJSONとしてバックアップ
        
        Parameters
        ----------
        backup_dir : str, optional
            バックアップディレクトリ。Noneの場合はデフォルト
        
        Returns
        -------
        Path
            バックアップファイルのパス
        """
        if backup_dir is None:
            backup_dir = Path(__file__).resolve().parent.parent.parent / "no_stall_backups"
        else:
            backup_dir = Path(backup_dir)
        
        backup_dir.mkdir(parents=True, exist_ok=True)
        
        path_value = os.environ.get("PATH", "")
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        
        backup_path = backup_dir / f"path_backup_{timestamp}.json"
        
        backup_data = {
            "timestamp": datetime.now().isoformat(),
            "PATH": path_value,
            "path_length": len(path_value),
            "path_count": len(self.parse_path(path_value))
        }
        
        with open(backup_path, "w", encoding="utf-8") as f:
            json.dump(backup_data, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"PATH backup saved: {backup_path}")
        return backup_path
    
    def split_path_list(self, path_value: Optional[str] = None) -> List[str]:
        """
        PATHをリストとして返す
        
        Parameters
        ----------
        path_value : str, optional
            PATH文字列。Noneの場合は環境変数から取得
        
        Returns
        -------
        List[str]
            パスのリスト
        """
        if path_value is None:
            path_value = os.environ.get("PATH", "")
        
        return self.parse_path(path_value)
    
    def remove_invalid_paths(self, path_list: List[str]) -> Tuple[List[str], List[str]]:
        """
        存在しないパスを除去
        
        Parameters
        ----------
        path_list : List[str]
            パスのリスト
        
        Returns
        -------
        Tuple[List[str], List[str]]
            (有効なパス, 無効なパス) のタプル
        """
        valid = []
        invalid = []
        
        for p in path_list:
            try:
                if Path(p).exists():
                    valid.append(p)
                else:
                    invalid.append(p)
            except Exception:
                invalid.append(p)
        
        return valid, invalid
    
    def remove_duplicates(self, path_list: List[str]) -> Tuple[List[str], List[str]]:
        """
        重複を除去（大文字小文字を区別しない）
        
        Parameters
        ----------
        path_list : List[str]
            パスのリスト
        
        Returns
        -------
        Tuple[List[str], List[str]]
            (重複除去後のリスト, 重複パス) のタプル
        """
        seen = set()
        unique = []
        duplicates = []
        
        for p in path_list:
            # 正規化（大文字小文字を統一、パス区切りを統一）
            normalized = str(Path(p).resolve()) if Path(p).exists() else p.lower()
            
            if normalized not in seen:
                seen.add(normalized)
                unique.append(p)
            else:
                duplicates.append(p)
        
        return unique, duplicates
    
    def generate_patch_plan(
        self,
        mode: str = "safe",
        remove_invalid: bool = True,
        remove_duplicates: bool = True,
        remove_file_paths: bool = False,
        max_length: Optional[int] = None
    ) -> Dict[str, Any]:
        """
        修復案（プレビュー）を生成
        
        Parameters
        ----------
        mode : str
            モード（"safe": 安全モード, "aggressive": 攻めモード）
        remove_invalid : bool
            存在しないパスを除去するか
        remove_duplicates : bool
            重複パスを除去するか
        remove_file_paths : bool
            ファイルパスを除去するか（攻めモード）
        max_length : int, optional
            PATHの最大長（超過する場合は警告）
        
        Returns
        -------
        Dict[str, Any]
            修復案
        """
        original = os.environ.get("PATH", "")
        path_list = self.split_path_list(original)
        
        original_count = len(path_list)
        
        # 重複除去
        if remove_duplicates:
            path_list, duplicates = self.remove_duplicates(path_list)
        else:
            duplicates = []
        
        # 無効パス除去
        if remove_invalid:
            path_list, invalids = self.remove_invalid_paths(path_list)
        else:
            invalids = []
        
        # 攻めモード: ファイルパスを除去
        file_paths = []
        if remove_file_paths or mode == "aggressive":
            dir_paths = []
            for p in path_list:
                path_obj = Path(p)
                if path_obj.exists():
                    if path_obj.is_dir():
                        dir_paths.append(p)
                    else:
                        file_paths.append(p)
                else:
                    dir_paths.append(p)
            path_list = dir_paths
        
        # 新しいPATHを生成
        new_path = ";".join(path_list) if os.name == "nt" else ":".join(path_list)
        
        plan = {
            "mode": mode,
            "original_length": len(original),
            "original_count": original_count,
            "cleaned_count": len(path_list),
            "cleaned_length": len(new_path),
            "removed_invalid": invalids,
            "removed_duplicates": duplicates,
            "removed_file_paths": file_paths,
            "new_path": new_path,
            "changes": {
                "removed_count": original_count - len(path_list),
                "kept_count": len(path_list)
            }
        }
        
        # 最大長チェック
        if max_length and len(new_path) > max_length:
            plan["warnings"] = [
                f"新しいPATHの長さ（{len(new_path)}文字）が最大長（{max_length}文字）を超えています"
            ]
        
        return plan
    
    def apply_patch(
        self,
        new_path: Optional[str] = None,
        plan: Optional[Dict[str, Any]] = None,
        create_backup: bool = True,
        dry_run: bool = False
    ) -> Dict[str, Any]:
        """
        新しいPATHをシステム環境変数に書き込む
        
        Parameters
        ----------
        new_path : str, optional
            新しいPATH文字列。Noneの場合はplanから取得
        plan : Dict[str, Any], optional
            修復案。new_pathがNoneの場合に使用
        create_backup : bool
            適用前にバックアップを作成するか
        dry_run : bool
            Trueの場合、実際には書き込まない（テストモード）
        
        Returns
        -------
        Dict[str, Any]
            適用結果
        """
        if new_path is None:
            if plan is None:
                plan = self.generate_patch_plan()
            new_path = plan["new_path"]
        
        result = {
            "success": False,
            "dry_run": dry_run,
            "backup_path": None,
            "applied": False,
            "new_path": new_path,
            "error": None
        }
        
        # バックアップ作成
        if create_backup:
            try:
                backup_path = self.backup_path()
                result["backup_path"] = str(backup_path)
            except Exception as e:
                result["error"] = f"バックアップ作成エラー: {e}"
                self.logger.error(f"Backup failed: {e}")
                return result
        
        if dry_run:
            result["success"] = True
            result["message"] = "ドライラン: PATHは変更されませんでした"
            return result
        
        # Windowsの場合: レジストリに書き込み
        if os.name == "nt":
            if not HAS_WINREG:
                result["error"] = "winregモジュールが利用できません（Windows以外の環境？）"
                return result
            
            # まずユーザー環境変数に書き込みを試みる（管理者権限不要）
            try:
                with winreg.OpenKey(
                    winreg.HKEY_CURRENT_USER,
                    r"Environment",
                    0,
                    winreg.KEY_SET_VALUE
                ) as key:
                    winreg.SetValueEx(key, "Path", 0, winreg.REG_EXPAND_SZ, new_path)
                
                result["success"] = True
                result["applied"] = True
                result["message"] = "PATHが正常に更新されました（ユーザー環境変数）。新しいシェルで有効になります。"
                result["target"] = "user"
                
                self.logger.info("PATH updated successfully (user environment)")
                
            except Exception as e:
                # ユーザー環境変数への書き込みが失敗した場合、システム環境変数を試みる
                self.logger.warning(f"User environment update failed: {e}, trying system environment")
                try:
                    # システム環境変数に書き込み（管理者権限が必要）
                    with winreg.OpenKey(
                        winreg.HKEY_LOCAL_MACHINE,
                        r"SYSTEM\CurrentControlSet\Control\Session Manager\Environment",
                        0,
                        winreg.KEY_SET_VALUE
                    ) as key:
                        winreg.SetValueEx(key, "Path", 0, winreg.REG_EXPAND_SZ, new_path)
                    
                    result["success"] = True
                    result["applied"] = True
                    result["message"] = "PATHが正常に更新されました（システム環境変数）。新しいシェルで有効になります。"
                    result["target"] = "system"
                    
                    self.logger.info("PATH updated successfully (system environment)")
                    
                except Exception as e2:
                    result["error"] = f"PATH更新エラー: {e2} (ユーザー環境変数: {e})"
                    result["error_hint"] = "管理者権限が必要な可能性があります。管理者として実行してください。"
                    self.logger.error(f"PATH update failed: {e2}")
                    return result
        
        else:
            # Unix系の場合（将来の拡張用）
            result["error"] = "Unix系OSのPATH更新は未実装です"
            return result
        
        return result
    
    def handle_task(self, task: Dict[str, Any]) -> Dict[str, Any]:
        """
        タスクを処理（MiniBaseの実装）
        
        Parameters
        ----------
        task : Dict[str, Any]
            タスク情報
        
        Returns
        -------
        Dict[str, Any]
            処理結果
        """
        task_type = task.get("type", "")
        task_data = task.get("data", {})
        
        if task_type == "diagnose":
            # PATH診断タスク
            diagnosis = self.diagnose_path()
            report = self.generate_report(diagnosis)
            
            # レポートを保存
            output_path = task_data.get("output_path")
            saved_path = self.save_report(report, output_path)
            
            return {
                "success": True,
                "task_type": task_type,
                "diagnosis": diagnosis,
                "report_path": str(saved_path),
                "summary": diagnosis["summary"]
            }
        
        elif task_type == "check":
            # 簡易チェックタスク
            diagnosis = self.diagnose_path()
            return {
                "success": True,
                "task_type": task_type,
                "summary": diagnosis["summary"],
                "has_issues": diagnosis["summary"]["total_issues"] > 0
            }
        
        elif task_type == "fix" or task_type == "repair":
            # PATH修復タスク
            mode = task_data.get("mode", "safe")
            dry_run = task_data.get("dry_run", True)  # デフォルトはドライラン
            
            # 修復案を生成
            plan = self.generate_patch_plan(mode=mode)
            
            # 適用
            apply_result = self.apply_patch(plan=plan, dry_run=dry_run)
            
            return {
                "success": apply_result["success"],
                "task_type": task_type,
                "mode": mode,
                "plan": plan,
                "apply_result": apply_result,
                "dry_run": dry_run
            }
        
        elif task_type == "plan":
            # 修復案生成タスク（適用しない）
            mode = task_data.get("mode", "safe")
            plan = self.generate_patch_plan(mode=mode)
            
            return {
                "success": True,
                "task_type": task_type,
                "mode": mode,
                "plan": plan
            }
        
        else:
            return {
                "success": False,
                "error": f"Unknown task type: {task_type}",
                "supported_types": ["diagnose", "check", "fix", "repair", "plan"]
            }
    
    def handle_task_commander(self, task: str, **kwargs) -> Dict[str, Any]:
        """
        Commander形式のタスク処理
        
        Parameters
        ----------
        task : str
            タスク名（"diagnose", "plan", "fix"）
        **kwargs
            追加パラメータ（aggressive など）
        
        Returns
        -------
        Dict[str, Any]
            処理結果（Commander形式）
        """
        if task == "diagnose":
            diag = self.diagnose_path()
            return {
                "mini": "envfix",
                "task": "diagnose",
                "status": "ok",
                "result": diag
            }
        
        if task == "plan":
            plan = self.generate_patch_plan(mode="safe")
            return {
                "mini": "envfix",
                "task": "plan",
                "status": "ok",
                "result": plan
            }
        
        if task == "fix":
            aggressive = kwargs.get("aggressive", False)
            mode = "aggressive" if aggressive else "safe"
            plan = self.generate_patch_plan(mode=mode)
            applied = self.apply_patch(plan=plan, dry_run=False)
            return {
                "mini": "envfix",
                "task": f"fix({mode})",
                "status": "ok" if applied.get("success", False) else "ng",
                "result": plan
            }
        
        return {
            "mini": "envfix",
            "task": task,
            "status": "unknown_task"
        }


def main():
    """テスト実行"""
    mini = EnvFixMini()
    
    print("=" * 60)
    print("EnvFix Mini - PATH診断テスト")
    print("=" * 60)
    print()
    
    # 診断実行
    diagnosis = mini.diagnose_path()
    
    # サマリー表示
    summary = diagnosis["summary"]
    print("📊 診断サマリー:")
    print(f"  総パス数: {summary['total_paths']}")
    print(f"  有効なパス: {summary['valid_paths']}")
    print(f"  無効なパス: {summary['invalid_paths']}")
    print(f"  存在しないパス: {summary['missing_paths']}")
    print(f"  重複パス: {summary['duplicate_paths']}")
    print(f"  問題数: {summary['total_issues']}")
    print()
    
    # 推奨事項表示
    if diagnosis["recommendations"]:
        print("💡 推奨事項:")
        for rec in diagnosis["recommendations"]:
            print(f"  - {rec['message']}")
        print()
    
    # レポート保存
    report = mini.generate_report(diagnosis)
    saved_path = mini.save_report(report)
    print(f"✅ 診断レポートを保存しました: {saved_path}")


if __name__ == "__main__":
    main()

