# NoStall OS 自動検証システム

## 🎯 概要

NoStall OSが自分自身を検証し、レポートを生成する「テスターAIレイヤー」です。

**人間がやること**: ボタンを1回押すだけ（またはコマンド1行）

**NoStallがやること**: テスト実行、統計収集、レポート生成、異常検知、自動リトライ、など全て

## 🚀 使い方

### 方法1: コマンドライン

```bash
python run_system_check.py
```

オプション:
- `--format json`: JSON形式でレポートを生成
- `--output custom_report.md`: カスタムファイル名で保存
- `--commander-url http://...`: Commander URLを指定
- `--no-stats`: 統計収集をスキップ

### 方法2: ダッシュボード（GUI）

```bash
streamlit run loop_dashboard.py
```

→ サイドバーの「🚀 自動検証開始」ボタンをクリック

## 📊 レポート内容

自動生成されるレポートには以下が含まれます:

### テスト結果サマリー
- 総ループ数
- 成功率
- 失敗数
- 平均実行時間

### システム統計
- ループ成功率
- ZeroToken削減率
- Self-Correct成功率
- ReAct Planner平均ステップ数
- 総パターン数 / Good Pattern数
- Top 5 Miniランキング

### 変化
- 成功率の変化
- パターン数の増加

## 📁 レポート保存先

デフォルト: `verification_reports/verification_report_YYYYMMDD_HHMMSS.md`

## 🔧 カスタマイズ

### テストケースを追加

`no_stall/tester_mini.py`の`get_test_cases()`メソッドを編集:

```python
def get_test_cases(self) -> List[Dict[str, Any]]:
    return [
        {
            "name": "your_test_name",
            "intent": "your_intent",
            "args": {...},
            "expected_status": "done",
        },
        # ...
    ]
```

### 統計収集を拡張

`no_stall/verification_runner.py`の`collect_statistics()`メソッドを編集

### レポートフォーマットを変更

`no_stall/report_mini.py`の`_generate_markdown_report()`メソッドを編集

## 🎮 完全自動運用の流れ

1. **TesterMini** が Commander にテスト要求を投げる
2. **Commander** が必要な Mini を選び、ループ実行
3. **ZeroToken v2** で通信（圧縮）
4. **HSA** に記録
5. **VerificationRunner** が統計を収集
6. **ReportMini** がレポート化
7. **ダッシュボード** に反映
8. **師匠には1枚の結果** が返ってくるだけ

## 🔍 トラブルシューティング

### Commanderに接続できない

- Commanderが起動しているか確認: `http://127.0.0.1:8200`
- `--commander-url` オプションでURLを指定

### テストが失敗する

- Miniが起動しているか確認
- ログを確認: `verification_reports/` ディレクトリ

### レポートが生成されない

- 権限を確認（書き込み可能か）
- ディスク容量を確認

## 📝 次のステップ

動作確認が完了したら、**GFlowNet + ToT の実装**に進みます。

ZeroToken v2の実測値に基づいて、GFlowNet/ToTの通信層を最適化します。




