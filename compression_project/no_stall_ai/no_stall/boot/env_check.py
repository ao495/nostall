"""
env_check.py
環境チェックモジュール

Phase 1: 環境チェック
- Python, 必要ライブラリ、OS 判定
- no_stall_ai パス、構成ファイルの存在
"""
import sys
import platform
from pathlib import Path
from typing import Dict, Any, List


class EnvChecker:
    """環境チェッカー"""
    
    def __init__(self):
        self.base_dir = Path(__file__).resolve().parents[2]
        self.errors: List[str] = []
        self.warnings: List[str] = []
    
    def run(self) -> Dict[str, Any]:
        """
        環境チェックを実行
        
        Returns
        -------
        Dict[str, Any]
            チェック結果
        """
        print("  Checking Python version...")
        self._check_python_version()
        
        print("  Checking required libraries...")
        self._check_required_libraries()
        
        print("  Checking OS compatibility...")
        self._check_os()
        
        print("  Checking project structure...")
        self._check_project_structure()
        
        print("  Checking configuration files...")
        self._check_config_files()
        
        # 結果を表示
        if self.errors:
            print(f"\n❌ Environment check failed: {len(self.errors)} error(s)")
            for error in self.errors:
                print(f"   - {error}")
            raise RuntimeError(f"Environment check failed: {', '.join(self.errors)}")
        
        if self.warnings:
            print(f"\n⚠️  Environment check completed with {len(self.warnings)} warning(s)")
            for warning in self.warnings:
                print(f"   - {warning}")
        else:
            print("\n✅ Environment check passed")
        
        return {
            "status": "ok" if not self.errors else "error",
            "errors": self.errors,
            "warnings": self.warnings,
        }
    
    def _check_python_version(self):
        """Python バージョンをチェック"""
        version = sys.version_info
        if version.major < 3 or (version.major == 3 and version.minor < 10):
            self.errors.append(f"Python 3.10+ required, found {version.major}.{version.minor}")
        else:
            print(f"    ✓ Python {version.major}.{version.minor}.{version.micro}")
    
    def _check_required_libraries(self):
        """必要なライブラリをチェック"""
        required = {
            "fastapi": "FastAPI",
            "uvicorn": "Uvicorn",
            "pydantic": "Pydantic",
            "requests": "Requests",
        }
        
        missing = []
        for module, name in required.items():
            try:
                __import__(module)
                print(f"    ✓ {name}")
            except ImportError:
                missing.append(name)
                self.errors.append(f"Missing library: {name} (pip install {module})")
        
        if missing:
            print(f"    ✗ Missing: {', '.join(missing)}")
    
    def _check_os(self):
        """OS 互換性をチェック"""
        system = platform.system()
        print(f"    ✓ OS: {system} {platform.release()}")
        
        if system not in ["Windows", "Linux", "Darwin"]:
            self.warnings.append(f"Unsupported OS: {system}")
    
    def _check_project_structure(self):
        """プロジェクト構造をチェック"""
        required_dirs = [
            "no_stall",
            "no_stall/minis",
            "no_stall/config",
        ]
        
        for dir_path in required_dirs:
            full_path = self.base_dir / dir_path
            if not full_path.exists():
                self.errors.append(f"Missing directory: {dir_path}")
            else:
                print(f"    ✓ {dir_path}/")
    
    def _check_config_files(self):
        """設定ファイルをチェック"""
        config_files = [
            "commander_config.json",
        ]
        
        for config_file in config_files:
            # 複数のパスを試す
            possible_paths = [
                self.base_dir / config_file,
                self.base_dir / "no_stall" / "config" / config_file,
                self.base_dir / "no_stall" / config_file,
            ]
            
            found = False
            for path in possible_paths:
                if path.exists():
                    print(f"    ✓ {config_file} found at {path.relative_to(self.base_dir)}")
                    found = True
                    break
            
            if not found:
                self.warnings.append(f"Config file not found: {config_file} (will be created)")




