# 🧠 Flux CLI β版 — AI通信インフラ実験ツール

## 🚀 概要
Fluxは、AIとAI、人とAIのあいだに立つ**通信インフラ**を目指しています。  
このβ版では、圧縮処理とログ出力を通じて**通信の安定性と観測性**を検証します。  
圧縮品質そのものよりも、「処理が止まらず、安定して記録されるか」を観察するための実験版です。

---

## 🔧 主な機能
- **圧縮機能**：既存 `compression_cli` を呼び出し（未導入時はフォールバック）  
- **トークン制限**：`--limit-tokens` で上限設定（既定10,000／最大50,000）  
- **スキップ処理**：上限超過データを安全に除外  
- **ログ出力**：`session_log.json`・`skipped.log`・`summary.csv` を自動生成  
- **例外記録**：エラー発生時は `status: "error"` をログ化  

---

## 🧪 使い方

```bash
python flux_cli_beta.py --limit-tokens 10000 sample1.txt sample2.txt
出力ファイル：

bash
コードをコピーする
logs/session_YYYYMMDD_HHMM.json
logs/skipped.log
logs/summary.csv
📊 出力例
json
コードをコピーする
[
  {
    "file": "big_text.txt",
    "status": "skipped",
    "skip_reason": "limit_exceeded"
  },
  {
    "file": "mini_50.txt",
    "status": "success",
    "reduction_rate": 0.5
  }
]
🧩 β版の目的
このβ版は通信処理の安定性とログ構造の確認を目的としています。
圧縮アルゴリズムや削減率の品質評価は正式版で実施予定です。

試してみた感想・挙動・気づいた点など、自由に共有してもらえると嬉しいです。
（特にスキップ処理やログの見やすさに関する意見）

📬 フィードバック
Issue にてログサンプルや気づきを投稿してください

想定動作環境：Windows / macOS / Linux

Python 3.9 以上推奨

⚠️ 免責事項
本ツールは試験的なβ版です。
利用時のデータ損失・破損などについては保証いたしかねます。
検証目的でのみご使用ください。