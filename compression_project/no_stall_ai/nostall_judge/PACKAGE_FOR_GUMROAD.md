# Gumroad配布用パッケージ構成

## 推奨zip構成

```
license-guard-cli-v1.0.0.zip
├── judge.py              # メインCLI（必須）
├── rules.py              # 判断ロジック（必須）
├── license.py            # ライセンス管理（必須）
├── __init__.py           # Pythonパッケージ（必須）
├── README.md             # ユーザー向けドキュメント（必須・信頼度UP）
├── CHANGELOG.md          # 変更履歴（任意・推奨）
├── sample_logs.jsonl     # サンプルログ（任意・推奨）
└── sample_license.json   # サンプルライセンス（任意・参考用）
```

## 配布ファイルの説明

### 必須ファイル

- **judge.py**: メインCLI。これがエントリーポイントです。
- **rules.py**: 判断ロジック。judge.pyから呼び出されます。
- **license.py**: ライセンス管理。judge.pyから呼び出されます。
- **__init__.py**: Pythonパッケージとして認識されるために必要です。
- **README.md**: ユーザーが最初に見るドキュメント。信頼度が上がります。

### 推奨ファイル

- **CHANGELOG.md**: バージョン履歴。透明性が上がります。
- **sample_logs.jsonl**: サンプルログ。すぐに試せます。
- **sample_license.json**: サンプルライセンス。形式の参考になります。

## zipファイル作成手順

### Windows (PowerShell)

```powershell
# nostall_judgeディレクトリに移動
cd nostall_judge

# zipファイルを作成
Compress-Archive -Path judge.py, rules.py, license.py, __init__.py, README.md, CHANGELOG.md, sample_logs.jsonl, sample_license.json -DestinationPath ..\license-guard-cli-v1.0.0.zip
```

### 手動選択版（推奨）

1. `nostall_judge`ディレクトリを開く
2. 以下のファイルを選択：
   - judge.py
   - rules.py
   - license.py
   - __init__.py
   - README.md
   - CHANGELOG.md
   - sample_logs.jsonl
   - sample_license.json
3. 右クリック → 「圧縮」→ zipファイルを作成
4. ファイル名を `license-guard-cli-v1.0.0.zip` に変更

## 注意事項

- `test_final_check.py` は配布に含めない（開発用）
- `PACKAGE.md`, `GUMROAD_DESCRIPTION.md`, `KPI.md` は配布に含めない（内部用）
- `__pycache__` ディレクトリは含めない

## ユーザーへの配布後の使い方

ユーザーはzipを解凍後、以下のように使用します：

```bash
# 1. zipを解凍
unzip license-guard-cli-v1.0.0.zip

# 2. ライセンスファイルを配置
# ~/.nostall_license にライセンスファイルを配置

# 3. 使用
python judge.py logs/logrun_bundled.jsonl
```


