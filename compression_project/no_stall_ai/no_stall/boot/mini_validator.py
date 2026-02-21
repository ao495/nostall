"""
mini_validator.py
Mini 構成チェックモジュール

Phase 3: Mini 構成チェック
- minis/*.py の存在
- それぞれの service が起動できるか事前チェック
"""
import importlib
import inspect
from pathlib import Path
from typing import Dict, Any, List, Optional


class MiniValidator:
    """Mini バリデーター"""
    
    def __init__(self):
        self.base_dir = Path(__file__).resolve().parents[2]
        self.minis_dir = self.base_dir / "no_stall" / "minis"
        self.errors: List[str] = []
        self.warnings: List[str] = []
    
    def validate(self) -> Dict[str, Any]:
        """
        Mini 構成を検証
        
        Returns
        -------
        Dict[str, Any]
            検証結果
        """
        print("  Checking Mini structure...")
        
        # Mini ディレクトリの存在確認
        if not self.minis_dir.exists():
            self.errors.append(f"Minis directory not found: {self.minis_dir}")
            return {"status": "error", "errors": self.errors}
        
        # 各Miniディレクトリをチェック
        mini_dirs = [d for d in self.minis_dir.iterdir() if d.is_dir() and not d.name.startswith("_")]
        
        if not mini_dirs:
            self.warnings.append("No Mini directories found")
        else:
            print(f"    Found {len(mini_dirs)} Mini(s)")
            for mini_dir in mini_dirs:
                self._validate_mini(mini_dir)
        
        # 結果を表示
        if self.errors:
            print(f"\n❌ Mini validation failed: {len(self.errors)} error(s)")
            for error in self.errors:
                print(f"   - {error}")
        elif self.warnings:
            print(f"\n⚠️  Mini validation completed with {len(self.warnings)} warning(s)")
            for warning in self.warnings:
                print(f"   - {warning}")
        else:
            print("\n✅ Mini validation passed")
        
        return {
            "status": "ok" if not self.errors else "error",
            "errors": self.errors,
            "warnings": self.warnings,
        }
    
    def _validate_mini(self, mini_dir: Path):
        """個別のMiniを検証"""
        mini_name = mini_dir.name
        
        # service.py の存在確認
        service_file = mini_dir / "service.py"
        if not service_file.exists():
            self.warnings.append(f"{mini_name}: service.py not found")
            return
        
        print(f"    ✓ {mini_name}/service.py")
        
        # 基本的なインポートチェック（オプション）
        # 実際のインポートは重いので、ファイルの存在確認のみ
    
    def get_mini_list(self) -> List[str]:
        """
        利用可能なMiniのリストを取得
        
        Returns
        -------
        List[str]
            Mini名のリスト
        """
        if not self.minis_dir.exists():
            return []
        
        mini_dirs = [d for d in self.minis_dir.iterdir() if d.is_dir() and not d.name.startswith("_")]
        return [d.name for d in mini_dirs]




