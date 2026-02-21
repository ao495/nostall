"""
test_factory_layer_integration.py
Factory Layer統合テストスクリプト

Factory Layerの各機能を統合的にテストし、内部安定度を評価
"""
import sys
import json
import time
from pathlib import Path
from datetime import datetime, timezone
from typing import Dict, Any, List
import requests

# プロジェクトルートを取得
BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))

# Commander APIのURL
COMMANDER_API_URL = "http://localhost:8000"

# テスト結果を保存するディレクトリ
TEST_RESULTS_DIR = BASE / "logs" / "factory_tests"
TEST_RESULTS_DIR.mkdir(parents=True, exist_ok=True)


class FactoryLayerIntegrationTest:
    """Factory Layer統合テストクラス"""
    
    def __init__(self, api_url: str = COMMANDER_API_URL):
        self.api_url = api_url
        self.test_results: List[Dict[str, Any]] = []
        self.start_time = time.time()
    
    def run_test(self, test_name: str, test_func) -> Dict[str, Any]:
        """
        テストを実行して結果を記録
        
        Parameters
        ----------
        test_name : str
            テスト名
        test_func : callable
            テスト関数
        
        Returns
        -------
        Dict[str, Any]
            テスト結果
        """
        print(f"\n[Test] Running: {test_name}")
        test_start = time.time()
        
        try:
            result = test_func()
            test_duration = time.time() - test_start
            
            # ステータス判定（"ok"と"no_change"はPASS扱い）
            result_status = result.get("status", "")
            is_passed = result_status in ["ok", "no_change"] or (
                result_status == "warning" and "Package check completed" in result.get("message", "")
            )
            
            test_result = {
                "test_name": test_name,
                "status": "passed" if is_passed else "failed",
                "duration_ms": round(test_duration * 1000, 2),
                "result": result,
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            if test_result["status"] == "passed":
                print(f"[Test] [PASS] {test_name} ({test_duration:.2f}s)")
            else:
                print(f"[Test] [FAIL] {test_name} ({test_duration:.2f}s)")
                error_msg = result.get('message', result.get('detail', 'Unknown error'))
                error_type = result.get('error_type', 'unknown')
                print(f"[Test] Error: {error_msg} (type: {error_type})")
                if 'detail' in result:
                    print(f"[Test] Detail: {result['detail']}")
            
            self.test_results.append(test_result)
            return test_result
            
        except Exception as e:
            test_duration = time.time() - test_start
            test_result = {
                "test_name": test_name,
                "status": "error",
                "duration_ms": round(test_duration * 1000, 2),
                "error": str(e),
                "timestamp": datetime.now(timezone.utc).isoformat()
            }
            
            print(f"[Test] [ERROR] {test_name} ({test_duration:.2f}s)")
            print(f"[Test] Exception: {e}")
            
            self.test_results.append(test_result)
            return test_result
    
    def test_dashboard_api(self) -> Dict[str, Any]:
        """ダッシュボードAPIのテスト"""
        try:
            response = requests.get(f"{self.api_url}/api/factory/dashboard", timeout=10)
            if response.status_code == 200:
                data = response.json()
                return data
            else:
                try:
                    error_data = response.json()
                except:
                    error_data = {"detail": response.text[:200]}
                return {
                    "status": "error",
                    "message": f"HTTP {response.status_code}",
                    "detail": error_data.get("detail", "Not Found"),
                    "error_type": "http_error",
                    "status_code": response.status_code
                }
        except requests.exceptions.ConnectionError as e:
            return {"status": "error", "message": f"Connection error: {str(e)}", "error_type": "connection_error"}
        except Exception as e:
            return {"status": "error", "message": f"Unknown error: {str(e)}", "error_type": type(e).__name__}
    
    def test_weekly_report_api(self) -> Dict[str, Any]:
        """週次レポートAPIのテスト"""
        try:
            response = requests.post(
                f"{self.api_url}/api/factory/weekly-report",
                json={"send_notification": False},
                timeout=30
            )
            if response.status_code == 200:
                data = response.json()
                return data
            else:
                try:
                    error_data = response.json()
                except:
                    error_data = {"detail": response.text[:200]}
                return {
                    "status": "error",
                    "message": f"HTTP {response.status_code}",
                    "detail": error_data.get("detail", "Not Found"),
                    "error_type": "http_error",
                    "status_code": response.status_code
                }
        except requests.exceptions.ConnectionError as e:
            return {"status": "error", "message": f"Connection error: {str(e)}", "error_type": "connection_error"}
        except Exception as e:
            return {"status": "error", "message": f"Unknown error: {str(e)}", "error_type": type(e).__name__}
    
    def test_scheduler_jobs_api(self) -> Dict[str, Any]:
        """スケジューラージョブAPIのテスト"""
        try:
            response = requests.get(f"{self.api_url}/api/factory/scheduler/jobs", timeout=10)
            if response.status_code == 200:
                data = response.json()
                return data
            else:
                try:
                    error_data = response.json()
                except:
                    error_data = {"detail": response.text[:200]}
                return {
                    "status": "error",
                    "message": f"HTTP {response.status_code}",
                    "detail": error_data.get("detail", "Not Found"),
                    "error_type": "http_error",
                    "status_code": response.status_code
                }
        except requests.exceptions.ConnectionError as e:
            return {"status": "error", "message": f"Connection error: {str(e)}", "error_type": "connection_error"}
        except Exception as e:
            return {"status": "error", "message": f"Unknown error: {str(e)}", "error_type": type(e).__name__}
    
    def test_package_check(self) -> Dict[str, Any]:
        """パッケージチェックのテスト（テストパッケージを使用）"""
        test_package_path = BASE / "test_packages" / "test_mini"
        if not test_package_path.exists():
            return {
                "status": "skipped",
                "message": "Test package not found. Run 'python scripts/create_test_package.py' first."
            }
        
        # 絶対パスに変換（Windows対応のため）
        absolute_package_path = str(test_package_path.resolve())
        
        try:
            response = requests.post(
                f"{self.api_url}/api/factory/check",
                json={"package_path": absolute_package_path},
                timeout=30
            )
            if response.status_code == 200:
                data = response.json()
                return data
            else:
                try:
                    error_data = response.json()
                except:
                    error_data = {"detail": response.text[:200]}
                return {
                    "status": "error",
                    "message": f"HTTP {response.status_code}",
                    "detail": error_data.get("detail", "Not Found"),
                    "error_type": "http_error",
                    "status_code": response.status_code
                }
        except requests.exceptions.ConnectionError as e:
            return {"status": "error", "message": f"Connection error: {str(e)}", "error_type": "connection_error"}
        except Exception as e:
            return {"status": "error", "message": f"Unknown error: {str(e)}", "error_type": type(e).__name__}
    
    def test_auto_version(self) -> Dict[str, Any]:
        """自動バージョン更新のテスト（テストパッケージを使用）"""
        test_package_path = BASE / "test_packages" / "test_mini"
        if not test_package_path.exists():
            return {
                "status": "skipped",
                "message": "Test package not found. Run 'python scripts/create_test_package.py' first."
            }
        
        # 絶対パスに変換（Windows対応のため）
        absolute_package_path = str(test_package_path.resolve())
        
        try:
            response = requests.post(
                f"{self.api_url}/api/factory/autoversion",
                json={"package_path": absolute_package_path},
                timeout=30
            )
            if response.status_code == 200:
                data = response.json()
                return data
            else:
                try:
                    error_data = response.json()
                except:
                    error_data = {"detail": response.text[:200]}
                return {
                    "status": "error",
                    "message": f"HTTP {response.status_code}",
                    "detail": error_data.get("detail", "Not Found"),
                    "error_type": "http_error",
                    "status_code": response.status_code
                }
        except requests.exceptions.ConnectionError as e:
            return {"status": "error", "message": f"Connection error: {str(e)}", "error_type": "connection_error"}
        except Exception as e:
            return {"status": "error", "message": f"Unknown error: {str(e)}", "error_type": type(e).__name__}
    
    def test_status_api(self) -> Dict[str, Any]:
        """ステータスAPIのテスト"""
        try:
            response = requests.get(f"{self.api_url}/api/factory/status", timeout=10)
            if response.status_code == 200:
                data = response.json()
                return data
            else:
                try:
                    error_data = response.json()
                except:
                    error_data = {"detail": response.text[:200]}
                return {
                    "status": "error",
                    "message": f"HTTP {response.status_code}",
                    "detail": error_data.get("detail", "Not Found"),
                    "error_type": "http_error",
                    "status_code": response.status_code
                }
        except requests.exceptions.ConnectionError as e:
            return {"status": "error", "message": f"Connection error: {str(e)}", "error_type": "connection_error"}
        except Exception as e:
            return {"status": "error", "message": f"Unknown error: {str(e)}", "error_type": type(e).__name__}
    
    def run_all_tests(self) -> Dict[str, Any]:
        """すべてのテストを実行"""
        print("=" * 60)
        print("Factory Layer 統合テスト開始")
        print("=" * 60)
        
        # テストスイート
        tests = [
            ("Dashboard API", self.test_dashboard_api),
            ("Weekly Report API", self.test_weekly_report_api),
            ("Scheduler Jobs API", self.test_scheduler_jobs_api),
            ("Package Check", self.test_package_check),
            ("Auto Version", self.test_auto_version),
            ("Status API", self.test_status_api),
        ]
        
        # 各テストを実行
        for test_name, test_func in tests:
            self.run_test(test_name, test_func)
        
        # 結果を集計
        total_tests = len(self.test_results)
        passed_tests = sum(1 for r in self.test_results if r["status"] == "passed")
        failed_tests = sum(1 for r in self.test_results if r["status"] == "failed")
        error_tests = sum(1 for r in self.test_results if r["status"] == "error")
        skipped_tests = sum(1 for r in self.test_results if r["status"] == "skipped")
        
        total_duration = time.time() - self.start_time
        
        summary = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "total_tests": total_tests,
            "passed": passed_tests,
            "failed": failed_tests,
            "errors": error_tests,
            "skipped": skipped_tests,
            "success_rate": round((passed_tests / total_tests * 100) if total_tests > 0 else 0, 2),
            "total_duration_ms": round(total_duration * 1000, 2),
            "test_results": self.test_results
        }
        
        return summary
    
    def save_results(self, summary: Dict[str, Any]) -> Path:
        """
        テスト結果を保存
        
        Parameters
        ----------
        summary : Dict[str, Any]
            テスト結果サマリー
        
        Returns
        -------
        Path
            保存されたファイルのパス
        """
        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        result_file = TEST_RESULTS_DIR / f"integration_test_{timestamp}.json"
        
        with open(result_file, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2, ensure_ascii=False)
        
        print(f"\n[Test] Results saved to: {result_file}")
        return result_file
    
    def calculate_stability_index(self, summary: Dict[str, Any]) -> float:
        """
        安定度インデックスを計算
        
        Parameters
        ----------
        summary : Dict[str, Any]
            テスト結果サマリー
        
        Returns
        -------
        float
            安定度インデックス（0.0-1.0）
        """
        total = summary["total_tests"]
        if total == 0:
            return 0.0
        
        passed = summary["passed"]
        failed = summary["failed"]
        errors = summary["errors"]
        
        # 成功は+1、失敗は-0.5、エラーは-1.0の重み付け
        score = (passed * 1.0 - failed * 0.5 - errors * 1.0) / total
        
        # 0.0-1.0の範囲に正規化
        stability = max(0.0, min(1.0, score))
        
        return round(stability, 2)
    
    def save_to_pattern_registry(self, summary: Dict[str, Any]) -> bool:
        """
        テスト結果をPattern Registryに保存
        
        Parameters
        ----------
        summary : Dict[str, Any]
            テスト結果サマリー
        
        Returns
        -------
        bool
            保存成功したかどうか
        """
        pattern_registry_path = BASE / "pattern_registry.json"
        if not pattern_registry_path.exists():
            # Pattern Registryが存在しない場合は作成
            registry = {
                "patterns": [],
                "good_patterns": [],
                "metadata": {
                    "created_at": datetime.now(timezone.utc).isoformat(),
                    "version": "1.0"
                }
            }
        else:
            try:
                with open(pattern_registry_path, "r", encoding="utf-8") as f:
                    registry = json.load(f)
                # 既存の形式（ハッシュキー形式）を新しい形式に変換
                if "patterns" not in registry:
                    # 古い形式（ハッシュキー形式）の場合
                    patterns_list = []
                    good_patterns_list = []
                    for pattern_hash, pattern_data in registry.items():
                        if isinstance(pattern_data, dict) and "pattern_hash" in pattern_data:
                            patterns_list.append(pattern_data)
                            if pattern_data.get("is_good_pattern", False):
                                good_patterns_list.append({
                                    "pattern_id": pattern_hash,
                                    "category": pattern_data.get("category", "unknown"),
                                    "timestamp": pattern_data.get("created_at", datetime.now(timezone.utc).isoformat()),
                                    "metadata": pattern_data.get("metadata", {})
                                })
                    registry = {
                        "patterns": patterns_list,
                        "good_patterns": good_patterns_list,
                        "metadata": registry.get("metadata", {
                            "created_at": datetime.now(timezone.utc).isoformat(),
                            "version": "1.0"
                        })
                    }
            except Exception as e:
                print(f"[Test] Failed to load pattern registry: {e}")
                return False
        
        # テスト結果をパターンとして追加
        test_pattern = {
            "category": "factory_integration_test",
            "timestamp": summary["timestamp"],
            "metadata": {
                "total_tests": summary["total_tests"],
                "passed": summary["passed"],
                "failed": summary["failed"],
                "errors": summary["errors"],
                "skipped": summary["skipped"],
                "success_rate": summary["success_rate"],
                "stability_index": self.calculate_stability_index(summary),
                "total_duration_ms": summary["total_duration_ms"]
            },
            "test_results": summary["test_results"]
        }
        
        registry["patterns"].append(test_pattern)
        
        # 成功率が高い場合はGoodPatternとしても追加
        if summary["success_rate"] >= 80.0:
            registry["good_patterns"].append({
                "pattern_id": f"factory_test_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}",
                "category": "factory_integration_test",
                "timestamp": summary["timestamp"],
                "metadata": test_pattern["metadata"]
            })
        
        try:
            with open(pattern_registry_path, "w", encoding="utf-8") as f:
                json.dump(registry, f, indent=2, ensure_ascii=False)
            print(f"[Test] Results saved to Pattern Registry: {pattern_registry_path}")
            return True
        except Exception as e:
            print(f"[Test] Failed to save to pattern registry: {e}")
            return False
    
    def print_summary(self, summary: Dict[str, Any]):
        """テスト結果サマリーを表示"""
        stability_index = self.calculate_stability_index(summary)
        
        print("\n" + "=" * 60)
        print("Factory Layer 統合テスト結果")
        print("=" * 60)
        print(f"総テスト数: {summary['total_tests']}")
        print(f"[PASS] 成功: {summary['passed']}")
        print(f"[FAIL] 失敗: {summary['failed']}")
        print(f"[ERROR] エラー: {summary['errors']}")
        print(f"[SKIP] スキップ: {summary['skipped']}")
        print(f"成功率: {summary['success_rate']}%")
        print(f"安定度インデックス: {stability_index}")
        print(f"総実行時間: {summary['total_duration_ms']:.2f}ms")
        print("=" * 60)
        
        # 各テストの詳細
        print("\n詳細結果:")
        for result in summary["test_results"]:
            status_icon = {
                "passed": "[PASS]",
                "failed": "[FAIL]",
                "error": "[ERROR]",
                "skipped": "[SKIP]"
            }.get(result["status"], "[?]")
            
            print(f"  {status_icon} {result['test_name']}: {result['status']} ({result['duration_ms']:.2f}ms)")


def main():
    """メイン関数"""
    # Commander APIの接続確認
    try:
        response = requests.get(f"{COMMANDER_API_URL}/health", timeout=5)
        if response.status_code != 200:
            print(f"[Error] Commander API is not responding correctly: {response.status_code}")
            sys.exit(1)
    except Exception as e:
        print(f"[Error] Cannot connect to Commander API at {COMMANDER_API_URL}")
        print(f"[Error] Make sure Commander API is running: {e}")
        sys.exit(1)
    
    # テスト実行
    tester = FactoryLayerIntegrationTest()
    summary = tester.run_all_tests()
    
        # 結果を表示
    tester.print_summary(summary)
    
    # 結果を保存
    result_file = tester.save_results(summary)
    
    # Pattern Registryに保存
    tester.save_to_pattern_registry(summary)
    
    # 終了コード
    if summary["failed"] > 0 or summary["errors"] > 0:
        print("\n[Test] [FAIL] Some tests failed or errored")
        sys.exit(1)
    else:
        print("\n[Test] [PASS] All tests passed!")
        sys.exit(0)


if __name__ == "__main__":
    main()

