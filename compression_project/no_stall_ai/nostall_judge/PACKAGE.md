# NoStall Judge CLI - 配布パッケージ

## 配布物

```
nostall_judge/
├── judge.py              # メインCLI
├── rules.py              # 判断ロジック
├── license.py            # ライセンス管理
├── __init__.py
├── README.md             # ユーザー向けドキュメント
├── sample_logs.jsonl     # サンプルログ（テスト用）
└── sample_license.json   # サンプルライセンス（参考用）
```

## セットアップ手順

1. `nostall_judge/` ディレクトリを任意の場所に配置
2. `~/.nostall_license` にライセンスファイルを配置
3. `python judge.py <jsonl_file>` で実行

## ライセンスファイルの取得

Gumroad/Stripeで購入後、`~/.nostall_license` に配置してください。

```json
{
  "license_key": "your-license-key",
  "issued_at": "2025-12-16",
  "expires_at": "2026-01-16",
  "max_judgments_per_month": 5000
}
```

## 価格

- **月額 300-500円**（個人向け）
- 初月無料 or 月100判断まで無料

## サポート

問題が発生した場合は、READMEの「終了コード」セクションを確認してください。


