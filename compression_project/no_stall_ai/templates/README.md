# NoStall 商品ページ生成テンプレ

NoStallが「作る → 置く → 売る」を支援するための商品ページ生成テンプレートです。

## 概要

このツールは、新しいCLIツールを作った時に、以下の3つの文書を自動生成します：

1. **READMEスニペット** - GitHub用のREADMEに挿入
2. **Gumroad説明文** - Gumroad商品ページ用の説明文
3. **docs用Markdown** - GitHub Pages等で公開する詳細ドキュメント

さらに、**sellabilityスコア**を計算して「売れる可能性」を数値化します。

## 使い方

### JSONから生成（推奨）

```bash
python product_page_generator.py --input product_info.json
```

### プレビューモード（ファイル出力なし）

```bash
python product_page_generator.py --input product_info.json --dry-run
```

### 対話式入力

```bash
python product_page_generator.py
```

## 生成されるファイル

```
generated_pages/
├── sellability_score.json     # 売れる可能性スコア（新規）
├── README_SNIPPET.md          # READMEに挿入
├── GUMROAD_DESCRIPTION.md     # Gumroad商品説明
└── docs_{cli_name}.md         # docs用Markdown
```

## Sellability Score（売れる可能性）

4つのチェック項目で評価：

1. **痛みが明確** - problem_context または problem がある
2. **ターゲットが具体的** - target_users が存在
3. **低価格** - ¥1000以下 or 月額500円以下
4. **一文説明が短い** - one_liner が80文字以内

### スコア判定

- **4/4**: 即出品OK
- **3/4**: 出品可能（要微調整）
- **2/4**: 要改善
- **1/4以下**: 大幅改善が必要

## 入力項目

- **cli_name**: ツールの名前
- **one_liner**: 1行説明（sellability評価に使用）
- **value_proposition**: 価値提案（1行）
- **problem_context**: 問題の背景（2-3行）
- **usage**: 使い方（3行の配列）
- **target_users**: ターゲットユーザー（配列）
- **price**: 価格（文字列）
- **purchase_benefits**: 購入後ベネフィット（配列）
- **decisions**: 判断パターン（任意、配列）
- **features**: 特徴（配列）
- **faq**: FAQ（配列）

## 設計思想

- **JSON駆動（SSOT）**: product_info.jsonが唯一の真実
- **「決定を奪わない」**: すべての判断は助言であり、ユーザーが最終決定
- **「しれっと置く」**: GitHubに自然に配置できる形式
- **「売る準備が整う」**: Gumroad用の説明文まで自動生成
- **「売れる可能性を数値化」**: sellabilityスコアで判断を早める

## 将来の拡張

- NoStall API連携（自動生成）
- GitHub Pages自動デプロイ
- Gumroad API連携（自動アップロード）
- バージョン管理（CHANGELOG自動更新）
- sellabilityスコアの機械学習による改善

## 使用例

### NoStall Judge CLIの例

```bash
python product_page_generator.py --input product_info_example.json --dry-run
```

これでsellabilityスコアと生成内容をプレビューできます。
