# Multi-Commander設定ファイル

このファイルは、複数のCommanderを異なる人格で起動し、合議制でルーティングを行うための設定ファイルです。

## 設定項目

### commanders
Commanderのリスト。各Commanderは以下の項目を持ちます：

- **name**: Commander名（例: "A", "B", "C"）
- **base_url**: CommanderのHTTPエンドポイントURL
- **enabled**: 有効/無効フラグ（true/false）
- **profile**: プロファイル名（オプション、既存の設定との互換性のため）
- **personality**: 人格タイプ（必須）

## 人格タイプ

以下の5種類の人格タイプが利用可能です：

1. **stability** - 安定型
   - 残差が低く、success_rateが高い案を優先
   - 投票重み: 0.35

2. **research** - 研究者型
   - 逆再生ログを参照し、過去に問題があったMiniを避ける
   - 投票重み: 0.25

3. **exploration** - 探索型
   - confidenceが低いMiniを優先（未知領域の探索）
   - 投票重み: 0.15

4. **aggressive** - 攻撃型
   - 中程度のリスクを取る（residual 0.2-0.4）
   - 投票重み: 0.10

5. **speed** - 高速型
   - レイテンシが低いMiniを優先
   - 投票重み: 0.15

## 使用例

### 最小構成（2つのCommander）
```json
{
  "commanders": [
    {
      "name": "A",
      "base_url": "http://127.0.0.1:8200",
      "enabled": true,
      "personality": "stability"
    },
    {
      "name": "B",
      "base_url": "http://127.0.0.1:8201",
      "enabled": true,
      "personality": "aggressive"
    }
  ]
}
```

### 完全構成（5つのCommander）
```json
{
  "commanders": [
    {
      "name": "A",
      "base_url": "http://127.0.0.1:8200",
      "enabled": true,
      "personality": "stability"
    },
    {
      "name": "B",
      "base_url": "http://127.0.0.1:8201",
      "enabled": true,
      "personality": "aggressive"
    },
    {
      "name": "C",
      "base_url": "http://127.0.0.1:8202",
      "enabled": true,
      "personality": "research"
    },
    {
      "name": "D",
      "base_url": "http://127.0.0.1:8203",
      "enabled": true,
      "personality": "speed"
    },
    {
      "name": "E",
      "base_url": "http://127.0.0.1:8204",
      "enabled": true,
      "personality": "exploration"
    }
  ]
}
```

## Commanderの起動方法

各Commanderは異なるポートで起動する必要があります：

```bash
# Commander A (安定型)
uvicorn no_stall.commander:app --host 127.0.0.1 --port 8200

# Commander B (攻撃型)
uvicorn no_stall.commander:app --host 127.0.0.1 --port 8201

# Commander C (研究者型)
uvicorn no_stall.commander:app --host 127.0.0.1 --port 8202

# Commander D (高速型)
uvicorn no_stall.commander:app --host 127.0.0.1 --port 8203

# Commander E (探索型)
uvicorn no_stall.commander:app --host 127.0.0.1 --port 8204
```

## 合議制の動作

`/multi/zero_token/route`エンドポイントにリクエストを送ると：

1. 有効なすべてのCommanderに並列でリクエストが送信される
2. 各Commanderが人格に基づいた重みで評価される
3. 最終的に最も高いスコアを持つCommanderの提案が採用される
4. 投票結果は`candidates`フィールドに含まれる

## 注意事項

- `enabled: false`に設定されたCommanderは投票に参加しません
- 人格タイプは小文字で指定してください（大文字・小文字は区別されます）
- 無効な人格タイプが指定された場合、デフォルトで`stability`が使用されます



