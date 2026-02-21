# 7日後レビュー用テンプレート（NoStall向け）

販売開始から7日後のレビュー時に使用するテンプレートです。

## レビューフロー

1. Gumroadの統計を確認（Views / Sales）
2. `update_publish_result.py` で結果を記録
3. このテンプレートで仮説を記録

## 使用例

### 販売開始時（初期化）

```bash
python update_publish_result.py --init --platform gumroad --price 300
```

### 7日後レビュー

```bash
# Gumroadから統計を確認
# Views: 42
# Sales: 0

python update_publish_result.py \
  --days 7 \
  --views 42 \
  --sales 0 \
  --notes "README導線は控えめ" \
  --notes "価格は低いが用途が限定的かもしれない"
```

## レビュー項目（簡易版）

### 1. 数値確認

- [ ] Views数
- [ ] Sales数
- [ ] 観測日数（7日以上推奨）

### 2. 仮説メモ（自由記述）

売れなかった場合の仮説：

- [ ] 用途が伝わりにくい
- [ ] 価格が安すぎて価値を疑われた
- [ ] 価格が高すぎる
- [ ] README導線が弱い
- [ ] Gumroad説明文が弱い
- [ ] 対象ユーザーが少ない
- [ ] 競合ツールがある
- [ ] その他: ___________

### 3. 次のアクション

- [ ] 価格調整
- [ ] README改善
- [ ] Gumroad説明文改善
- [ ] 機能追加
- [ ] 対象ユーザーを変更
- [ ] そのまま継続観測
- [ ] 販売停止

## 記録の原則

- **正解かどうかは不要** - 「当時そう思った」が重要
- **感情も記録** - NoStallにとって当時の判断ログが価値がある
- **分析しすぎない** - 仮説を残すだけ

## sellability_score.jsonの構造

```json
{
  "score": 4,
  "max_score": 4,
  "checks": {...},
  "recommendation": "即出品OK",
  "publish_result": {
    "status": "not_sold",
    "platform": "gumroad",
    "price_yen": 300,
    "published_at": "2025-12-16T12:00:00+00:00",
    "days_observed": 7,
    "views": 42,
    "sales": 0,
    "notes": [
      "README導線は控えめ",
      "価格は低いが用途が限定的かもしれない"
    ],
    "updated_at": "2025-12-23T12:00:00+00:00"
  }
}
```

## NoStall連携（将来）

このデータは、NoStallが以下を学習するために使用されます：

- sellability 4/4でも売れない条件
- 3/4でも売れる条件
- 価格と売上の相関
- README導線の効果


