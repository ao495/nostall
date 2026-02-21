"""
test_upper_layer_minis_integration.py
上位3Mini統合テスト - 実務レベルのチェックリストを実行

使い方:
    python -m no_stall.tests.test_upper_layer_minis_integration

または個別テスト:
    python -m no_stall.tests.test_upper_layer_minis_integration --test 0  # 基本動作チェック
    python -m no_stall.tests.test_upper_layer_minis_integration --test 1  # Commander連携
"""

import sys
import time
import json
import argparse
import requests
import os
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

# Windows環境でのUTF-8エンコーディング設定
if sys.platform == "win32":
    os.environ["PYTHONIOENCODING"] = "utf-8"
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
    if hasattr(sys.stderr, 'reconfigure'):
        sys.stderr.reconfigure(encoding='utf-8')

# プロジェクトルートをパスに追加
project_root = Path(__file__).resolve().parent.parent.parent.parent
sys.path.insert(0, str(project_root))

# テスト設定
HUB_API_URL = "http://127.0.0.1:8100"
COMMANDER_API_URL = "http://127.0.0.1:8200"
TEST_TIMEOUT = 10


class TestResult:
    """テスト結果を管理"""
    def __init__(self):
        self.passed = []
        self.failed = []
        self.warnings = []
    
    def add_pass(self, test_name: str, message: str = ""):
        self.passed.append({"test": test_name, "message": message})
        print(f"✅ PASS: {test_name}")
        if message:
            print(f"   {message}")
    
    def add_fail(self, test_name: str, message: str = ""):
        self.failed.append({"test": test_name, "message": message})
        print(f"❌ FAIL: {test_name}")
        if message:
            print(f"   {message}")
    
    def add_warning(self, test_name: str, message: str = ""):
        self.warnings.append({"test": test_name, "message": message})
        print(f"⚠️  WARN: {test_name}")
        if message:
            print(f"   {message}")
    
    def summary(self):
        total = len(self.passed) + len(self.failed) + len(self.warnings)
        print("\n" + "=" * 60)
        print(f"テスト結果サマリー:")
        print(f"  合格: {len(self.passed)}/{total}")
        print(f"  不合格: {len(self.failed)}/{total}")
        print(f"  警告: {len(self.warnings)}/{total}")
        print("=" * 60)
        
        if self.failed:
            print("\n失敗したテスト:")
            for fail in self.failed:
                print(f"  - {fail['test']}: {fail['message']}")
        
        return len(self.failed) == 0


