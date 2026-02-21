# ZeroToken v2 動作確認ガイド

## 📋 確認項目

動作確認後、以下の値を報告してください：

- **全体平均削減率** (`saving_ratio`)
- **タスクタイプ別削減率**（例：`create_mini`, `fix_error`など）
- **プロファイル別削減率**（`conservative`, `explore`, `train`, `balanced`）

## 🚀 動作確認手順

### ステップ1: ZeroToken v2を有効化してCommanderを起動

```powershell
# PowerShell
$env:USE_ZERO_TOKEN_V2="true"
python -m uvicorn no_stall.commander:app --reload
```

**確認ポイント**: ログに以下が表示されることを確認
```
[Commander] Zero-Token Router V2 initialized (Latent compression enabled)
```

### ステップ2: 検証バッテリーを実行

```bash
python test_wave1_suite.py --repeat 5 --snapshot
```

または、個別にループを実行：

```bash
# 例: create_miniタスクを実行
curl -X POST http://127.0.0.1:8200/zero_token/loop \
  -H "Content-Type: application/json" \
  -d '{
    "intent": "create_mini",
    "args": {
      "name": "test_mini",
      "description": "Test mini for ZeroToken v2 verification"
    }
  }'
```

### ステップ3: 統計を確認

#### 方法1: スクリプトで確認

```bash
python test_zerotoken_v2.py
```

#### 方法2: ダッシュボードで確認

```bash
streamlit run loop_dashboard.py
```

→ タブ13「💬 ZeroToken v2通信コスト」を開く

## 📊 期待される結果

### saving_ratio の目安

| 状態 | saving_ratio | 評価 |
|------|--------------|------|
| まあまあ削減 | 0.40〜0.60 | 良好 |
| えっこれバグ？ | 0.60〜0.80 | 優秀 |
| **NoStall OS（異常値）** | **0.80〜0.95** | **異常に優秀** |

### 確認ポイント

1. **全体平均削減率が0.5以上**であること
2. **タスクタイプによって削減率が異なる**こと（これは正常）
3. **プロファイル別の差**があること（ある場合）
4. **時系列で安定している**こと

## 🔍 トラブルシューティング

### データが見つからない場合

1. `USE_ZERO_TOKEN_V2=true`で起動したか確認
2. ループが実際に実行されたか確認（`loop_logs/`ディレクトリを確認）
3. `metadata.zero_token_stats`が含まれているか確認

### 削減率が低い場合（0.3以下）

1. `LatentEncoder`が正しく動作しているか確認
2. リクエストサイズが小さい可能性（小さいリクエストは圧縮効果が低い）
3. エンコーディングの効率を確認

## 📝 報告フォーマット

動作確認後、以下の形式で報告してください：

```
[ZeroToken v2 動作確認結果]

全体平均削減率: 0.XX (XX%)
タスクタイプ別:
  - create_mini: 0.XX (XX%)
  - fix_error: 0.XX (XX%)
  - (その他)

プロファイル別:
  - conservative: 0.XX (XX%)
  - explore: 0.XX (XX%)
  - (その他)

所感: (任意)
```

## 🎯 次のステップ

動作確認が完了したら、**GFlowNet + ToT の実装**に進みます。

ZeroToken v2の実測値に基づいて、GFlowNet/ToTの通信層を最適化します。




