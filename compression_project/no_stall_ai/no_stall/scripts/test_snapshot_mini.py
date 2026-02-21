"""
test_snapshot_mini.py
DevSnapshotMiniの動作確認スクリプト
"""
import sys
import requests
from pathlib import Path

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))


def test_snapshot_mini():
    """DevSnapshotMiniの動作確認"""
    print("=" * 60)
    print("DevSnapshotMini 動作確認")
    print("=" * 60)
    
    snapshot_url = "http://127.0.0.1:8120"
    
    # STEP 1: ヘルスチェック
    print("\n[STEP 1] ヘルスチェック...")
    try:
        response = requests.get(f"{snapshot_url}/snapshot_dev/health", timeout=2)
        if response.status_code == 200:
            print("  ✓ DevSnapshotMini is running")
            print(f"  レスポンス: {response.json()}")
        else:
            print(f"  ✗ DevSnapshotMini returned status {response.status_code}")
            return False
    except requests.exceptions.ConnectionError:
        print("  ✗ DevSnapshotMini is not running")
        print("  起動コマンド: python -m no_stall_ai.no_stall.minis.mini_snapshot_dev.app")
        return False
    except Exception as e:
        print(f"  ✗ Error: {e}")
        return False
    
    # STEP 2: スナップショット生成
    print("\n[STEP 2] スナップショット生成...")
    try:
        response = requests.post(
            f"{snapshot_url}/snapshot_dev/run",
            json={},
            timeout=30
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get("status") == "ok":
                print("  ✓ スナップショット生成成功")
                print(f"  保存先: {result.get('saved_to')}")
                summary = result.get("summary", {})
                print(f"  サマリー:")
                print(f"    - Phase: {summary.get('phase')}")
                print(f"    - Scope: {summary.get('scope')}")
                print(f"    - Elite: {summary.get('elite_count')}")
                print(f"    - Retired: {summary.get('retired_count')}")
                print(f"    - Next Step: {summary.get('next_step')}")
                
                # ファイルの存在確認
                paths = result.get("paths", {})
                json_path = BASE / paths.get("json", "")
                md_path = BASE / paths.get("markdown", "")
                
                if json_path.exists():
                    print(f"  ✓ JSONファイル存在確認: {json_path}")
                else:
                    print(f"  ✗ JSONファイルが見つかりません: {json_path}")
                
                if md_path.exists():
                    print(f"  ✓ Markdownファイル存在確認: {md_path}")
                else:
                    print(f"  ✗ Markdownファイルが見つかりません: {md_path}")
                
                return True
            else:
                print(f"  ✗ スナップショット生成失敗: {result.get('message')}")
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


def test_auto_maintainer_integration():
    """AutoMaintainerとの統合確認"""
    print("\n" + "=" * 60)
    print("AutoMaintainer統合確認")
    print("=" * 60)
    
    commander_url = "http://127.0.0.1:8200"
    
    print("\n[STEP 3] AutoMaintainer経由でスナップショット生成...")
    try:
        response = requests.post(
            f"{commander_url}/commander/auto_maintain",
            json={"max_new_minis": 1},
            timeout=60
        )
        
        if response.status_code == 200:
            result = response.json()
            if result.get("status") == "ok":
                print("  ✓ AutoMaintainer実行成功")
                
                # スナップショット情報の確認
                snapshot_saved_to = result.get("snapshot_saved_to")
                snapshot_summary = result.get("snapshot_summary", {})
                
                if snapshot_saved_to:
                    print(f"  ✓ スナップショット保存先: {snapshot_saved_to}")
                    print(f"  ✓ スナップショットサマリー:")
                    print(f"    - Phase: {snapshot_summary.get('phase')}")
                    print(f"    - Scope: {snapshot_summary.get('scope')}")
                    print(f"    - Elite: {snapshot_summary.get('elite_count')}")
                    print(f"    - Retired: {snapshot_summary.get('retired_count')}")
                    print(f"    - Next Step: {snapshot_summary.get('next_step')}")
                    return True
                else:
                    print("  ⚠ スナップショット情報がレスポンスに含まれていません")
                    print("  （AutoMaintainerの実装が完了していない可能性があります）")
                    return False
            else:
                print(f"  ✗ AutoMaintainer実行失敗: {result.get('message')}")
                return False
        else:
            print(f"  ✗ リクエスト失敗: {response.status_code}")
            print(f"  レスポンス: {response.text}")
            return False
            
    except requests.exceptions.ConnectionError:
        print("  ✗ Commander API is not running")
        print("  起動コマンド: uvicorn no_stall_ai.no_stall.commander_api:app --host 127.0.0.1 --port 8200")
        return False
    except Exception as e:
        print(f"  ✗ エラー: {e}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    # STEP 1 & 2: DevSnapshotMiniの動作確認
    success1 = test_snapshot_mini()
    
    # STEP 3: AutoMaintainer統合確認
    success2 = test_auto_maintainer_integration()
    
    # 結果サマリー
    print("\n" + "=" * 60)
    print("動作確認結果")
    print("=" * 60)
    print(f"  DevSnapshotMini: {'✓ OK' if success1 else '✗ NG'}")
    print(f"  AutoMaintainer統合: {'✓ OK' if success2 else '✗ NG'}")
    
    if success1 and success2:
        print("\n  ✅ すべての動作確認が成功しました！")
        print("  DevSnapshotMiniは正常に動作しています。")
    elif success1:
        print("\n  ⚠ DevSnapshotMiniは動作していますが、AutoMaintainer統合に問題があります。")
    else:
        print("\n  ✗ DevSnapshotMiniの動作確認に失敗しました。")
        print("  ログを確認してください。")
    
    print()










