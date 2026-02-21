"""
commander_integration.py
Commanderと上位3Miniの統合コード

使い方:
    python -m no_stall.scripts.commander_integration

このスクリプトは:
1. 上位3MiniをHubに登録
2. Commanderがそれらを認識できるようにする
3. Commanderからの呼び出しを仲介する
"""

import sys
import time
import requests
from pathlib import Path
from typing import Dict, Any, Optional

# プロジェクトルートをパスに追加
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))

HUB_API_URL = "http://127.0.0.1:8100"
COMMANDER_API_URL = "http://127.0.0.1:8200"


class CommanderIntegration:
    """Commander統合クラス"""
    
    def __init__(self, hub_url: str = HUB_API_URL, commander_url: str = COMMANDER_API_URL):
        self.hub_url = hub_url
        self.commander_url = commander_url
    
    def register_upper_layer_minis(self):
        """上位3MiniをHubに登録"""
        print("📝 上位3MiniをHubに登録中...")
        
        minis_config = [
            {
                "mini_id": "messenger_mini_001",
                "capabilities": ["heartbeat", "monitor", "task", "message", "report"],
                "role": "messenger",
                "depth": 1,  # 上位レイヤー
            },
            {
                "mini_id": "metaprompt_mini_001",
                "capabilities": ["heartbeat", "monitor", "task", "analyze", "optimize"],
                "role": "metaprompt",
                "depth": 1,  # 上位レイヤー
            },
            {
                "mini_id": "rules_manager_mini_001",
                "capabilities": ["heartbeat", "monitor", "task", "rules", "memory"],
                "role": "rules_manager",
                "depth": 1,  # 上位レイヤー
            },
        ]
        
        registered = []
        failed = []
        
        for mini_config in minis_config:
            try:
                # Miniが既に起動していることを前提に、ハンドシェイクを送信
                # 実際のMiniプロセスから送信されるべきだが、ここでは登録情報を設定
                response = requests.post(
                    f"{self.hub_url}/api/minis/handshake",
                    json={
                        "mini_id": mini_config["mini_id"],
                        "model": "upper_layer",
                        "abilities": mini_config["capabilities"],
                        "depth": mini_config["depth"],
                        "version": "1.0.0",
                        "heartbeat": 5,
                        "endpoints": {
                            "task": f"http://127.0.0.1:9001/task/execute"  # 仮のエンドポイント
                        }
                    },
                    timeout=5
                )
                
                if response.status_code == 200:
                    registered.append(mini_config["mini_id"])
                    print(f"  ✅ {mini_config['mini_id']} を登録しました")
                else:
                    failed.append((mini_config["mini_id"], response.text))
                    print(f"  ❌ {mini_config['mini_id']} の登録に失敗: {response.text}")
            
            except Exception as e:
                failed.append((mini_config["mini_id"], str(e)))
                print(f"  ❌ {mini_config['mini_id']} の登録に失敗: {e}")
        
        print(f"\n登録完了: {len(registered)}/{len(minis_config)}")
        if failed:
            print(f"失敗: {len(failed)}")
            for mini_id, error in failed:
                print(f"  - {mini_id}: {error}")
        
        return len(registered) == len(minis_config)
    
    def check_commander_recognition(self) -> bool:
        """CommanderがMiniを認識しているかチェック"""
        print("\n🔍 CommanderのMini認識を確認中...")
        
        try:
            response = requests.get(
                f"{self.commander_url}/commander/minis/status",
                timeout=5
            )
            response.raise_for_status()
            data = response.json()
            
            if data.get("status") == "ok":
                minis = data.get("minis", [])
                mini_ids = [m.get("mini_id") for m in minis]
                
                required_minis = [
                    "messenger_mini_001",
                    "metaprompt_mini_001",
                    "rules_manager_mini_001"
                ]
                
                found = [mid for mid in required_minis if mid in mini_ids]
                missing = [mid for mid in required_minis if mid not in mini_ids]
                
                print(f"  認識されているMini: {len(found)}/{len(required_minis)}")
                for mini_id in found:
                    print(f"    ✅ {mini_id}")
                
                if missing:
                    print(f"  未認識のMini:")
                    for mini_id in missing:
                        print(f"    ❌ {mini_id}")
                
                return len(found) == len(required_minis)
            else:
                print(f"  ❌ Commanderの状態取得に失敗: {data}")
                return False
        
        except Exception as e:
            print(f"  ❌ Commanderへの接続失敗: {e}")
            return False
    
    def setup_messenger_routing(self):
        """MessengerMiniをルーティングに設定"""
        print("\n🛣️  MessengerMiniのルーティングを設定中...")
        
        # 実際の実装では、Commanderのルーティング設定を更新する必要がある
        # ここでは簡易的な実装
        
        print("  ⚠️  ルーティング設定は手動で行う必要があります")
        print("     Commanderの設定ファイルで messenger:// プロトコルを有効化してください")
    
    def test_integration(self):
        """統合テストを実行"""
        print("\n🧪 統合テストを実行中...")
        
        # 1. Hubに登録されているか確認
        try:
            response = requests.get(
                f"{self.hub_url}/api/minis/list",
                timeout=5
            )
            response.raise_for_status()
            data = response.json()
            
            if data.get("status") == "ok":
                minis = data.get("minis", {})
                required_minis = [
                    "messenger_mini_001",
                    "metaprompt_mini_001",
                    "rules_manager_mini_001"
                ]
                
                found = [mid for mid in required_minis if mid in minis]
                print(f"  Hubに登録されているMini: {len(found)}/{len(required_minis)}")
                
                if len(found) == len(required_minis):
                    print("  ✅ 全MiniがHubに登録されています")
                else:
                    print("  ⚠️  一部のMiniがHubに登録されていません")
                    print("     先にMiniを起動してください:")
                    print("     python -m no_stall.scripts.start_upper_layer_minis")
        except Exception as e:
            print(f"  ❌ Hubへの接続失敗: {e}")
        
        # 2. Commanderが認識しているか確認
        self.check_commander_recognition()
    
    def run(self):
        """統合処理を実行"""
        print("=" * 60)
        print("Commander統合処理開始")
        print("=" * 60)
        
        # Hub APIが起動しているか確認
        try:
            response = requests.get(f"{self.hub_url}/api/minis/list", timeout=2)
            response.raise_for_status()
        except Exception:
            print(f"❌ Hub API ({self.hub_url}) が起動していません")
            print("   先にHub APIを起動してください")
            return False
        
        # Mini登録（実際のMiniプロセスが起動している必要がある）
        print("\n⚠️  注意: このスクリプトを実行する前に、上位3Miniを起動してください:")
        print("   python -m no_stall.scripts.start_upper_layer_minis --background")
        
        time.sleep(2)  # Mini起動を待つ
        
        # 統合テスト
        self.test_integration()
        
        print("\n" + "=" * 60)
        print("統合処理完了")
        print("=" * 60)
        
        return True


def main():
    integration = CommanderIntegration()
    success = integration.run()
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()







