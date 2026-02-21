<!--
This file captures the root instructions for no_stall_ai derived from the latest agent directives.
-->
# Repository Guidelines

## リポジトリ構造とアセット
- `excel_analyzer/` および `excel_analyzer_app/ExcelAIAnalyzer/src/` かつ Tkinter GUI が関連するコードと資産は上記エリアに収める。
- `photoadjust.py` や `ssw.py` を含む `.spec` や `build/`, `dist/` 配下の成果物はリポジトリに含めない。
- `requirements.txt`, `apps.json`, `config.json`, `cookies.txt` などの直接的な設定・機密データファイルは含めない。
- README の内容は常に最新化し、必要な情報をドキュメントとして維持する。

## 開発環境と依存関係
- 仮想環境の作成とアクティブ化: `python -m venv .venv` + `.\\.venv\\Scripts\\activate`
- 依存関係: `pip install -r requirements.txt`
- Excel GUI の起動: `python excel_analyzer/main.py`
- PyInstaller ビルド: `pyinstaller excel_analyzer_app\\ExcelAIAnalyzer.spec --noconfirm` と `pyinstaller photoadjust.spec`
- リリース前に `python -m compileall .` を実行し、パッケージ内の全ソースを検証する。

## コーディング規約
- Python の PEP8 準拠（最大行長 100 文字）。
- 命名は原則として `snake_case`、クラスや PyInstaller `.spec` の構成は `PascalCase` を許容。
- `excel_analyzer.logger` など雑然としたログルートへの依存は避ける。
- 重要なロジックには簡潔な説明コメントを追加する。

## テストポリシー
- テストは `tests/test_<module>.py` を用いて `pytest -q` で実行。
- GUI に関わる変更があれば、該当テストやユースケースを必ず追加・更新。
- テスト用データは `tests/data/` に収納する。

## コミット規約
- Conventional Commits を使用（例: `feat:`, `fix:`, `refactor:`）。
- 他人の変更を巻き戻さない。自身に関係ない変更はそのまま残す。
- `main` ブランチが基準となる。頻繁に同期し、レビュー可能な単位でコミット。

## 禁止事項と注意点
- `build/`, `dist/`, `__pycache__/`, `*.pyc` を含むビルド生成物はコミットしない。
- 機密情報（`.env`, `cookies.txt`, `debug.log`, `conversion_history.json`, `api` キーなど）は追跡しない。
- PyInstaller や GUI の一時ファイル、ログは追跡対象外。
- 予期せぬファイル変更を見つけた場合は作業を止め、指示を仰ぐ。

## 安全運用
- 変更前に `git status` で作業内容を確認し、不要な差分は作らない。
- テストやビルド確認ができない場合は明記し、次のステップでの検証候補とする。
- 依頼内容に曖昧さがあれば、最小限の仮定（例えば日付は絶対指定）で明記し、必要なら明示的に確認を求める。

## Defaults & Decision Rationale

- **Default compression_mode**: `markdown_summary`
- **Iteration cap**: `2`

**Rationale**  
The analyzer output shows that `markdown_summary` comfortably exceeds the average reduction guard (≥ 0.65) while keeping latency acceptable.  
`csv_flat` is preserved as a fast path with ample latency headroom (≤ 300 ms).  
These defaults are provisional and should be revisited if telemetry margins flip.
