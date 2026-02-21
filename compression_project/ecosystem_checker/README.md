# 🚀 NoStall Ecosystem Auto-Checker

NoStallエコシステムの全サービスを自動起動し、健康状態をチェックするツールです。

## 📁 構成

```
ecosystem_checker/
├── run_full_check.py          # メインスクリプト（これを実行）
├── modules/
│   ├── auto_launch.py         # サービス自動起動
│   ├── port_check.py          # ポート確認 & 起動待ち
│   ├── api_check.py           # API動作テスト
│   ├── health_score.py        # 健康スコア算出
│   └── reporter.py            # レポート生成（Markdown & JSON）
└── reports/
    ├── health_report.md       # Markdownレポート（自動生成）
    └── health_report.json     # JSONレポート（自動生成）
```

## 🚀 使い方

### 基本的な使い方

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project
python ecosystem_checker/run_full_check.py
```

### 実行される処理

1. **サービス自動起動**
   - Hub (port 8100)
   - Commander (port 8200)
   - Clarify Mini (port 8101)
   - ProjectMap Mini (port 8302)

2. **ポート待機**
   - 各サービスが起動するまで最大30秒待機

3. **APIテスト**
   - `/health`エンドポイントの確認
   - `/commander/run`の動作確認

4. **スコア計算**
   - テスト結果から健康スコア（0-100）を算出

5. **レポート生成**
   - Markdown形式のレポート
   - JSON形式のレポート

## 📊 レポート例

### Markdownレポート (`reports/health_report.md`)

```markdown
# 🩺 NoStall Ecosystem Health Report

**Generated:** 2025-11-17 18:45:00

## Health Score: 🟢 **100/100**

---

## Test Results

### ✅ hub_health
- **Status Code:** `200`
- **Response Time:** `0.05s`

### ✅ commander_health
- **Status Code:** `200`
- **Response Time:** `0.08s`

...
```

### JSONレポート (`reports/health_report.json`)

```json
{
  "timestamp": "2025-11-17 18:45:00",
  "score": 100,
  "summary": {
    "total": 5,
    "passed": 5,
    "failed": 0
  },
  "results": {
    "hub_health": {
      "status": 200,
      "elapsed": 0.05,
      ...
    }
  }
}
```

## 🔧 カスタマイズ

### チェック対象サービスの追加

`run_full_check.py`の`REQUIRED_PORTS`に追加：

```python
REQUIRED_PORTS = {
    "hub": 8100,
    "commander": 8200,
    "clarify": 8101,
    "projectmap": 8302,
    "ecosystem_report": 8303,  # 追加
}
```

### APIテストの追加

`modules/api_check.py`の`run_api_tests()`関数に追加：

```python
tests = {
    ...
    "ecosystem_report": {
        "method": "GET",
        "url": "http://127.0.0.1:8303/report",
        "body": None
    },
}
```

## 📈 次のステップ

- **自動復旧機能**: 失敗したサービスを自動再起動
- **TUIダッシュボード**: リアルタイムで状態を可視化
- **トレンド分析**: 過去のレポートを比較して傾向を分析
- **アラート機能**: スコアが閾値を下回った場合に通知

## 🐛 トラブルシューティング

### サービスが起動しない

- PowerShellスクリプトのパスを確認
- ポートが既に使用されていないか確認
- ログファイルを確認（`no_stall_ai/no_stall/logs/`）

### タイムアウトエラー

- `port_check.py`の`timeout`値を増やす
- サービスが正常に起動しているか確認













