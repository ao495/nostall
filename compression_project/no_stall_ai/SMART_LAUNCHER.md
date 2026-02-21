# Smart Launcher

NoStall のローカル開発向け起動を一本化するランチャーです。

## 使い方

```powershell
python nostall_launcher.py serve
```

または:

```powershell
python nostall.py serve
```

## モード

- 既定: `integrated`（`api_server.py` を起動）
- 分離型: `--mode split`（`nostall_local_engine.py` + `nostall_api_server.py`）

## 代表コマンド

```powershell
python nostall_launcher.py serve --mode integrated
python nostall_launcher.py serve --mode split
python nostall_launcher.py check
```

## 振る舞い

- 起動前にポート競合を確認
- 起動後に `/health` と `/v1/chat/completions` を疎通確認
- 既存サービスが健全な場合は再利用（`--no-reuse-existing` で無効化）
- `Ctrl+C` で起動した子プロセスを停止
