#  Compression CLI v1.0.0
> 圧縮CLIは、人とAIをつなぐ"翻訳装置"です。
生成AIに送る文章を自動で「圧縮・最適化」するツール。

## 概要
**Compression CLI** は、AIとのやり取りで発生するトークン数を削減し、通信コストを大幅に節約できる自然言語圧縮ツールです。冗長表現や曖昧な副詞・接続詞を自動で整理し、意味を保ったままテキストを短縮します。

- ✅ ChatGPT / Gemini / Claude / Llama など主要な生成AIと併用可能
- ✅ オフライン・ローカル動作のみ（外部へデータ送信なし）
- ✅ 英語・日本語のテキストに最適化済み

Self-Evolving Compression CLI は、テキスト圧縮処理とルール改善ループを自動化する Python ベースのツール集です。Selective 圧縮、クロスモード／クロスラン分析、PDF・Markdown レポート生成までをワンストップで実行できます。

---

## 主な特徴

| 機能 | 説明 |
|------|------|
| AI/Human/Commonモード | 対象に応じて最適な圧縮ルールを自動選択 |
| ⚙️ Selectiveルールモード | 任意のルールだけを指定して実行可能 |
| Impact分析 | 発火頻度×削減率をスコア化し、ルールごとの貢献度を可視化 |
| 比較レポート生成 | 2回の実行結果を比較し、削減効果の変化をMarkdown / PDF出力 |
| Auto Logging | 実行ごとにユニークなフォルダを作成し、履歴を自動保存 |
| ローカル学習対応（今後） | 自動テストループでルールを自律進化させる仕組みも実装予定 |

---

## 1. クイックスタート

### 1-1. 配布 ZIP（またはリポジトリ）を展開

`
compression_project/
 ├─ settings/
 ├─ docs/
 ├─ outputs/
 ├─ compression_cli.py
 ├─ analyze_rule_hits.py
 └─ sample_input.txt
`

### 1-2. 依存ライブラリ
`
pip install -r requirements.txt
`
- pandas（必須）
- matplotlib（チャート用／無くても警告のみ）
- reportlab（PDF 出力用／無くても警告のみ）

### 1-3. 設定ファイル
- settings/config.ini
  `ini
  [PATHS]
  default_output_dir = outputs
  default_input_file = sample_input.txt
  log_dir = outputs/logs

  [MODE]
  default_mode = ai
  `
- settings/default_rules.json：モード別の初期ルール
- settings/rule_allow_list.json：Selective 圧縮用ルールリスト

---

## 2. 圧縮を実行
`
python compression_cli.py \
  --mode ai \
  --input sample_input.txt \
  --run-tag demo_run \
  --rules-file settings/rule_allow_list.json
`
同じ run-tag で --mode human や --mode common を順番に実行すると、後のクロスモード分析が楽になります。出力は outputs/logs/<run-tag>/ に保存されます。

---

## 3. ルール分析

### 3-1. 単一ラン要約
`
python analyze_rule_hits.py --run-tag demo_run --top-rules 10
`
- ヒット数・平均削減率・impact スコアをモードごとに表示
- --export-core outputs/reports/demo_run/core_rules.csv で主力ルールを書き出し

### 3-2. 潜在ルール抽出（低ヒット×高削減）
`
python analyze_rule_hits.py \
  --run-tag demo_run \
  --export-rare outputs/reports/demo_run/rare_rules.csv \
  --rare-hits-threshold 3 \
  --rare-avg-threshold 15
`
抽出した CSV を --rules-file で再実行すれば、眠れるルールの再テストやチューニングに活用できます。

---

## 4. クロスラン比較とレポート出力
`
python analyze_rule_hits.py \
  --compare demo_run recheck_run \
  --export-core outputs/reports/recheck_run/compare_report.csv \
  --export-md --export-pdf
`
- ルールごとの ΔHits／ΔImpact／ΔReduction を表とレポートで出力
- グラフ（ΔImpact / ΔReduction 上位15件）は outputs/reports/recheck_run/charts/ へ保存
- PDFにはチャートも自動埋め込み

---

