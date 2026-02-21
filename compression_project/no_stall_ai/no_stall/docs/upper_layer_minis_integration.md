# NoStall 上位3Mini 統合ガイド

## 📋 概要

このドキュメントは、NoStallネットワークに上位レイヤーMini（Messenger、MetaPrompt、RulesManager）を統合するための実務レベルのガイドです。

## 🚀 クイックスタート

### 1. 前提条件

- Hub APIが起動している（`http://127.0.0.1:8100`）
- Commanderが起動している（`http://127.0.0.1:8200`、オプション）
- Python 3.8以上

### 2. 上位3Miniの起動

```bash
# 全Miniをバックグラウンドで起動
python -m no_stall.scripts.start_upper_layer_minis --background

# または個別に起動
python -m no_stall.scripts.start_upper_layer_minis --mini messenger
python -m no_stall.scripts.start_upper_layer_minis --mini metaprompt
python -m no_stall.scripts.start_upper_layer_minis --mini rules
```

### 3. Commander統合

```bash
# Commanderとの統合を設定
python -m no_stall.scripts.commander_integration
```

### 4. 統合テストの実行

```bash
# 全テストを実行
python -m no_stall.tests.test_upper_layer_minis_integration

# 個別テストを実行
python -m no_stall.tests.test_upper_layer_minis_integration --test 0  # 基本動作チェック
python -m no_stall.tests.test_upper_layer_minis_integration --test 1  # Commander連携
python -m no_stall.tests.test_upper_layer_minis_integration --test 2  # MetaPrompt連携
python -m no_stall.tests.test_upper_layer_minis_integration --test 3  # RulesManager連携
python -m no_stall.tests.test_upper_layer_minis_integration --test 4  # 連携チェーン
python -m no_stall.tests.test_upper_layer_minis_integration --test 5  # Mini間通信
```

### 5. デモタスクの生成

```bash
# デモタスクを生成
python -m no_stall.scripts.generate_demo_tasks
```

## 📝 チェックリスト

### ✅ 0. 基本の動作チェック（各Mini単体）

**目的**: まず"単独で起動してるか"の確認

#### MessengerMini
- [ ] `/send_message` が正常に動作する
- [ ] `/broadcast` が正常に動作する
- [ ] `/get_message_queue` がメッセージを返す

#### MetaPromptMini
- [ ] `/check_actions` が解析結果を返す
- [ ] `/optimize_next_step` が最適化提案を返す
- [ ] `/detect_anomaly` が異常を検出する

#### RulesManagerMini
- [ ] `/read_rules` がルールを返す
- [ ] `/update_elo` がELOを更新する
- [ ] `/apply_safety_rules` が危険コマンドをブロックする

### ✅ 1. Commander → Messenger の連携確認

**目的**: CommanderがMessengerを"仲介役"として扱えるか

- [ ] MessengerMiniがCommanderの"呼び出し可能Mini一覧"に入っている
- [ ] Commanderログに `[Messenger] forwarding message` が表示される

### ✅ 2. Commander → MetaPromptMini の連携確認

**目的**: エージェント行動の"監督"層が有効化されているか

- [ ] Commanderログに `[MetaPrompt] Optimized next step` が表示される
- [ ] Clarify/Commitの挙動が最適化されている

### ✅ 3. Commander → RulesManagerMini の利用確認

**目的**: "記憶・ルール更新"が正常稼働するか

- [ ] `config/nostall_rules.json` の `mini_elo` に値が増えている
- [ ] `config/mini_synergy_map.json` に相性が記録される
- [ ] Commanderログに `[RulesManager] synergy updated` が表示される

### ✅ 4. 3Miniの"連携チェーン"テスト

**目的**: 3体が"同じタスクで連続して動作する"か確認

- [ ] 3つのMiniのログ順が「層構造」になっている
- [ ] MetaPromptが"次の一手"でClarify/Helperを提案する
- [ ] RulesManagerが3体のルール更新を実施
- [ ] 最終結果が整った形でCommanderから返る
- [ ] 暴走・停止・ループが発生しない

### ✅ 5. Mini間通信（Messenger → MetaPrompt → Rules）の三角通信テスト

**目的**: 上位レイヤーMini同士の直接通信が安定か

- [ ] 3Miniのログで同じUID/タスクIDが流れている
- [ ] どこか1つがスキップされていない
- [ ] タスクIDがCommanderログまで通る

## 🔧 トラブルシューティング

### Miniが起動しない

1. Hub APIが起動しているか確認:
   ```bash
   curl http://127.0.0.1:8100/api/minis/list
   ```

2. ポートが競合していないか確認:
   - MessengerMini: 9001
   - MetaPromptMini: 9002
   - RulesManagerMini: 9003

### CommanderがMiniを認識しない

1. MiniがHubに登録されているか確認:
   ```bash
   curl http://127.0.0.1:8100/api/minis/list | jq '.minis | keys'
   ```

2. Commander統合スクリプトを実行:
   ```bash
   python -m no_stall.scripts.commander_integration
   ```

### テストが失敗する

1. 各サービスが起動しているか確認:
   - Hub API: `http://127.0.0.1:8100`
   - Commander: `http://127.0.0.1:8200`（オプション）

2. ログを確認:
   - MessengerMini: `no_stall/mini_logs/messenger_mini_001.log`
   - MetaPromptMini: `no_stall/mini_logs/metaprompt_mini_001.log`
   - RulesManagerMini: `no_stall/mini_logs/rules_manager_mini_001.log`

## 📚 APIリファレンス

### MessengerMini

#### `send_message`
```python
{
    "task": "send_message",
    "params": {
        "target_mini_id": "target_mini_001",
        "message": {"type": "test", "data": "hello"},
        "priority": 0
    }
}
```

#### `broadcast`
```python
{
    "task": "broadcast",
    "params": {
        "message": {"type": "announcement", "data": "test"},
        "exclude_minis": [],
        "filter_by_role": "general_mini"
    }
}
```

### MetaPromptMini

#### `optimize_next_step`
```python
{
    "task": "optimize_next_step",
    "params": {
        "current_task": "clarify",
        "context": {"user_input": "適当にやって"},
        "available_minis": []
    }
}
```

#### `detect_anomaly`
```python
{
    "task": "detect_anomaly",
    "params": {
        "mini_id": "target_mini_001",
        "check_period_minutes": 10
    }
}
```

### RulesManagerMini

#### `update_elo`
```python
{
    "task": "update_elo",
    "params": {
        "mini_id": "target_mini_001",
        "delta": 10.0  # または "elo": 1200.0
    }
}
```

#### `update_synergy`
```python
{
    "task": "update_synergy",
    "params": {
        "mini_id_1": "mini_001",
        "mini_id_2": "mini_002",
        "synergy": 0.8
    }
}
```

## 🎯 次のステップ

統合テストが全て合格したら、以下のMiniの実装に進むことができます:

1. **タスク分配Mini** - タスクの最適配分
2. **チェックサムMini** - 出力の整合性チェック
3. **安全Mini** - セキュリティチェック
4. **ヒントMini** - 改善提案
5. **モニターMini** - リソース監視
6. **自己修復Mini** - 自動修復
7. **プロファイルMini** - 学習・最適化

## 📞 サポート

問題が発生した場合は、以下を確認してください:

1. ログファイル（`no_stall/mini_logs/`）
2. Hub APIの状態（`http://127.0.0.1:8100/api/minis/health`）
3. Commanderの状態（`http://127.0.0.1:8200/health`）







