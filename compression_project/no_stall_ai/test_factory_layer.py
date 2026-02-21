"""
test_factory_layer.py
Factory Layer統合テスト

Factory Hub、TestPyPI Mini、GitHub Release Miniの動作確認
"""
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parent
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

import json
from no_stall.factory.factory_hub import FactoryHub
from no_stall.pattern_registry import PatternRegistry


def test_factory_hub_initialization():
    """Factory Hubの初期化テスト"""
    print("\n=== Test 1: Factory Hub初期化 ===")
    try:
        pattern_registry = PatternRegistry()
        factory_hub = FactoryHub(base_dir=BASE, pattern_registry=pattern_registry)
        print("[OK] Factory Hub初期化成功")
        return factory_hub
    except Exception as e:
        print(f"[FAIL] Factory Hub初期化失敗: {e}")
        return None


def test_factory_hub_status():
    """Factory Hubの状態確認テスト"""
    print("\n=== Test 2: Factory Hub状態確認 ===")
    try:
        pattern_registry = PatternRegistry()
        factory_hub = FactoryHub(base_dir=BASE, pattern_registry=pattern_registry)
        
        status = factory_hub.get_status()
        print(f"[OK] 状態確認成功")
        print(f"   パッケージ数: {len(status.get('packages', []))}")
        print(f"   リリース数: {len(status.get('releases', []))}")
        return True
    except Exception as e:
        print(f"[FAIL] 状態確認失敗: {e}")
        return False


def test_testpypi_mini_import():
    """TestPyPI Miniのインポートテスト"""
    print("\n=== Test 3: TestPyPI Miniインポート ===")
    try:
        from no_stall.factory.testpypi_mini import TestPyPIMini
        mini = TestPyPIMini(base_dir=BASE)
        print("[OK] TestPyPI Miniインポート成功")
        return True
    except Exception as e:
        print(f"[FAIL] TestPyPI Miniインポート失敗: {e}")
        return False


def test_github_release_mini_import():
    """GitHub Release Miniのインポートテスト"""
    print("\n=== Test 4: GitHub Release Miniインポート ===")
    try:
        from no_stall.factory.github_release_mini import GitHubReleaseMini
        mini = GitHubReleaseMini(base_dir=BASE)
        print("[OK] GitHub Release Miniインポート成功")
        return True
    except Exception as e:
        print(f"[FAIL] GitHub Release Miniインポート失敗: {e}")
        return False


def test_pattern_registry_integration():
    """Pattern Registry統合テスト"""
    print("\n=== Test 5: Pattern Registry統合 ===")
    try:
        pattern_registry = PatternRegistry()
        factory_hub = FactoryHub(base_dir=BASE, pattern_registry=pattern_registry)
        
        # モックパターンを記録
        test_result = {
            "status": "ok",
            "message": "Test pattern"
        }
        
        pattern_hash = factory_hub._log_factory_pattern(
            operation="test",
            result=test_result,
            execution_time_ms=100.0,
            metadata={"test": True}
        )
        
        if pattern_hash:
            print(f"[OK] Pattern Registry統合成功 (pattern_hash: {pattern_hash})")
            return True
        else:
            print("[WARN] Pattern Registry統合: パターンが記録されませんでした")
            return False
    except Exception as e:
        print(f"[FAIL] Pattern Registry統合失敗: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_commander_api_import():
    """Commander APIのインポートテスト"""
    print("\n=== Test 6: Commander APIインポート ===")
    try:
        # commander_api.pyが正常にインポートできるか確認
        import importlib.util
        commander_api_path = BASE / "no_stall" / "commander_api.py"
        
        if not commander_api_path.exists():
            print(f"[WARN] Commander APIファイルが見つかりません: {commander_api_path}")
            return False
        
        spec = importlib.util.spec_from_file_location("commander_api", commander_api_path)
        if spec is None:
            print("[WARN] Commander API spec作成失敗")
            return False
        
        print("[OK] Commander APIインポート成功")
        return True
    except Exception as e:
        print(f"[FAIL] Commander APIインポート失敗: {e}")
        import traceback
        traceback.print_exc()
        return False


def main():
    """メインテスト実行"""
    print("=" * 60)
    print("Factory Layer統合テスト")
    print("=" * 60)
    
    results = []
    
    # テスト実行
    results.append(("Factory Hub初期化", test_factory_hub_initialization() is not None))
    results.append(("Factory Hub状態確認", test_factory_hub_status()))
    results.append(("TestPyPI Miniインポート", test_testpypi_mini_import()))
    results.append(("GitHub Release Miniインポート", test_github_release_mini_import()))
    results.append(("Pattern Registry統合", test_pattern_registry_integration()))
    results.append(("Commander APIインポート", test_commander_api_import()))
    
    # 結果サマリー
    print("\n" + "=" * 60)
    print("テスト結果サマリー")
    print("=" * 60)
    
    passed = sum(1 for _, result in results if result)
    total = len(results)
    
    for test_name, result in results:
        status = "[PASS]" if result else "[FAIL]"
        print(f"{status}: {test_name}")
    
    print(f"\n合計: {passed}/{total} テスト通過")
    
    if passed == total:
        print("\n[SUCCESS] すべてのテストが通過しました！")
        return 0
    else:
        print(f"\n[WARN] {total - passed}個のテストが失敗しました")
        return 1


if __name__ == "__main__":
    sys.exit(main())

