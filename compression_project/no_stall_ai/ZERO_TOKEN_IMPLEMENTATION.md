# Zero-Token Communication Protocol - 実装ロードマップ

## 概要

NoStall の Mini 間通信を自然言語ベースから記号ベース（JSON）に切り替え、API トークン消費をゼロにし、通信速度を向上させる。

## 実装ステップ

### STEP 1: JSON 仕様の確定 ✅

- [x] `zero_token_protocol_v1.json` を作成
- [x] リクエスト/レスポンススキーマを定義
- [x] 操作タイプ（clarify, fix, check, generate, execute, analyze）を定義
- [x] ルーティングルールを定義

### STEP 2: Commander に Zero-Token Routing Layer を追加

**ファイル**: `no_stall/commander_zero_token.py`

**実装内容**:
- `ZeroTokenRouter` クラス
- `/zero_token/route` エンドポイント
- 記号ベースのルーティングロジック
- 自然言語モードとの両立

**主要メソッド**:
```python
class ZeroTokenRouter:
    def route(self, request: ZeroTokenRequest) -> ZeroTokenResponse
    def select_mini(self, op: str, intent: str) -> str
    def handle_response(self, response: ZeroTokenResponse) -> str
```

### STEP 3: Mini 側に「記号モード」を追加

**対象 Mini**:
- ClarifyMini
- FixMini
- CheckMini
- GenerateMini（存在する場合）

**実装内容**:
- `/zero_token/execute` エンドポイントを各 Mini に追加
- 記号ベースの処理ロジック
- 自然言語モードとの切り替え

**例（ClarifyMini）**:
```python
@app.post("/zero_token/execute")
def zero_token_execute(req: ZeroTokenRequest):
    if req.op == "clarify":
        return zero_token_clarify(req.intent, req.args)
    ...
```

### STEP 4: 深度ループを「記号推論対応モード」に切り替え

**ファイル**: `no_stall/depth_loop.py`

**変更内容**:
- 深度ループ内で Zero-Token モードを使用
- 自然言語フォールバック機能
- 再送コストの削減

### STEP 5: 統合テスト

**テストケース**:
1. Commander → ClarifyMini → CheckMini のゼロトークン通信
2. エラー時の FixMini への自動ルーティング
3. 部分的な成功時の GenerateMini へのルーティング
4. 自然言語フォールバックの動作確認

## ファイル構成

```
no_stall_ai/
├── zero_token_protocol_v1.json          # プロトコル仕様
├── ZERO_TOKEN_IMPLEMENTATION.md          # このファイル
└── no_stall/
    ├── commander_zero_token.py          # Zero-Token Router（新規）
    ├── zero_token_types.py              # 型定義（新規）
    └── minis/
        ├── clarify_mini/
        │   └── service.py                # /zero_token/execute 追加
        ├── fix_mini/
        │   └── service.py                # /zero_token/execute 追加
        └── check_mini/
            └── service.py                # /zero_token/execute 追加
```

## 期待される効果

- **API トークン消費**: ほぼゼロ（自然言語フォールバック時のみ）
- **通信速度**: 10倍以上高速化
- **成功率**: 95%以上（記号ベースのため安定）
- **再送コスト**: 1/10 レベルに削減

## 次のアクション

1. STEP 2 の実装開始（Commander Zero-Token Router）
2. STEP 3 の実装開始（Mini 側の記号モード）
3. 統合テストの実行

