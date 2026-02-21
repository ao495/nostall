# Repository Guidelines

## プロジェクト構成とモジュール構成
デスクトップ上の `gemini_test/` がリポジトリルートです。`excel_analyzer/` には Tkinter 製の解析モジュール群が入り、`excel_analyzer_app/ExcelAIAnalyzer/` にはエンドユーザー向けパッケージと `src/` ドキュメントが並びます。ルート直下の複数スクリプト (`photoadjust.py`, `ssw.py` など) は単機能ツールで、対応する `.spec` が PyInstaller ビルド設定です。`build/` と `dist/` は生成物専用なので、バイナリは追跡せず差分レビュー時は削除してからコミットしてください。設定ファイル (`requirements.txt`, `apps.json`, `config.json`, `cookies.txt`) は動作定義をまとめているため、更新時は README と整合させます。

## ビルド・テスト・開発コマンド
- `python -m venv .venv && .\.venv\Scripts\activate` : 仮想環境を作成しアクティブ化。
- `pip install -r requirements.txt` : 必要パッケージを一括導入。
- `python excel_analyzer/main.py` : Excel 解析 GUI をローカル起動し、主要フローを手動確認。
- `pyinstaller excel_analyzer_app\ExcelAIAnalyzer.spec --noconfirm` : ExcelAIAnalyzer の公式ビルド。
- `pyinstaller photoadjust.spec` : 単機能ツールのビルド例。他の `.spec` も同様に指定します。

## コーディングスタイルと命名規則
Python コードは PEP 8 を基準に 4 スペースインデント、行長 100 文字以内を目安とします。関数・変数は `snake_case`、クラスは `PascalCase`、PyInstaller エントリポイントは `<tool>.spec` に揃えます。ロガー名は `excel_analyzer.logger` のようにパッケージ階層を示し、ユーザー向けメッセージは日本語で統一してください。保存前に `python -m compileall .` を実行し、構文エラーを早期に検知します。

## テストガイドライン
自動テストは未整備のため、新規機能では `tests/` 配下に `test_<module>.py` を追加し `pytest` を利用してください。GUI の主要処理はビジネスロジックを関数化し、単体テストでバリデーションを行います。実装後は `pytest -q` を実行し、失敗したテストはコミット前に解消します。回帰バグを防ぐため、手動検証時は使用したサンプルファイルを `tests/data/` に共有し再現性を確保します。

## コミットとプルリクエスト
既存履歴では明確な規約が確認できないため、`feat:`, `fix:`, `refactor:` など Conventional Commits の接頭辞を採用してください。コミット本文では影響範囲とテスト結果を 1 行で記述します。プルリクエストは概要、動作確認手順、関連チケット、必要に応じたスクリーンショットを含め、PyInstaller 生成物は添付せずダウンロードリンクを共有します。レビュアーが再現しやすいよう、`pip freeze` の結果や環境差分がある場合は記載してください。

## セキュリティと設定
`config.json` や `cookies.txt` には個人情報やセッション情報が含まれる可能性があるため、公開コミット前に匿名化してください。API キーやトークンは `.env` や OS の環境変数で扱い、コードに直書きしないこと。PyInstaller 実行時に含まれるログ (`debug.log`, `conversion_history.json`) はレビュー資料としては有用ですが、不要な内部情報を持つため仕分けた上でアップロードしてください。
## エージェント運用ルール
1. すべての作業報告とコミュニケーションは日本語で行い、英語ログが出る場合は補足説明を必ず添えます。
2. 新規案件を開始するときは `Desktop/gemini_test/<project_name>/` のように専用フォルダを作成し、その配下でコード・成果物を管理してください。
3. ファイル置換や生成処理を自動化する際、同じ操作が5回以上連続でループしそうな場合は即座に処理を停止し、状況と想定リスクを報告します。
4. GitHub での開発は必ずブランチ運用を前提とし、`main` から派生させた作業ブランチ上でコミットとプルリクエストを進めます。
5. 実装に着手する前に要件定義（目的、入出力、制約、検証方針）を書面化し、関係者と合意を取ってから作業を開始してください。
