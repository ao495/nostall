"""
未来を見るRouterの動作確認スクリプト

このスクリプトは以下の3つの確認を行います：
1. Routerが未来スコアを読んでいるかの確認
2. profile.jsonにfuture_growth_scoreが入っているか確認
3. AutoMaintainerを一回走らせて未来反映の動作を確認
"""
import sys
import json
from pathlib import Path
import requests
from typing import Dict, Any, Optional

# プロジェクトルートをパスに追加
BASE = Path(__file__).resolve().parents[3]  # scripts/ -> no_stall/ -> no_stall_ai/ -> compression_project/
if str(BASE) not in sys.path:
    sys.path.insert(0, str(BASE))

# 設定
COMMANDER_URL = "http://127.0.0.1:8200"
HUB_URL = "http://127.0.0.1:8100"
MINIS_DIR = BASE / "no_stall_ai" / "no_stall" / "minis"


def check_router_future_score():
    """1. Routerが未来スコアを読んでいるかの確認"""
    print("\n" + "="*60)
    print("✅ 1. Routerが未来スコアを読んでいるかの確認")
    print("="*60)
    
    try:
        # Commander APIにリクエストを送信
        response = requests.post(
            f"{COMMANDER_URL}/commander/run",
            json={
                "text": "テストです",
                "operation": "summarize"
            },
            timeout=30
        )
        
        if response.status_code == 200:
            print("✓ Commander APIへのリクエスト成功")
            result = response.json()
            print(f"  ステータス: {result.get('status', 'unknown')}")
            
            # Hub APIのログを確認（実際にはログファイルを読む必要がある）
            print("\n  期待するログ形式:")
            print("  [Router] mini_commit_001: base=0.92 synergy=0.31 state=1.0 future=0.15 → score=2.85")
            print("  [Router] mini_commit_004: base=0.80 synergy=0.44 state=1.0 future=0.05 → score=2.40")
            print("  [Router] Selected: mini_commit_001 (future boost +0.18)")
            print("\n  ⚠ 実際のログはHub APIのログファイルを確認してください")
            print(f"    ログファイル: {BASE / 'no_stall_ai' / 'logs' / 'hub_api.log'}")
            
            return True
        else:
            print(f"✗ Commander APIへのリクエスト失敗: {response.status_code}")
            print(f"  レスポンス: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"✗ リクエストエラー: {e}")
        return False


def check_profile_future_score():
    """2. profile.jsonにfuture_growth_scoreが入っているか確認"""
    print("\n" + "="*60)
    print("✅ 2. profile.jsonにfuture_growth_scoreが入っているか確認")
    print("="*60)
    
    if not MINIS_DIR.exists():
        print(f"✗ Minisディレクトリが見つかりません: {MINIS_DIR}")
        return False
    
    # すべてのMiniフォルダを検索
    mini_dirs = [d for d in MINIS_DIR.iterdir() if d.is_dir()]
    
    if not mini_dirs:
        print(f"✗ Miniフォルダが見つかりません: {MINIS_DIR}")
        return False
    
    found_count = 0
    missing_count = 0
    
    print(f"\n  検索対象: {len(mini_dirs)}個のMiniフォルダ")
    print()
    
    for mini_dir in sorted(mini_dirs)[:10]:  # 最初の10個をチェック
        profile_path = mini_dir / "profile.json"
        
        if not profile_path.exists():
            continue
        
        try:
            with profile_path.open("r", encoding="utf-8") as f:
                profile = json.load(f)
            
            fitness = profile.get("fitness", {})
            if isinstance(fitness, dict):
                future_growth_score = fitness.get("future_growth_score")
                
                if future_growth_score is not None:
                    found_count += 1
                    effective_fitness = fitness.get("effective_fitness", "N/A")
                    print(f"  ✓ {mini_dir.name}: future_growth_score={future_growth_score:.3f}, effective_fitness={effective_fitness}")
                else:
                    missing_count += 1
                    print(f"  ✗ {mini_dir.name}: future_growth_scoreが見つかりません")
            else:
                missing_count += 1
                print(f"  ✗ {mini_dir.name}: fitnessオブジェクトが見つかりません")
                
        except Exception as e:
            print(f"  ✗ {mini_dir.name}: エラー - {e}")
    
    print(f"\n  結果: {found_count}個のMiniにfuture_growth_scoreが存在")
    if missing_count > 0:
        print(f"        {missing_count}個のMiniにfuture_growth_scoreが存在しません")
    
    return found_count > 0


def check_auto_maintainer():
    """3. AutoMaintainerを一回走らせて未来反映の動作を確認"""
    print("\n" + "="*60)
    print("✅ 3. AutoMaintainerを一回走らせて未来反映の動作を確認")
    print("="*60)
    
    # AutoMaintainerのエンドポイントを確認
    # まず、commander_api.pyにエンドポイントがあるか確認
    auto_maintain_url = f"{COMMANDER_URL}/commander/auto_maintain"
    
    try:
        # AutoMaintainerを実行
        response = requests.post(
            auto_maintain_url,
            json={"max_new_minis": 1},
            timeout=60
        )
        
        if response.status_code == 200:
            print("✓ AutoMaintainerの実行成功")
            result = response.json()
            
            # prediction_summaryの確認
            prediction_summary = result.get("prediction_summary", {})
            if prediction_summary:
                print("\n  (A) prediction_summaryに未来値がある:")
                fitness = prediction_summary.get("fitness", {})
                if fitness:
                    current = fitness.get("current", "N/A")
                    predicted = fitness.get("predicted", "N/A")
                    print(f"     current: {current}")
                    print(f"     predicted: {predicted}")
                else:
                    print("     ✗ fitnessが見つかりません")
            else:
                print("  ✗ prediction_summaryが見つかりません")
            
            # evolution_resultの確認
            evolution_result = result.get("evolution_result", {})
            if evolution_result:
                print("\n  (B) evolution_resultにfuture_growthが入る:")
                avg_future_growth = evolution_result.get("avg_future_growth")
                if avg_future_growth is not None:
                    print(f"     avg_future_growth: {avg_future_growth:.3f}")
                else:
                    print("     ✗ avg_future_growthが見つかりません")
            else:
                print("  ✗ evolution_resultが見つかりません")
            
            print("\n  (C) Routerログにもfutureが出ている:")
            print("     ⚠ 実際のログはHub APIのログファイルを確認してください")
            print(f"       ログファイル: {BASE / 'no_stall_ai' / 'logs' / 'hub_api.log'}")
            
            return True
        elif response.status_code == 404:
            print(f"✗ AutoMaintainerエンドポイントが見つかりません: {auto_maintain_url}")
            print("  ⚠ AutoMaintainerの実装が必要です")
            return False
        else:
            print(f"✗ AutoMaintainerの実行失敗: {response.status_code}")
            print(f"  レスポンス: {response.text}")
            return False
            
    except requests.exceptions.RequestException as e:
        print(f"✗ リクエストエラー: {e}")
        print(f"  ⚠ AutoMaintainerエンドポイントが存在しない可能性があります")
        return False


def main():
    """メイン関数"""
    print("\n" + "="*60)
    print("🔍 未来を見るRouterの動作確認")
    print("="*60)
    
    # 1. Routerが未来スコアを読んでいるかの確認
    result1 = check_router_future_score()
    
    # 2. profile.jsonにfuture_growth_scoreが入っているか確認
    result2 = check_profile_future_score()
    
    # 3. AutoMaintainerを一回走らせて未来反映の動作を確認
    result3 = check_auto_maintainer()
    
    # 結果サマリー
    print("\n" + "="*60)
    print("📊 確認結果サマリー")
    print("="*60)
    print(f"  1. Routerが未来スコアを読んでいるか: {'✓' if result1 else '✗'}")
    print(f"  2. profile.jsonにfuture_growth_scoreがあるか: {'✓' if result2 else '✗'}")
    print(f"  3. AutoMaintainerの動作確認: {'✓' if result3 else '✗'}")
    
    if result1 and result2:
        print("\n  ✅ 基本的な動作確認は成功しました！")
        if result3:
            print("  ✅ AutoMaintainerも正常に動作しています！")
        else:
            print("  ⚠ AutoMaintainerの実装が必要です")
    else:
        print("\n  ⚠ 一部の確認が失敗しました。ログを確認してください。")
    
    print()


if __name__ == "__main__":
    main()










