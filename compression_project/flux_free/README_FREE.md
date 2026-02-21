# Flux Free Edition

軽量版Flux CLI。  
Pro版との違い：
- PDCA / NoStall / Stripe 機能なし  
- トークン上限 2000 / ファイル1件まで  
- ログ出力のみ対応 (`reports_free/summary_free.csv`)

# 🚀 Flux Free Edition

AI／テキスト圧縮CLIツール「Flux」の軽量無料版です。  
Pro版の一部機能を除き、ローカルでシンプルに圧縮・分析が可能です。

---

## 🧩 主な特徴

| 項目 | Free版 | Pro版（参考） |
|------|--------|----------------|
| テキスト圧縮 | ✅ 利用可能 | ✅ 高速＋追加モード |
| ログ出力 | ✅ `reports_free/summary_free.csv` | ✅ 詳細評価＋可視化 |
| トークン上限 | 2000 tokens | 無制限（環境依存） |
| ファイル数上限 | 1件 | 複数一括処理 |
| 自動復旧（NoStall） | ❌ | ✅ |
| PDCAループ連携 | ❌ | ✅ |
| Slack通知 | ❌ | ✅ |
| Stripe課金連携 | ❌ | ✅ |

---

## ⚙️ セットアップ

```bash
# Python 3.10+ 推奨
cd flux_free
pip install -r ../requirements.txt  # 既存環境を共有
🚀 使い方
bash

# 基本実行（デフォルト: ai モード）
python flux_cli_free.py --input sample_input.txt

# モード指定
python flux_cli_free.py --input sample_input.txt --mode ai
python flux_cli_free.py --input sample_input.txt --mode human
python flux_cli_free.py --input sample_input.txt --mode common
📄 出力例
csharp
[Flux Free] 実行モード: ai
ログ出力先: reports_free/20251112_171245
[Flux Free] 入力ファイル: sample_input.txt

==================== SUMMARY ====================
Mode: ai
Total cases: 1
Failures:    0
Failure rate:   0.00%
Avg reduction (success only): 57.10%
=================================================

[Flux Free] 圧縮完了: 削減率 57.1% (-810 tokens)
#FluxFree
🧠 設定ファイル（config_free.json）
json

{
  "max_tokens": 2000,
  "max_files": 1,
  "output_dir": "reports_free",
  "default_format": "markdown",
  "branding_tag": "#FluxFree"
}
📂 フォルダ構成
pgsql

flux_free/
 ├─ flux_cli_free.py
 ├─ core/
 │   ├─ compressor.py
 │   └─ tokenizer.py
 ├─ report_generator_free.py
 ├─ dashboard_cli_free.py
 ├─ config_free.json
 ├─ README_FREE.md
 └─ reports_free/
🔄 アップグレード案内（準備中）
Pro版では、Slack通知や自動復旧（NoStall）、API連携、PDCAループ管理などを提供予定です。
Free版からアップグレード可能になります。


python flux_cli_free.py --upgrade
© 2025 Flux Project — MIT License