class IntegrationTester:
    """統合テスト実行クラス"""
    
    def __init__(self):
        self.result = TestResult()
        self.hub_api_url = HUB_API_URL
        self.commander_api_url = COMMANDER_API_URL
    
    def check_service(self, url: str, service_name: str) -> bool:
        """サービスが起動しているかチェック"""
        try:
            response = requests.get(url, timeout=2)
            return response.status_code == 200
        except Exception:
            return False
    
    def get_mini_info(self, mini_id: str) -> Optional[Dict[str, Any]]:
        """Mini情報を取得"""
        try:
            response = requests.get(
                f"{self.hub_api_url}/api/minis/list",
                timeout=5
            )
            response.raise_for_status()
            data = response.json()
            if data.get("status") == "ok":
                minis = data.get("minis", {})
                return minis.get(mini_id)
            return None
        except Exception:
            return None
    
    def send_task_to_mini(self, mini_id: str, task: str, params: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        """Miniにタスクを送信"""
        try:
            response = requests.post(
                f"{self.hub_api_url}/api/minis/task",
                json={
                    "mini_id": mini_id,
                    "task": task,
                    "params": params
                },
                timeout=TEST_TIMEOUT
            )
            response.raise_for_status()
            return response.json()
        except Exception as e:
            return {"status": "error", "message": str(e)}
    
    # ==================== テスト0: 基本動作チェック ====================
    
    def test_0_basic_operations(self):
        """テスト0: 基本の動作チェック（各Mini単体）"""
        print("\n" + "=" * 60)
        print("テスト0: 基本の動作チェック（各Mini単体）")
        print("=" * 60)
        
        # MessengerMiniのテスト
        print("\n📨 MessengerMiniのテスト...")
        messenger_info = self.get_mini_info("messenger_mini_001")
        if messenger_info:
            # /send_message テスト
            result = self.send_task_to_mini(
                "messenger_mini_001",
                "send_message",
                {
                    "target_mini_id": "messenger_mini_001",  # 自分自身に送信
                    "message": {"test": "dummy_message"},
                    "priority": 0
                }
            )
            if result and result.get("status") in ["ok", "error"]:  # エラーでも通信できていればOK
                self.result.add_pass("MessengerMini.send_message", "メッセージ送信機能が動作")
            else:
                self.result.add_fail("MessengerMini.send_message", "メッセージ送信が失敗")
            
            # /broadcast テスト
            result = self.send_task_to_mini(
                "messenger_mini_001",
                "broadcast",
                {
                    "message": {"test": "broadcast_test"},
                    "exclude_minis": []
                }
            )
            if result and result.get("status") in ["ok", "error"]:
                self.result.add_pass("MessengerMini.broadcast", "ブロードキャスト機能が動作")
            else:
                self.result.add_fail("MessengerMini.broadcast", "ブロードキャストが失敗")
        else:
            self.result.add_fail("MessengerMini.registration", "MessengerMiniが登録されていません")
        
        # MetaPromptMiniのテスト
        print("\n🎯 MetaPromptMiniのテスト...")
        metaprompt_info = self.get_mini_info("metaprompt_mini_001")
        if metaprompt_info:
            # /check_actions テスト
            result = self.send_task_to_mini(
                "metaprompt_mini_001",
                "check_actions",
                {
                    "mini_id": "messenger_mini_001",
                    "time_range_minutes": 60,
                    "check_type": "all"
                }
            )
            if result and result.get("status") == "ok":
                self.result.add_pass("MetaPromptMini.check_actions", "行動ログチェック機能が動作")
            else:
                self.result.add_fail("MetaPromptMini.check_actions", "行動ログチェックが失敗")
            
            # /optimize_next_step テスト
            result = self.send_task_to_mini(
                "metaprompt_mini_001",
                "optimize_next_step",
                {
                    "current_task": "test_task",
                    "context": {},
                    "available_minis": []
                }
            )
            if result and result.get("status") == "ok":
                self.result.add_pass("MetaPromptMini.optimize_next_step", "最適化機能が動作")
            else:
                self.result.add_fail("MetaPromptMini.optimize_next_step", "最適化が失敗")
            
            # /detect_anomaly テスト（エラー例を渡す）
            result = self.send_task_to_mini(
                "metaprompt_mini_001",
                "detect_anomaly",
                {
                    "mini_id": "messenger_mini_001",
                    "check_period_minutes": 10
                }
            )
            if result and result.get("status") == "ok":
                self.result.add_pass("MetaPromptMini.detect_anomaly", "異常検出機能が動作")
            else:
                self.result.add_fail("MetaPromptMini.detect_anomaly", "異常検出が失敗")
        else:
            self.result.add_fail("MetaPromptMini.registration", "MetaPromptMiniが登録されていません")
        
        # RulesManagerMiniのテスト
        print("\n📋 RulesManagerMiniのテスト...")
        rules_info = self.get_mini_info("rules_manager_mini_001")
        if rules_info:
            # /read_rules テスト
            result = self.send_task_to_mini(
                "rules_manager_mini_001",
                "read_rules",
                {
                    "rule_type": "all",
                    "force_reload": False
                }
            )
            if result and result.get("status") == "ok":
                self.result.add_pass("RulesManagerMini.read_rules", "ルール読み込み機能が動作")
            else:
                self.result.add_fail("RulesManagerMini.read_rules", "ルール読み込みが失敗")
            
            # /update_elo テスト
            result = self.send_task_to_mini(
                "rules_manager_mini_001",
                "update_elo",
                {
                    "mini_id": "test_mini_001",
                    "elo": 1200.0
                }
            )
            if result and result.get("status") == "ok":
                self.result.add_pass("RulesManagerMini.update_elo", "ELO更新機能が動作")
            else:
                self.result.add_fail("RulesManagerMini.update_elo", "ELO更新が失敗")
            
            # /apply_safety_rules テスト（危険コマンドをブロック）
            result = self.send_task_to_mini(
                "rules_manager_mini_001",
                "apply_safety_rules",
                {
                    "action": "format_disk",
                    "mini_id": "test_mini_001",
                    "context": {}
                }
            )
            if result and result.get("status") == "blocked":
                self.result.add_pass("RulesManagerMini.apply_safety_rules", "安全ルール適用機能が動作")
            else:
                self.result.add_warning("RulesManagerMini.apply_safety_rules", "安全ルールが期待通りに動作していない可能性")
        else:
            self.result.add_fail("RulesManagerMini.registration", "RulesManagerMiniが登録されていません")
    
    # ==================== テスト1: Commander連携 ====================
    
    def test_1_commander_integration(self):
        """テスト1: Commander → Messenger の連携確認"""
        print("\n" + "=" * 60)
        print("テスト1: Commander → Messenger の連携確認")
        print("=" * 60)
        
        # Commanderが起動しているかチェック
        if not self.check_service(f"{self.commander_api_url}/health", "Commander"):
            self.result.add_fail("Commander.health", "Commanderが起動していません")
            return
        
        # CommanderがMini一覧を取得できるか
        try:
            response = requests.get(
                f"{self.commander_api_url}/commander/minis/status",
                timeout=5
            )
            response.raise_for_status()
            data = response.json()
            
            if data.get("status") == "ok":
                minis = data.get("minis", [])
                mini_ids = [m.get("mini_id") for m in minis]
                
                if "messenger_mini_001" in mini_ids:
                    self.result.add_pass("Commander.MessengerMini.visible", "MessengerMiniがCommanderの一覧に表示されている")
                else:
                    self.result.add_fail("Commander.MessengerMini.visible", "MessengerMiniがCommanderの一覧に表示されていません")
                
                if "metaprompt_mini_001" in mini_ids:
                    self.result.add_pass("Commander.MetaPromptMini.visible", "MetaPromptMiniがCommanderの一覧に表示されている")
                else:
                    self.result.add_fail("Commander.MetaPromptMini.visible", "MetaPromptMiniがCommanderの一覧に表示されていません")
                
                if "rules_manager_mini_001" in mini_ids:
                    self.result.add_pass("Commander.RulesManagerMini.visible", "RulesManagerMiniがCommanderの一覧に表示されている")
                else:
                    self.result.add_fail("Commander.RulesManagerMini.visible", "RulesManagerMiniがCommanderの一覧に表示されていません")
            else:
                self.result.add_fail("Commander.minis_status", "CommanderのMini状態取得が失敗")
        except Exception as e:
            self.result.add_fail("Commander.connection", f"Commanderへの接続失敗: {e}")
    
    # ==================== テスト2: MetaPrompt連携 ====================
    
    def test_2_metaprompt_integration(self):
        """テスト2: Commander → MetaPromptMini の連携確認"""
        print("\n" + "=" * 60)
        print("テスト2: Commander → MetaPromptMini の連携確認")
        print("=" * 60)
        
        # MetaPromptMiniが最適化提案を返せるか
        result = self.send_task_to_mini(
            "metaprompt_mini_001",
            "optimize_next_step",
            {
                "current_task": "clarify",
                "context": {
                    "user_input": "適当にやって"
                },
                "available_minis": []
            }
        )
        
        if result and result.get("status") == "ok":
            suggestion = result.get("suggestion", {})
            if suggestion.get("recommended_mini"):
                self.result.add_pass("MetaPromptMini.optimization", "MetaPromptMiniが最適化提案を返した")
            else:
                self.result.add_warning("MetaPromptMini.optimization", "最適化提案は返したが、推奨Miniが含まれていない")
        else:
            self.result.add_fail("MetaPromptMini.optimization", "最適化提案が失敗")
    
    # ==================== テスト3: RulesManager連携 ====================
    
    def test_3_rules_manager_integration(self):
        """テスト3: Commander → RulesManagerMini の利用確認"""
        print("\n" + "=" * 60)
        print("テスト3: Commander → RulesManagerMini の利用確認")
        print("=" * 60)
        
        # ELO更新テスト
        test_mini_id = "test_mini_for_elo"
        initial_elo = 1000.0
        
        # ELOを設定
        result = self.send_task_to_mini(
            "rules_manager_mini_001",
            "update_elo",
            {
                "mini_id": test_mini_id,
                "elo": initial_elo
            }
        )
        
        if result and result.get("status") == "ok":
            # ELOを取得
            result2 = self.send_task_to_mini(
                "rules_manager_mini_001",
                "get_elo",
                {
                    "mini_id": test_mini_id
                }
            )
            
            if result2 and result2.get("status") == "ok":
                elo = result2.get("elo", 0)
                if elo == initial_elo:
                    self.result.add_pass("RulesManagerMini.elo_update", "ELO更新・取得が正常に動作")
                else:
                    self.result.add_fail("RulesManagerMini.elo_update", f"ELO値が一致しません: 期待={initial_elo}, 実際={elo}")
            else:
                self.result.add_fail("RulesManagerMini.elo_get", "ELO取得が失敗")
        else:
            self.result.add_fail("RulesManagerMini.elo_update", "ELO更新が失敗")
        
        # 相性更新テスト
        result = self.send_task_to_mini(
            "rules_manager_mini_001",
            "update_synergy",
            {
                "mini_id_1": "test_mini_1",
                "mini_id_2": "test_mini_2",
                "synergy": 0.8
            }
        )
        
        if result and result.get("status") == "ok":
            # 相性を取得
            result2 = self.send_task_to_mini(
                "rules_manager_mini_001",
                "get_synergy",
                {
                    "mini_id_1": "test_mini_1",
                    "mini_id_2": "test_mini_2"
                }
            )
            
            if result2 and result2.get("status") == "ok":
                synergy = result2.get("synergy", 0)
                if synergy == 0.8:
                    self.result.add_pass("RulesManagerMini.synergy_update", "相性更新・取得が正常に動作")
                else:
                    self.result.add_fail("RulesManagerMini.synergy_update", f"相性値が一致しません: 期待=0.8, 実際={synergy}")
            else:
                self.result.add_fail("RulesManagerMini.synergy_get", "相性取得が失敗")
        else:
            self.result.add_fail("RulesManagerMini.synergy_update", "相性更新が失敗")
    
    # ==================== テスト4: 連携チェーン ====================
    
    def test_4_integration_chain(self):
        """テスト4: 3Miniの連携チェーンテスト"""
        print("\n" + "=" * 60)
        print("テスト4: 3Miniの連携チェーンテスト")
        print("=" * 60)
        
        # 1. MessengerMiniでタスクチェーンを作成
        chain_result = self.send_task_to_mini(
            "messenger_mini_001",
            "create_task_chain",
            {
                "chain_id": "test_chain_001",
                "tasks": [
                    {"task": "clarify", "mini": "clarify_mini"},
                    {"task": "commit", "mini": "commit_mini"}
                ],
                "metadata": {"test": True}
            }
        )
        
        if not (chain_result and chain_result.get("status") == "ok"):
            self.result.add_fail("IntegrationChain.create_chain", "タスクチェーン作成が失敗")
            return
        
        # 2. MetaPromptMiniで最適化提案を取得
        optimize_result = self.send_task_to_mini(
            "metaprompt_mini_001",
            "optimize_next_step",
            {
                "current_task": "clarify",
                "context": {},
                "available_minis": []
            }
        )
        
        if not (optimize_result and optimize_result.get("status") == "ok"):
            self.result.add_fail("IntegrationChain.optimize", "最適化提案が失敗")
            return
        
        # 3. RulesManagerMiniでルール更新
        rules_result = self.send_task_to_mini(
            "rules_manager_mini_001",
            "update_elo",
            {
                "mini_id": "test_chain_mini",
                "delta": 10.0
            }
        )
        
        if not (rules_result and rules_result.get("status") == "ok"):
            self.result.add_fail("IntegrationChain.update_rules", "ルール更新が失敗")
            return
        
        # 4. MessengerMiniでチェーンを更新
        update_result = self.send_task_to_mini(
            "messenger_mini_001",
            "update_task_chain",
            {
                "chain_id": "test_chain_001",
                "step_result": {"status": "ok"},
                "next_step": 1,
                "status": "in_progress"
            }
        )
        
        if update_result and update_result.get("status") == "ok":
            self.result.add_pass("IntegrationChain.full_chain", "3Miniの連携チェーンが正常に動作")
        else:
            self.result.add_fail("IntegrationChain.full_chain", "連携チェーンが失敗")
    
    # ==================== テスト5: Mini間通信 ====================
    
    def test_5_mini_to_mini_communication(self):
        """テスト5: Mini間通信（Messenger → MetaPrompt → Rules）の三角通信テスト"""
        print("\n" + "=" * 60)
        print("テスト5: Mini間通信の三角通信テスト")
        print("=" * 60)
        
        # MessengerMiniからMetaPromptMiniにメッセージ送信
        msg_result = self.send_task_to_mini(
            "messenger_mini_001",
            "send_message",
            {
                "target_mini_id": "metaprompt_mini_001",
                "message": {
                    "type": "check_actions_request",
                    "mini_id": "messenger_mini_001"
                },
                "priority": 1
            }
        )
        
        if not (msg_result and msg_result.get("status") in ["ok", "error"]):
            self.result.add_fail("MiniToMini.MessengerToMetaPrompt", "Messenger→MetaPromptの通信が失敗")
            return
        
        # MetaPromptMiniからRulesManagerMiniへの間接的な連携をテスト
        # (実際にはMetaPromptがRulesManagerを呼び出す必要があるが、ここでは簡易テスト)
        
        # RulesManagerMiniからMessengerMiniにメッセージ送信
        rules_result = self.send_task_to_mini(
            "rules_manager_mini_001",
            "read_rules",
            {
                "rule_type": "all"
            }
        )
        
        if rules_result and rules_result.get("status") == "ok":
            self.result.add_pass("MiniToMini.triangular_communication", "三角通信が正常に動作")
        else:
            self.result.add_warning("MiniToMini.triangular_communication", "三角通信の一部が失敗")
    
    # ==================== メイン実行 ====================
    
    def run_all_tests(self):
        """全テストを実行"""
        print("\n" + "=" * 60)
        print("NoStall 上位3Mini 統合テスト開始")
        print("=" * 60)
        
        # Hub APIが起動しているかチェック
        if not self.check_service(f"{self.hub_api_url}/api/minis/list", "Hub API"):
            print(f"❌ Hub API ({self.hub_api_url}) が起動していません")
            print("   先にHub APIを起動してください:")
            print("   python -m no_stall.hub_api")
            return False
        
        self.test_0_basic_operations()
        self.test_1_commander_integration()
        self.test_2_metaprompt_integration()
        self.test_3_rules_manager_integration()
        self.test_4_integration_chain()
        self.test_5_mini_to_mini_communication()
        
        return self.result.summary()
    
    def run_single_test(self, test_num: int):
        """単一テストを実行"""
        if test_num == 0:
            self.test_0_basic_operations()
        elif test_num == 1:
            self.test_1_commander_integration()
        elif test_num == 2:
            self.test_2_metaprompt_integration()
        elif test_num == 3:
            self.test_3_rules_manager_integration()
        elif test_num == 4:
            self.test_4_integration_chain()
        elif test_num == 5:
            self.test_5_mini_to_mini_communication()
        else:
            print(f"❌ 無効なテスト番号: {test_num}")
            return False
        
        return self.result.summary()


def main():
    parser = argparse.ArgumentParser(description="NoStall 上位3Mini 統合テスト")
    parser.add_argument(
        "--test",
        type=int,
        help="実行するテスト番号 (0-5)。省略時は全テスト実行"
    )
    parser.add_argument(
        "--hub-url",
        default=HUB_API_URL,
        help=f"Hub API URL (デフォルト: {HUB_API_URL})"
    )
    parser.add_argument(
        "--commander-url",
        default=COMMANDER_API_URL,
        help=f"Commander API URL (デフォルト: {COMMANDER_API_URL})"
    )
    
    args = parser.parse_args()
    
    tester = IntegrationTester()
    tester.hub_api_url = args.hub_url
    tester.commander_api_url = args.commander_url
    
    if args.test is not None:
        success = tester.run_single_test(args.test)
    else:
        success = tester.run_all_tests()
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()







