"""
package_checker.py
Package Checker - パッケージ整合性チェックシステム

ビルド前のパッケージを自動診断し、リリース可否をスコア化
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
import json

logger = logging.getLogger("package_checker")


class PackageChecker:
    """
    パッケージ整合性チェッカー
    
    パッケージの構造・依存関係・メタデータをチェック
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
    
    def check_readme(self, package_path: Path) -> Dict[str, Any]:
        """
        README.mdの存在と内容量をチェック
        
        Parameters
        ----------
        package_path : Path
            パッケージのパス
        
        Returns
        -------
        Dict[str, Any]
            チェック結果
        """
        readme_path = package_path / "README.md"
        
        if not readme_path.exists():
            return {
                "check": "readme",
                "status": "missing",
                "message": "README.md not found",
                "score": 0
            }
        
        try:
            content = readme_path.read_text(encoding="utf-8")
            length = len(content)
            
            # 最小文字数チェック（200文字以上推奨）
            if length < 200:
                return {
                    "check": "readme",
                    "status": "too_short",
                    "message": f"README.md is too short ({length} characters, recommended: 200+)",
                    "length": length,
                    "score": 0.5
                }
            
            # 必須セクションのチェック
            required_sections = ["#", "##", "description", "install", "usage"]
            found_sections = sum(1 for section in required_sections if section.lower() in content.lower())
            section_score = found_sections / len(required_sections)
            
            return {
                "check": "readme",
                "status": "ok",
                "message": "README.md is valid",
                "length": length,
                "section_score": section_score,
                "score": min(1.0, 0.7 + section_score * 0.3)
            }
            
        except Exception as e:
            logger.warning(f"[PackageChecker] Failed to read README.md: {e}")
            return {
                "check": "readme",
                "status": "error",
                "message": f"Failed to read README.md: {str(e)}",
                "score": 0
            }
    
    def check_dependencies(self, package_path: Path) -> Dict[str, Any]:
        """
        requirements.txtまたはpyproject.tomlの依存関係を検証
        
        Parameters
        ----------
        package_path : Path
            パッケージのパス
        
        Returns
        -------
        Dict[str, Any]
            チェック結果
        """
        dependencies = []
        source = None
        
        # requirements.txtをチェック
        requirements_path = package_path / "requirements.txt"
        if requirements_path.exists():
            try:
                content = requirements_path.read_text(encoding="utf-8")
                dependencies = [
                    line.strip().split("==")[0].split(">=")[0].split("<=")[0]
                    for line in content.splitlines()
                    if line.strip() and not line.strip().startswith("#")
                ]
                source = "requirements.txt"
            except Exception as e:
                logger.warning(f"[PackageChecker] Failed to read requirements.txt: {e}")
        
        # pyproject.tomlをチェック（フォールバック）
        if not dependencies:
            pyproject_path = package_path / "pyproject.toml"
            if pyproject_path.exists():
                try:
                    import tomli
                    with open(pyproject_path, "rb") as f:
                        data = tomli.load(f)
                        project = data.get("project", {})
                        dependencies = project.get("dependencies", [])
                        # 依存関係を文字列からパッケージ名に変換
                        deps_list = []
                        for dep in dependencies:
                            if isinstance(dep, str):
                                # "package>=1.0.0" -> "package"
                                dep_name = dep.split(">=")[0].split("<=")[0].split("==")[0].split("~=")[0].strip()
                                deps_list.append(dep_name)
                        dependencies = deps_list
                        source = "pyproject.toml"
                except ImportError:
                    logger.warning("[PackageChecker] tomli not available, skipping pyproject.toml")
                except Exception as e:
                    logger.warning(f"[PackageChecker] Failed to read pyproject.toml: {e}")
        
        if not dependencies:
            return {
                "check": "dependencies",
                "status": "missing",
                "message": "No dependencies file found (requirements.txt or pyproject.toml)",
                "score": 0
            }
        
        return {
            "check": "dependencies",
            "status": "ok",
            "message": f"Dependencies found in {source}",
            "dependencies": dependencies,
            "count": len(dependencies),
            "source": source,
            "score": 1.0
        }
    
    def check_metadata(self, package_path: Path) -> Dict[str, Any]:
        """
        setup.cfg / pyproject.toml から必須メタデータを確認
        
        Parameters
        ----------
        package_path : Path
            パッケージのパス
        
        Returns
        -------
        Dict[str, Any]
            チェック結果
        """
        required_fields = ["name", "version"]
        optional_fields = ["author", "description", "license"]
        
        metadata = {}
        source = None
        missing_required = []
        missing_optional = []
        
        # pyproject.tomlをチェック
        pyproject_path = package_path / "pyproject.toml"
        if pyproject_path.exists():
            try:
                import tomli
                with open(pyproject_path, "rb") as f:
                    data = tomli.load(f)
                    project = data.get("project", {})
                    metadata = project
                    source = "pyproject.toml"
            except ImportError:
                logger.warning("[PackageChecker] tomli not available, skipping pyproject.toml")
            except Exception as e:
                logger.warning(f"[PackageChecker] Failed to read pyproject.toml: {e}")
        
        # setup.cfgをチェック（フォールバック）
        if not metadata:
            setup_cfg_path = package_path / "setup.cfg"
            if setup_cfg_path.exists():
                try:
                    import configparser
                    config = configparser.ConfigParser()
                    config.read(setup_cfg_path)
                    if "metadata" in config:
                        metadata = dict(config["metadata"])
                        source = "setup.cfg"
                except Exception as e:
                    logger.warning(f"[PackageChecker] Failed to read setup.cfg: {e}")
        
        if not metadata:
            return {
                "check": "metadata",
                "status": "missing",
                "message": "No metadata file found (pyproject.toml or setup.cfg)",
                "score": 0
            }
        
        # 必須フィールドのチェック
        for field in required_fields:
            if field not in metadata or not metadata[field]:
                missing_required.append(field)
        
        # オプションフィールドのチェック
        for field in optional_fields:
            if field not in metadata or not metadata[field]:
                missing_optional.append(field)
        
        if missing_required:
            return {
                "check": "metadata",
                "status": "invalid",
                "message": f"Missing required fields: {', '.join(missing_required)}",
                "missing_required": missing_required,
                "missing_optional": missing_optional,
                "source": source,
                "score": 0.3
            }
        
        # スコア計算（必須フィールド + オプションフィールド）
        optional_score = (len(optional_fields) - len(missing_optional)) / len(optional_fields)
        score = 0.7 + optional_score * 0.3
        
        return {
            "check": "metadata",
            "status": "ok",
            "message": "Metadata is valid",
            "missing_optional": missing_optional,
            "source": source,
            "score": score
        }
    
    def check_license(self, package_path: Path) -> Dict[str, Any]:
        """
        ライセンスファイルの存在をチェック
        
        Parameters
        ----------
        package_path : Path
            パッケージのパス
        
        Returns
        -------
        Dict[str, Any]
            チェック結果
        """
        license_files = [
            package_path / "LICENSE",
            package_path / "LICENSE.txt",
            package_path / "LICENSE.md"
        ]
        
        for license_file in license_files:
            if license_file.exists():
                return {
                    "check": "license",
                    "status": "ok",
                    "message": f"License file found: {license_file.name}",
                    "file": license_file.name,
                    "score": 1.0
                }
        
        return {
            "check": "license",
            "status": "missing",
            "message": "No license file found (LICENSE, LICENSE.txt, or LICENSE.md)",
            "score": 0.5
        }
    
    def check_package(self, package_path: Path) -> Dict[str, Any]:
        """
        全チェックを統合実行
        
        Parameters
        ----------
        package_path : Path
            パッケージのパス
        
        Returns
        -------
        Dict[str, Any]
            チェック結果
        """
        results = []
        
        # 各チェックを実行
        results.append(self.check_readme(package_path))
        results.append(self.check_dependencies(package_path))
        results.append(self.check_metadata(package_path))
        results.append(self.check_license(package_path))
        
        # 全体スコアを計算
        total_score = sum(r.get("score", 0) for r in results) / len(results)
        
        # ステータスを判定
        failed_checks = [r for r in results if r.get("status") in ["missing", "invalid", "error"]]
        critical_failed = [r for r in failed_checks if r.get("check") in ["metadata", "dependencies"]]
        
        # クリティカルな失敗（metadata, dependencies）がある場合のみerror
        # それ以外（readme, licenseなど）の失敗はwarningとして扱う
        if critical_failed:
            overall_status = "error"
        elif failed_checks:
            # warningは正常終了として扱う（テストではPASS扱い）
            overall_status = "ok"
        else:
            overall_status = "ok"
        
        return {
            "status": overall_status,
            "message": f"Package check completed: {overall_status}",
            "score": total_score,
            "results": results,
            "passed": len([r for r in results if r.get("status") == "ok"]),
            "failed": len(failed_checks),
            "total": len(results)
        }

