🧩 Flux 構造化通信モジュール 設計書（ドラフト）

1. モジュール概要
目的：Flux内でAI同士がJSON形式で安全かつ効率的に通信できる仕組みを提供する。
主機能：

圧縮データの送受信

リカバリ補完・意味タグ維持

通信ログ記録（JSONL形式）

NoStallへのブリッジ送信

2. CLI構成

flux_cli.py
├── compress
├── recover
├── evaluate
└── communicate      ← 新規


3. communicate コマンド仕様
入力：

source（送信元AI名）

target（受信先AI名）

message（原文 or 圧縮データ）
処理フロー：

messageをFluxCoreで圧縮

JSONパケット生成

targetへ送信（またはモック通信）

応答を受信し復元

結果と通信ログを保存

4. JSONパケット構造

{
  "intent": "task_summary",
  "payload": {
    "method": "flux_v2",
    "compressed": "圧縮済みテキスト",
    "semantic_key": "summary",
    "recovery_hint": "参照: reflection_log/last_cycle"
  },
  "metadata": {
    "source": "Codex",
    "target": "NoStall",
    "timestamp": "2025-10-26T15:42:00",
    "confidence": 0.93,
    "tags": ["flux", "structured_comm"]
  }
}


5. ログ出力仕様

保存形式：structured_comm_log.jsonl

出力内容：送受信ペア＋圧縮率＋リカバリ回数

6. 今後の拡張ポイント

WebSocket／API送信対応

通信誤差の自己評価（Flux Evolutionと統合）

NoStall経由のPDCA連携

🧠 Codex 依頼文 — Flux 構造化通信モジュール初期実装

目的
Flux CLI に新サブコマンド communicate を追加し、AI同士の構造化通信の基盤を構築する。
通信内容は JSON 形式で記録され、NoStall が後から解析できる状態にする。

要件

CLI構成

既存の flux_cli.py に communicate コマンドを追加。

引数：--source, --target, --message

出力：通信結果（復元済みメッセージ）＋ログファイルへの書き込み。

通信処理

入力メッセージを Flux Core の圧縮関数（仮: compress_text()）で圧縮。

JSONパケット生成：

{
  "intent": "exchange",
  "payload": {
    "method": "flux_v2",
    "compressed": "...",
    "semantic_key": "auto",
    "recovery_hint": "n/a"
  },
  "metadata": {
    "source": "<source>",
    "target": "<target>",
    "timestamp": "<ISO8601>",
    "tags": ["flux", "structured_comm"]
  }
}


ローカルにモック通信：送信パケットを structured_comm_log.jsonl に追記し、受信をシミュレーション（圧縮データをそのまま復元）。

ログ仕様

ファイル：logs/structured_comm_log.jsonl

各行に1通信を JSON 形式で保存。

含める情報：送受信ペア、圧縮率、リカバリ回数（仮0）。

出力

復元されたテキストを標準出力に表示。

成功メッセージ例：

✅ Communication logged: logs/structured_comm_log.jsonl


追加要望

コード全体を1ファイルで動作可能に。

compress_text() / recover_text() は簡易ダミーでOK（中身は後でFlux Core接続）。