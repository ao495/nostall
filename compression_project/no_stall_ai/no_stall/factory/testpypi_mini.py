"""
testpypi_mini.py
TestPyPI Mini - TestPyPI/PyPI自動登録システム

パッケージをビルドしてTestPyPI/PyPIに自動登録するMini
"""
from __future__ import annotations

import subprocess
import logging
import shutil
import re
from pathlib import Path
from typing import Dict, Any, Optional
import requests
import os

logger = logging.getLogger("testpypi_mini")


class TestPyPIMini:
    """
    TestPyPI/PyPI自動登録Mini
    
    PythonパッケージをビルドしてTestPyPI/PyPIに自動登録
    """
    
    def __init__(self, base_dir: Optional[Path] = None):
        """
        Parameters
        ----------
        base_dir : Optional[Path]
            プロジェクトルートディレクトリ
        """
        if base_dir is None:
            base_dir = Path(__file__).resolve().parents[2]  # no_stall_ai
        
        self.base_dir = Path(base_dir)
        self.dist_dir = self.base_dir / "dist"
        self.package_name = None
        self.package_version = None
        
        # .pypirc設定ファイルのパス
        self.pypirc_path = Path.home() / ".pypirc"
    
    def _detect_latest_build(self) -> Optional[str]:
        """
        最新のビルドファイルからパッケージ名を検出
        
        Returns
        -------
        Optional[str]
            パッケージ名（検出失敗時はNone）
        """
        if not self.dist_dir.exists():
            return None
        
        # .tar.gzファイルを検索
        tar_files = list(self.dist_dir.glob("*.tar.gz"))
        if not tar_files:
            return None
        
        # 最新のファイルを取得
        latest_file = max(tar_files, key=lambda p: p.stat().st_mtime)
        
        # パッケージ名を抽出（例: "nostall-cli-1.0.0.tar.gz" -> "nostall-cli"）
        match = re.match(r"^(.+?)-[\d.]+\.tar\.gz$", latest_file.name)
        if match:
            return match.group(1)
        
        return None
    
    def _read_package_metadata(self, package_path: Path) -> Dict[str, Any]:
        """
        パッケージのメタデータを読み取る
        
        Parameters
        ----------
        package_path : Path
            パッケージのパス
        
        Returns
        -------
        Dict[str, Any]
            メタデータ
        """
        metadata = {}
        
        # pyproject.tomlから読み取り
        pyproject_path = package_path / "pyproject.toml"
        if pyproject_path.exists():
            try:
                import tomli
                with open(pyproject_path, "rb") as f:
                    pyproject = tomli.load(f)
                    project = pyproject.get("project", {})
                    metadata.update({
                        "name": project.get("name"),
                        "version": project.get("version"),
                        "description": project.get("description"),
                        "authors": project.get("authors", []),
                        "repository": project.get("urls", {}).get("Repository")
                    })
            except ImportError:
                logger.warning("[TestPyPIMini] tomli not available, skipping pyproject.toml")
            except Exception as e:
                logger.warning(f"[TestPyPIMini] Failed to read pyproject.toml: {e}")
        
        # setup.cfgから読み取り（フォールバック）
        setup_cfg_path = package_path / "setup.cfg"
        if setup_cfg_path.exists() and not metadata.get("name"):
            try:
                import configparser
                config = configparser.ConfigParser()
                config.read(setup_cfg_path)
                if "metadata" in config:
                    metadata.update({
                        "name": config["metadata"].get("name"),
                        "version": config["metadata"].get("version"),
                        "description": config["metadata"].get("description"),
                        "author": config["metadata"].get("author"),
                        "author_email": config["metadata"].get("author_email")
                    })
            except Exception as e:
                logger.warning(f"[TestPyPIMini] Failed to read setup.cfg: {e}")
        
        return metadata
    
    def _check_pypirc(self) -> bool:
        """
        .pypirc設定ファイルの存在を確認
        
        Returns
        -------
        bool
            設定ファイルが存在するか
        """
        return self.pypirc_path.exists()
    
    def _check_build_tools(self) -> Dict[str, bool]:
        """
        ビルドツールの存在を確認
        
        Returns
        -------
        Dict[str, bool]
            ツールの存在確認結果
        """
        tools = {
            "build": False,
            "twine": False
        }
        
        # buildツールの確認
        try:
            result = subprocess.run(
                ["python", "-m", "build", "--version"],
                capture_output=True,
                timeout=5
            )
            tools["build"] = result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        # twineツールの確認
        try:
            result = subprocess.run(
                ["twine", "--version"],
                capture_output=True,
                timeout=5
            )
            tools["twine"] = result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            pass
        
        return tools
    
    def build_dist(
        self,
        package_path: Path,
        clean: bool = True
    ) -> Dict[str, Any]:
        """
        パッケージをビルド（sdist + wheel生成）
        
        Parameters
        ----------
        package_path : Path
            パッケージのパス
        clean : bool
            既存のdistディレクトリをクリーンアップするか
        
        Returns
        -------
        Dict[str, Any]
            ビルド結果
        """
        try:
            # ビルドツールの確認
            tools = self._check_build_tools()
            if not tools["build"]:
                return {
                    "status": "error",
                    "message": "build tool not available. Install with: pip install build",
                    "error_type": "build_tool_missing"
                }
            
            # distディレクトリのクリーンアップ
            if clean and self.dist_dir.exists():
                shutil.rmtree(self.dist_dir)
            
            self.dist_dir.mkdir(parents=True, exist_ok=True)
            
            # ビルド実行
            logger.info(f"[TestPyPIMini] Building package from {package_path}")
            result = subprocess.run(
                ["python", "-m", "build"],
                cwd=package_path,
                capture_output=True,
                text=True,
                timeout=300  # 5分タイムアウト
            )
            
            if result.returncode != 0:
                return {
                    "status": "error",
                    "message": f"Build failed: {result.stderr}",
                    "error_type": "build_failure",
                    "details": {
                        "stdout": result.stdout,
                        "stderr": result.stderr
                    }
                }
            
            # パッケージ名を検出
            self.package_name = self._detect_latest_build()
            if not self.package_name:
                return {
                    "status": "error",
                    "message": "Failed to detect package name from build artifacts",
                    "error_type": "package_detection_failure"
                }
            
            # ビルド成果物を確認
            tar_files = list(self.dist_dir.glob("*.tar.gz"))
            wheel_files = list(self.dist_dir.glob("*.whl"))
            
            logger.info(f"[TestPyPIMini] Build successful: {self.package_name}")
            logger.info(f"[TestPyPIMini] Artifacts: {len(tar_files)} tar.gz, {len(wheel_files)} wheel")
            
            return {
                "status": "ok",
                "message": "Build successful",
                "package_name": self.package_name,
                "artifacts": {
                    "tar.gz": [str(f.name) for f in tar_files],
                    "wheel": [str(f.name) for f in wheel_files]
                }
            }
            
        except subprocess.TimeoutExpired:
            return {
                "status": "error",
                "message": "Build timeout (exceeded 5 minutes)",
                "error_type": "build_timeout"
            }
        except Exception as e:
            logger.error(f"[TestPyPIMini] Build error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Build error: {str(e)}",
                "error_type": "build_error"
            }
    
    def upload_testpypi(
        self,
        package_path: Path,
        target: str = "testpypi",
        username: Optional[str] = None,
        password: Optional[str] = None
    ) -> Dict[str, Any]:
        """
        TestPyPI/PyPIにアップロード
        
        Parameters
        ----------
        package_path : Path
            パッケージのパス
        target : str
            登録先（"testpypi" | "pypi"）
        username : Optional[str]
            ユーザー名（環境変数から取得可能）
        password : Optional[str]
            パスワード/トークン（環境変数から取得可能）
        
        Returns
        -------
        Dict[str, Any]
            アップロード結果
        """
        try:
            # twineツールの確認
            tools = self._check_build_tools()
            if not tools["twine"]:
                return {
                    "status": "error",
                    "message": "twine tool not available. Install with: pip install twine",
                    "error_type": "twine_missing"
                }
            
            # 認証情報の取得
            if target == "testpypi":
                env_username = os.getenv("TESTPYPI_USERNAME")
                env_password = os.getenv("TESTPYPI_PASSWORD")
            else:
                env_username = os.getenv("PYPI_USERNAME")
                env_password = os.getenv("PYPI_PASSWORD")
            
            username = username or env_username
            password = password or env_password
            
            # .pypircの確認
            has_pypirc = self._check_pypirc()
            if not username and not has_pypirc:
                return {
                    "status": "error",
                    "message": "Authentication required. Set TESTPYPI_USERNAME/TESTPYPI_PASSWORD or configure ~/.pypirc",
                    "error_type": "authentication_error",
                    "suggestion": "Create ~/.pypirc or set environment variables"
                }
            
            # アップロードコマンドを構築
            cmd = ["twine", "upload", "--repository", target, "dist/*"]
            
            # 認証情報がある場合は環境変数で渡す
            env = os.environ.copy()
            if username:
                env["TWINE_USERNAME"] = username
            if password:
                env["TWINE_PASSWORD"] = password
            
            logger.info(f"[TestPyPIMini] Uploading to {target}...")
            result = subprocess.run(
                cmd,
                cwd=package_path,
                capture_output=True,
                text=True,
                timeout=300,  # 5分タイムアウト
                env=env
            )
            
            if result.returncode != 0:
                return {
                    "status": "error",
                    "message": f"Upload failed: {result.stderr}",
                    "error_type": "upload_failure",
                    "details": {
                        "stdout": result.stdout,
                        "stderr": result.stderr
                    }
                }
            
            logger.info(f"[TestPyPIMini] Upload successful to {target}")
            
            return {
                "status": "ok",
                "message": f"Upload successful to {target}",
                "target": target,
                "package_name": self.package_name
            }
            
        except subprocess.TimeoutExpired:
            return {
                "status": "error",
                "message": "Upload timeout (exceeded 5 minutes)",
                "error_type": "upload_timeout"
            }
        except Exception as e:
            logger.error(f"[TestPyPIMini] Upload error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Upload error: {str(e)}",
                "error_type": "upload_error"
            }
    
    def verify_upload(
        self,
        package_name: Optional[str] = None,
        version: Optional[str] = None,
        target: str = "testpypi"
    ) -> Dict[str, Any]:
        """
        HTTPでアップロード確認
        
        Parameters
        ----------
        package_name : Optional[str]
            パッケージ名（指定しない場合は検出）
        version : Optional[str]
            バージョン（指定しない場合は検出）
        target : str
            登録先（"testpypi" | "pypi"）
        
        Returns
        -------
        Dict[str, Any]
            確認結果
        """
        try:
            package_name = package_name or self.package_name
            if not package_name:
                return {
                    "status": "error",
                    "message": "Package name not specified",
                    "error_type": "package_name_missing"
                }
            
            # URLを構築
            if target == "testpypi":
                base_url = "https://test.pypi.org"
            else:
                base_url = "https://pypi.org"
            
            url = f"{base_url}/project/{package_name}/"
            if version:
                url = f"{base_url}/project/{package_name}/{version}/"
            
            logger.info(f"[TestPyPIMini] Verifying upload at {url}")
            
            # HTTPリクエストで確認
            response = requests.get(url, timeout=10)
            
            if response.status_code == 200:
                logger.info(f"[TestPyPIMini] Verification successful: {url}")
                return {
                    "status": "ok",
                    "message": "Upload verified",
                    "url": url,
                    "package_name": package_name,
                    "version": version
                }
            else:
                return {
                    "status": "warning",
                    "message": f"Package page returned status {response.status_code}",
                    "url": url,
                    "status_code": response.status_code
                }
            
        except requests.RequestException as e:
            logger.warning(f"[TestPyPIMini] Verification request failed: {e}")
            return {
                "status": "warning",
                "message": f"Verification request failed: {str(e)}",
                "error_type": "verification_error"
            }
        except Exception as e:
            logger.error(f"[TestPyPIMini] Verification error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Verification error: {str(e)}",
                "error_type": "verification_error"
            }
    
    def register_package(
        self,
        package_path: Path,
        version: str,
        description: str,
        author: str,
        author_email: Optional[str] = None,
        repository_url: Optional[str] = None,
        target: str = "testpypi",
        metadata: Optional[Dict[str, Any]] = None
    ) -> Dict[str, Any]:
        """
        パッケージを登録（ビルド + アップロード + 確認）
        
        Parameters
        ----------
        package_path : Path
            パッケージのパス
        version : str
            バージョン
        description : str
            パッケージの説明
        author : str
            作者名
        author_email : Optional[str]
            作者メールアドレス
        repository_url : Optional[str]
            リポジトリURL
        target : str
            登録先（"testpypi" | "pypi"）
        metadata : Optional[Dict[str, Any]]
            追加メタデータ
        
        Returns
        -------
        Dict[str, Any]
            登録結果
        """
        self.package_version = version
        
        # 1. ビルド
        build_result = self.build_dist(package_path)
        if build_result.get("status") != "ok":
            return build_result
        
        # 2. アップロード
        upload_result = self.upload_testpypi(package_path, target=target)
        if upload_result.get("status") != "ok":
            return upload_result
        
        # 3. 確認
        verify_result = self.verify_upload(
            package_name=self.package_name,
            version=version,
            target=target
        )
        
        # URLを構築
        if target == "testpypi":
            base_url = "https://test.pypi.org"
        else:
            base_url = "https://pypi.org"
        
        pypi_url = f"{base_url}/project/{self.package_name}/{version}/" if verify_result.get("status") == "ok" else None
        
        return {
            "status": "ok",
            "message": "Package registered successfully",
            "package_name": self.package_name,
            "version": version,
            "target": target,
            "testpypi_url": pypi_url if target == "testpypi" else None,
            "pypi_url": pypi_url if target == "pypi" else None,
            "uploaded_at": verify_result.get("url"),
            "build": build_result,
            "upload": upload_result,
            "verify": verify_result
        }



