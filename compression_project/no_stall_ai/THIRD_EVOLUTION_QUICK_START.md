# NoStall OS 第三形態 クイックスタートガイド

## 🚀 第三形態フルONで起動

### ステップ1: Commander起動

**PowerShell で実行:**

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai

# 環境変数を設定
$env:USE_ZERO_TOKEN_V2="true"
$env:USE_GFLOWNET="true"
$env:GFLOWNET_POLICY="adaptive"
$env:GFLOWNET_BRANCHES="5"
$env:GFLOWNET_TEMPERATURE="1.2"

# Commander起動
python -m uvicorn no_stall.commander:app --reload
```

**または、スクリプトを使用:**

```powershell
.\START_THIRD_EVOLUTION.ps1
```

### ステップ2: 経験データを蓄積（別のPowerShellターミナルで）

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai

# 環境変数を設定
$env:USE_ZERO_TOKEN_V2="true"
$env:USE_GFLOWNET="true"
$env:GFLOWNET_POLICY="adaptive"

# 経験データを蓄積
python test_wave1_suite.py --repeat 5 --snapshot
```

**または、スクリプトを使用:**

```powershell
.\RUN_THIRD_EVOLUTION_TESTS.ps1
```

### ステップ3: レポート生成

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai

# 自動検証レイヤーでレポート生成
python run_system_check.py
```

**または、スクリプトを使用:**

```powershell
.\GENERATE_THIRD_EVOLUTION_REPORT.ps1
```

### ステップ4: レポート確認

最新のレポートは以下に保存されます:

```
verification_reports/verification_report_YYYYMMDD_HHMMSS.md
```

**確認すべきセクション:**

- **GFlowNet探索回数**
- **探索成功率**
- **平均ブランチ数/探索**
- **平均ブランチスコア**
- **ZeroToken削減率（v2）**
- **Self-Correct成功率**
- **Pattern報酬まわりの統計**

## 📊 ダッシュボードで確認（任意）

```powershell
cd C:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai

streamlit run loop_dashboard.py
```

**注目ポイント:**

- **第1波総合ビュー** → 第1波チューニング＋Self-Correctの効き具合
- **OS Evolution Compare** → 第1波 vs 第3形態の進化差分
- **ZeroToken v2通信コストタブ** → 削減率がどこまで伸びてるか
- **GFlowNet関連統計** → ブランチ数、探索成功率、Policy分布

## 🔧 環境変数の説明

### USE_ZERO_TOKEN_V2
- `"true"`: ZeroToken v2を有効化（通信コスト削減）
- `"false"`: 無効化（デフォルト）

### USE_GFLOWNET
- `"true"`: GFlowNet Explorerを有効化（探索最適化）
- `"false"`: 無効化（デフォルト）

### GFLOWNET_POLICY
- `"adaptive"`: 自己調整型（推奨）
- `"divergent"`: 探索寄り（多様性重視）
- `"convergent"`: 収束寄り（安定性重視）

### GFLOWNET_BRANCHES
- 探索ブランチ数（デフォルト: 3）
- 多いほど探索範囲が広いが時間がかかる

### GFLOWNET_TEMPERATURE
- サンプリング温度（デフォルト: 1.0）
- 高いほど多様性が増す

## 📝 レポートの共有

レポートが生成されたら、以下のセクションを共有してください:

1. **GFlowNet探索回数**
2. **探索成功率**
3. **平均ブランチ数/探索**
4. **平均ブランチスコア**
5. **ZeroToken削減率（v2）**
6. **Self-Correct成功率**

これらを共有していただければ、第三形態の実力分析とチューニング提案を行います。




