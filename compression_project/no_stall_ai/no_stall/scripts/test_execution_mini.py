"""
test_execution_mini.py
ExecutionMiniの動作確認スクリプト
"""
import sys
import requests
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))


def test_execution_mini():
    """ExecutionMiniの動作確認"""
    print("=" * 60)
    print("ExecutionMini 動作確認")
    print("=" * 60)
    
    execution_url = "http://127.0.0.1:8130"
    
    # STEP 1: ヘルスチェック
    print("\n[STEP 1] ヘルスチェック...")
    try:
        response = requests.get(f"{execution_url}/execution/health", timeout=2)
        if response.status_code == 200:
            print("  ✓ ExecutionMini is running")
            print(f"  レスポンス: {response.json()}")
        else:
            print(f"  ✗ ExecutionMini returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("  ✗ ExecutionMini is not running")
        print("  起動コマンド: python -m no_stall_ai.no_stall.minis.mini_execution.app")
        return False
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False
    
    # STEP 2: Pythonコード実行（成功ケース）
    print("\n[STEP 2] Pythonコード実行（成功ケース）...")
    try:
        response = requests.post(
            f"{execution_url}/execution/run",
            json={
                "language": "python",
                "code": "print(1+1)"
            },
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get("success"):
                print("  ✓ Pythonコード実行成功")
                print(f"  出力: {result.get('final_result', {}).get('stdout', '').strip()}")
                print(f"  試行回数: {len(result.get('attempts', []))}")
                return True
            else:
                print(f"  ✗ Pythonコード実行失敗: {result.get('final_result', {}).get('stderr', '')}")
                return False
        else:
            print(f"  ✗ リクエスト失敗: {response.status_code}")
            print(f"  レスポンス: {response.text}")
            return False
            
    except Exception as e:
        print(f"  ✗ エラー: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # STEP 3: PowerShellコード実行（成功ケース）
    print("\n[STEP 3] PowerShellコード実行（成功ケース）...")
    try:
        response = requests.post(
            f"{execution_url}/execution/run",
            json={
                "language": "powershell",
                "code": "Write-Host \"Hello World\""
            },
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get("success"):
                print("  ✓ PowerShellコード実行成功")
                print(f"  出力: {result.get('final_result', {}).get('stdout', '').strip()}")
                print(f"  試行回数: {len(result.get('attempts', []))}")
                return True
            else:
                print(f"  ✗ PowerShellコード実行失敗: {result.get('final_result', {}).get('stderr', '')}")
                return False
        else:
            print(f"  ✗ リクエスト失敗: {response.status_code}")
            print(f"  レスポンス: {response.text}")
            return False
            
    except Exception as e:
        print(f"  ✗ エラー: {e}")
        import traceback
        traceback.print_exc()
        return False


def test_commander_integration():
    """Commander統合確認"""
    print("\n" + "=" * 60)
    print("Commander統合確認")
    print("=" * 60)
    
    commander_url = "http://127.0.0.1:8200"
    
    # STEP 4: Commander経由でPython実行
    print("\n[STEP 4] Commander経由でPython実行...")
    try:
        response = requests.post(
            f"{commander_url}/commander/test_python",
            json={
                "language": "python",
                "code": "print(2+2)"
            },
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get("success"):
                print("  ✓ Commander経由でPython実行成功")
                print(f"  出力: {result.get('final_result', {}).get('stdout', '').strip()}")
                return True
            else:
                print(f"  ✗ Commander経由でPython実行失敗")
                return False
        elif response.status_code == 404:
            print("  ✗ /commander/test_python エンドポイントが見つかりません")
            print("  Commander APIのルーター統合を確認してください")
            return False
        else:
            print(f"  ✗ リクエスト失敗: {response.status_code}")
            print(f"  レスポンス: {response.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("  ✗ Commander API is not running")
        print("  起動コマンド: python -m no_stall_ai.no_stall.commander")
        return False
    except Exception as e:
        print(f"  ✗ エラー: {e}")
        import traceback
        traceback.print_exc()
        return False
    
    # STEP 5: Commander経由でPowerShell実行
    print("\n[STEP 5] Commander経由でPowerShell実行...")
    try:
        response = requests.post(
            f"{commander_url}/commander/test_ps",
            json={
                "language": "powershell",
                "code": "Write-Host \"Test\""
            },
            timeout=10
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get("success"):
                print("  ✓ Commander経由でPowerShell実行成功")
                print(f"  出力: {result.get('final_result', {}).get('stdout', '').strip()}")
                return True
            else:
                print(f"  ✗ Commander経由でPowerShell実行失敗")
                return False
        elif response.status_code == 404:
            print("  ✗ /commander/test_ps エンドポイントが見つかりません")
            print("  Commander APIのルーター統合を確認してください")
            return False
        else:
            print(f"  ✗ リクエスト失敗: {response.status_code}")
            print(f"  レスポンス: {response.text}")
            return False
            
    except Exception as e:
        print(f"  ✗ エラー: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    # ExecutionMiniの動作確認
    success1 = test_execution_mini()
    
    # Commander統合確認
    success2 = test_commander_integration()
    
    # 結果サマリー
    print("\n" + "=" * 60)
    print("動作確認結果")
    print("=" * 60)
    print(f"  ExecutionMini: {'✓ OK' if success1 else '✗ NG'}")
    print(f"  Commander統合: {'✓ OK' if success2 else '✗ NG'}")
    
    if success1 and success2:
        print("\n  ✅ すべての動作確認が成功しました！")
        print("  ExecutionMiniは正常に動作しています。")
    elif success1:
        print("\n  ⚠ ExecutionMiniは動作していますが、Commander統合に問題があります。")
    else:
        print("\n  ✗ ExecutionMiniの動作確認に失敗しました。")
        print("  ログを確認してください。")
    
    print()










