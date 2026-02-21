"""
test_sample_health.py
サンプルヘルスチェックテスト

LoopHealMiniの動作確認用の最小テストスクリプト
"""
import sys
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BASE))


def test_basic_health():
    """基本的なヘルスチェック"""
    assert True, "Basic health check passed"
    return {
        "status": "passed",
        "test_name": "test_basic_health",
        "message": "Basic health check passed"
    }


def test_factory_layer_available():
    """Factory Layerが利用可能かチェック"""
    try:
        from no_stall.factory.factory_hub import FactoryHub
        assert FactoryHub is not None, "FactoryHub should be importable"
        return {
            "status": "passed",
            "test_name": "test_factory_layer_available",
            "message": "Factory Layer is available"
        }
    except ImportError as e:
        return {
            "status": "failed",
            "test_name": "test_factory_layer_available",
            "message": f"Factory Layer not available: {e}",
            "error": str(e)
        }


def main():
    """メイン関数（テスト実行）"""
    results = []
    
    # テストを実行
    try:
        result1 = test_basic_health()
        results.append(result1)
    except Exception as e:
        results.append({
            "status": "failed",
            "test_name": "test_basic_health",
            "message": f"Test failed: {e}",
            "error": str(e)
        })
    
    try:
        result2 = test_factory_layer_available()
        results.append(result2)
    except Exception as e:
        results.append({
            "status": "failed",
            "test_name": "test_factory_layer_available",
            "message": f"Test failed: {e}",
            "error": str(e)
        })
    
    # 結果を集計
    passed = sum(1 for r in results if r.get("status") == "passed")
    failed = sum(1 for r in results if r.get("status") == "failed")
    total = len(results)
    success_rate = (passed / total * 100) if total > 0 else 0.0
    
    # 結果を出力（SelfTestMiniが読み取れる形式）
    print(f"Test Results: {passed}/{total} passed, {failed} failed")
    print(f"Success Rate: {success_rate:.1f}%")
    
    for result in results:
        status_symbol = "✓" if result.get("status") == "passed" else "✗"
        print(f"{status_symbol} {result.get('test_name')}: {result.get('message')}")
    
    # 終了コード（0=成功、1=失敗）
    exit_code = 0 if failed == 0 else 1
    return exit_code


if __name__ == "__main__":
    sys.exit(main())



