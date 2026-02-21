"""
test_runner_mini.py
Test Runner Mini - テスト自動実行システム

pytestを自動実行し、結果をJSON形式で返すFactory Mini
"""
from __future__ import annotations

import subprocess
import json
import logging
from pathlib import Path
from typing import Dict, Any, Optional, List
from datetime import datetime

logger = logging.getLogger("test_runner_mini")


class TestRunnerMini:
    """
    テスト自動実行Mini
    
    pytestを実行して結果を収集・出力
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
        self.logs_dir = self.base_dir / "logs" / "factory"
        self.logs_dir.mkdir(parents=True, exist_ok=True)
    
    def _check_pytest_available(self) -> bool:
        """
        pytestが利用可能か確認
        
        Returns
        -------
        bool
            pytestが利用可能か
        """
        try:
            result = subprocess.run(
                ["python", "-m", "pytest", "--version"],
                capture_output=True,
                timeout=5
            )
            return result.returncode == 0
        except (subprocess.TimeoutExpired, FileNotFoundError):
            return False
    
    def _find_test_files(self, package_path: Path, test_pattern: str = "test_*.py") -> List[Path]:
        """
        テストファイルを検索
        
        Parameters
        ----------
        package_path : Path
            パッケージのパス
        test_pattern : str
            テストファイルのパターン
        
        Returns
        -------
        List[Path]
            テストファイルのリスト
        """
        test_files = []
        
        # tests/ディレクトリを検索
        tests_dir = package_path / "tests"
        if tests_dir.exists():
            test_files.extend(tests_dir.rglob(test_pattern))
        
        # パッケージ内のtest_*.pyを検索
        test_files.extend(package_path.rglob(test_pattern))
        
        # 重複を除去
        return list(set(test_files))
    
    def run_tests(
        self,
        package_path: Path,
        test_pattern: str = "test_*.py",
        verbose: bool = False,
        coverage: bool = False
    ) -> Dict[str, Any]:
        """
        テストを実行
        
        Parameters
        ----------
        package_path : Path
            パッケージのパス
        test_pattern : str
            テストファイルのパターン
        verbose : bool
            詳細出力するか
        coverage : bool
            カバレッジレポートを生成するか
        
        Returns
        -------
        Dict[str, Any]
            テスト実行結果
        """
        try:
            # pytestが利用可能か確認
            if not self._check_pytest_available():
                return {
                    "status": "error",
                    "message": "pytest not available. Install with: pip install pytest",
                    "error_type": "pytest_not_available"
                }
            
            # テストファイルを検索
            test_files = self._find_test_files(package_path, test_pattern)
            
            if not test_files:
                return {
                    "status": "warning",
                    "message": "No test files found",
                    "test_files": [],
                    "passed": 0,
                    "failed": 0,
                    "skipped": 0,
                    "total": 0
                }
            
            logger.info(f"[TestRunnerMini] Found {len(test_files)} test files")
            
            # pytestコマンドを構築
            cmd = ["python", "-m", "pytest"]
            
            if verbose:
                cmd.append("-v")
            else:
                cmd.append("-q")
            
            if coverage:
                cmd.extend(["--cov", str(package_path), "--cov-report=json"])
            
            # JSON形式で結果を出力
            cmd.extend(["--json-report", "--json-report-file=-"])
            
            # テストファイルを追加
            cmd.extend([str(f) for f in test_files])
            
            logger.info(f"[TestRunnerMini] Running tests: {len(test_files)} files")
            
            # テスト実行
            result = subprocess.run(
                cmd,
                cwd=package_path,
                capture_output=True,
                text=True,
                timeout=600  # 10分タイムアウト
            )
            
            # 結果をパース
            test_results = self._parse_pytest_output(result.stdout, result.stderr, result.returncode)
            
            # ログファイルに保存
            log_file = self._export_log(test_results, package_path)
            
            return {
                "status": "ok" if test_results["failed"] == 0 else "error",
                "message": "Tests completed",
                "test_files": [str(f.relative_to(package_path)) for f in test_files],
                "passed": test_results["passed"],
                "failed": test_results["failed"],
                "skipped": test_results["skipped"],
                "total": test_results["total"],
                "duration_sec": test_results.get("duration_sec", 0),
                "coverage": test_results.get("coverage"),
                "log_file": str(log_file) if log_file else None,
                "returncode": result.returncode
            }
            
        except subprocess.TimeoutExpired:
            return {
                "status": "error",
                "message": "Test execution timeout (exceeded 10 minutes)",
                "error_type": "timeout"
            }
        except Exception as e:
            logger.error(f"[TestRunnerMini] Test execution error: {e}", exc_info=True)
            return {
                "status": "error",
                "message": f"Test execution error: {str(e)}",
                "error_type": "test_error"
            }
    
    def _parse_pytest_output(
        self,
        stdout: str,
        stderr: str,
        returncode: int
    ) -> Dict[str, Any]:
        """
        pytest出力をパース
        
        Parameters
        ----------
        stdout : str
            標準出力
        stderr : str
            標準エラー出力
        returncode : int
            終了コード
        
        Returns
        -------
        Dict[str, Any]
            パース結果
        """
        result = {
            "passed": 0,
            "failed": 0,
            "skipped": 0,
            "total": 0,
            "duration_sec": 0
        }
        
        # JSONレポートを探す
        try:
            # pytest-json-reportプラグインの出力をパース
            if "{" in stdout:
                # JSONレポートが含まれている場合
                json_start = stdout.find("{")
                json_end = stdout.rfind("}") + 1
                if json_start >= 0 and json_end > json_start:
                    json_str = stdout[json_start:json_end]
                    json_data = json.loads(json_str)
                    
                    result["passed"] = json_data.get("summary", {}).get("passed", 0)
                    result["failed"] = json_data.get("summary", {}).get("failed", 0)
                    result["skipped"] = json_data.get("summary", {}).get("skipped", 0)
                    result["total"] = json_data.get("summary", {}).get("total", 0)
                    result["duration_sec"] = json_data.get("duration", 0)
        except Exception:
            pass
        
        # フォールバック: 標準出力から数値を抽出
        if result["total"] == 0:
            import re
            # "X passed, Y failed, Z skipped" パターンを探す
            patterns = [
                r"(\d+)\s+passed",
                r"(\d+)\s+failed",
                r"(\d+)\s+skipped"
            ]
            
            for i, pattern in enumerate(patterns):
                match = re.search(pattern, stdout)
                if match:
                    count = int(match.group(1))
                    if i == 0:
                        result["passed"] = count
                    elif i == 1:
                        result["failed"] = count
                    else:
                        result["skipped"] = count
            
            result["total"] = result["passed"] + result["failed"] + result["skipped"]
        
        # カバレッジ情報を探す
        if "coverage" in stdout.lower():
            coverage_match = re.search(r"TOTAL\s+(\d+)\s+(\d+)\s+(\d+)%", stdout)
            if coverage_match:
                result["coverage"] = {
                    "total": int(coverage_match.group(1)),
                    "covered": int(coverage_match.group(2)),
                    "percent": float(coverage_match.group(3))
                }
        
        return result
    
    def _export_log(
        self,
        test_results: Dict[str, Any],
        package_path: Path
    ) -> Optional[Path]:
        """
        テスト結果をログファイルに出力
        
        Parameters
        ----------
        test_results : Dict[str, Any]
            テスト結果
        package_path : Path
            パッケージのパス
        
        Returns
        -------
        Optional[Path]
            ログファイルのパス（失敗時はNone）
        """
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            log_file = self.logs_dir / f"test_results_{timestamp}.json"
            
            log_data = {
                "timestamp": datetime.now().isoformat(),
                "package_path": str(package_path.relative_to(self.base_dir)),
                "results": test_results
            }
            
            with open(log_file, "w", encoding="utf-8") as f:
                json.dump(log_data, f, indent=2, ensure_ascii=False)
            
            logger.info(f"[TestRunnerMini] Test results saved to {log_file}")
            return log_file
            
        except Exception as e:
            logger.warning(f"[TestRunnerMini] Failed to export log: {e}")
            return None