## 5. ディレクトリ構成（抜粋）
`
Compression_CLI_v1.0.0/
├─ compression_cli.py               ← メイン実行スクリプト
├─ analyze_rule_hits.py             ← 結果解析ツール
├─ sample_input.txt                 ← 入力例
├─ requirements.txt
├─ settings/
│   ├─ default_rules.json
│   ├─ rule_allow_list.json
│   └─ config.ini
├─ outputs/
│   ├─ logs/
│   ├─ reports/
│   └─ summary/
└─ docs/
    ├─ QUICK_START_GUIDE.pdf
    └─ CHANGELOG_v1.0.0.txt
`
`
settings/                … 初期設定（config, ルール）
docs/                    … Quick Start / ChangeLog
outputs/logs/<run>/      … 圧縮ログ、rule_hits.csv
outputs/reports/<run>/   … core_rules.csv、compareレポート、charts/
`

---\n\n##  Impactスコアとは##  データ保存ポリシー
- すべてローカル保存。クラウド送信なし。
- 実行ごとに outputs/logs/<run-tag>/ が自動生成され、分析レポート・グラフ・PDFなどは outputs/reports/<run-tag>/ に自動保存されます。
- 生成された CSV / Markdown / PDF はユーザーの判断で破棄・保管できます。
## 6. ⚡️使い方 ⚡️使い方

### 1. 通常実行
- pip install -r requirements.txt
- python compression_cli.py --mode ai --input sample_input.txt --run-tag run_20251010a
  - outputs/logs/run_20251010a/ に圧縮ログが保存されます

### 2. ルールごとの発火分析
- python analyze_rule_hits.py --run-tag run_20251010a --top-rules 10
  - 上位ルールや削減率を自動ランキング化
  - impact（Hits × 削減率）で上位ルール抽出
- python analyze_rule_hits.py --export-rare outputs/reports/run_20251010a/rare_rules.csv --rare-hits-threshold 3 --rare-avg-threshold 15
  - 低ヒット × 高削減ルールを CSV 出力

### 3. バージョン間の比較\n- python analyze_rule_hits.py \\n  --compare run_20251010a recheck_20251010b \\n  --export-md --export-pdf
  - outputs/reports/recheck_20251010b/ に Markdown/PDF＋チャートを保存

### 4. リリースパッケージを作成
- python build_release.py --version v1.0.0

##  ライセンスと販売形態
- ライセンス: MIT（商用利用可）
- 販売: Gumroad / note / GitHub Release などで配布予定
- データ送信: 完全ローカル実行のため、サーバー連携やクラウド転送はありません
## 7. ライセンス / サポート
- ライセンス: MIT（例）
- サポート: support@compression-cli.dev（例）
- Issue: GitHub または Slack 等（配布形態に応じて記載）

---

## 8. FAQ
**Q. PDFやチャートが生成されない**
> matplotlib / reportlab が未インストールの場合、警告を出しつつ処理を継続します。必要に応じて pip install matplotlib reportlab を追加してください。

**Q. --rules-file で指定したルールが適用されない**
> ルール名のスペルミスや空白がないか確認してください。ule カラムに完全一致する名前が必要です。

**Q. run-tag を指定しないとどうなる?**
> 自動でタイムスタンプが付与されますが、比較分析をする際は run-tag を明示することを推奨します。

---

Happy Compression!



















\n## 価格プラン

| プラン               | 内容                    | 価格   |
| ----------------- | --------------------- | ---- |
| 個人ライセンス（買い切り） | 全機能無制限                | ¥980 |
| 限定リリース100名まで   | 優先サポート・将来版への無料アップグレード | ―    |

※ Pro/Enterprise 版ではストライプ連携や自動チューニングモードも予定。

##  今後のロードマップ
- Pro/Enterprise 版でのストライプ連携・自動チューニングモード
- ルール学習の自動評価ループ（ベンチマーク統合）
- GUI ダッシュボードによるレポート閲覧
- チーム向けの設定共有／同期機能





\n###  作者より
Compression CLI v1.0.0 は、生成AIとの対話で無駄なトークンを削減しつつ、ローカル環境で安全に運用できるツールとして設計しました。今後も、自動ルールチューニングやチーム向け機能を順次追加していく予定です。ご意見・バグ報告は GitHub Issues または support@compression-cli.dev、note のコメント欄からお気軽にどうぞ。


\n## 次のおすすめステップ
1. python compression_cli.py --mode ai --input sample_input.txt --run-tag demo を実行して動作確認
2. python analyze_rule_hits.py --run-tag demo --export-core outputs/reports/demo/core_rules.csv で主力ルール抽出
3. python analyze_rule_hits.py --compare demo recheck --export-md --export-pdf で差分レポート生成
4. python build_release.py --version v1.0.0 で配布 ZIP を作成し、Gumroad/note/GitHub に公開
