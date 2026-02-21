# TestMini 実装状況

**作成日時**: 2025-12-07  
**目的**: TestMiniの現状と実装方針を整理

---

## ✅ 現状確認

### 存在するもの

| 名前 | 実装 | MiniBase継承 | FastAPIサービス | 状態 |
|------|------|-------------|----------------|------|
| `TesterMini` | ✅ あり | ❌ なし | ❌ なし | 通常クラス（スクリプト用） |
| `test_wave1_suite.py` | ✅ あり | ❌ なし | ❌ なし | スクリプト |
| `run_system_check.py` | ✅ あり | ❌ なし | ❌ なし | スクリプト |
| `VerificationRunner` | ✅ あり | ❌ なし | ❌ なし | Commander内部 |

### 存在しないもの

- ❌ `TestMini`（MiniBaseを継承したMini）
- ❌ `no_stall/minis/test_mini/` ディレクトリ
- ❌ TestMiniのFastAPIサービス

---

## 🎯 結論

**「TestMiniがあった気がする」→ その通り。名前は出たが実体は未実装。**

`TesterMini`クラスは存在するが、**MiniBaseを継承していない通常のクラス**で、FastAPIサービスとして動作していない。

---

## 💡 実装すべき理由

### 1. Commander の負担が減る
- 現在、Commanderが「本番タスクもテストも」全部抱えている
- TestMiniに分離すると機能が明確になる

### 2. 第三形態の循環構造に合う
- 解析Mini、監視Mini、修復Mini と同様に
- 「品質保証Mini（TestMini）」があると機能が分離される

### 3. 自動PDCAに直結する
- TestMini → PatternRegistry → GFlowNetPolicy
- という循環が自然に回る
- **自律改善OS**として重要

---

## 🚀 実装方針

### オプションA: TestMini を正式に作成（推奨）

**構造**:
```
no_stall/minis/test_mini/
    test_core.py      # TestMiniクラス（MiniBase継承）
    service.py        # FastAPIサービス
```

**役割**:
- `intent="run_test"` を処理
- Commanderに複数Miniへのルーティングを依頼
- 結果の正否を解析
- Self-Correctを補助
- Pattern Registryに反映
- ReportMiniに返す

**実装時間**: 15-20分

---

### オプションB: 今のスクリプト方式で続ける

**メリット**:
- 既存の実装をそのまま使える
- 追加実装が不要

**デメリット**:
- Commanderの負担が大きい
- 第三形態の循環構造に合わない
- 自動PDCAに直結しない

---

### オプションC: GitHub系のテストだけMini化する

**構造**:
- GitHub最適化タスクのテストのみTestMini化
- 他のテストはスクリプト方式のまま

**メリット**:
- 部分的にMini化できる
- 実装時間が短い（10分程度）

**デメリット**:
- 統一性がない
- 将来的に全部Mini化する必要がある

---

### オプションD: 第四形態の布石として「Self-Improve Mini + TestMini」同時に作る

**構造**:
- TestMini: テスト実行
- SelfImproveMini: 自己改善（TestMiniの結果を元に改善）

**メリット**:
- 第四形態への準備が整う
- 完全な自律改善サイクルが完成

**デメリット**:
- 実装時間が長い（30-40分）
- 複雑度が高い

---

## 🎯 推奨: **オプションA（TestMiniを正式に作成）**

**理由**:
1. 第三形態の構造に合う
2. 実装時間が短い（15-20分）
3. 自動PDCAに直結する
4. Commanderの負担が減る

---

## 📋 実装内容（オプションAの場合）

### 1. TestMini クラス（MiniBase継承）

```python
class TestMini(MiniBase):
    def __init__(self, ...):
        super().__init__(...)
    
    def execute_task(self, task: str, params: Dict[str, Any]) -> Dict[str, Any]:
        if task == "run_test":
            return self._run_test(params)
        ...
    
    def _run_test(self, params: Dict[str, Any]) -> Dict[str, Any]:
        # テストケースを取得
        # Commanderにルーティングを依頼
        # 結果を解析
        # Pattern Registryに反映
        ...
```

### 2. FastAPIサービス

```python
@app.post("/zero_token/execute")
async def zero_token_execute(request: ZeroTokenRequest):
    if request.intent == "run_test":
        # テスト実行
    ...
```

### 3. commander_config.json に追加

```json
{
  "TestMini": {
    "port": 8315,
    "start_cmd": "python -m uvicorn no_stall.minis.test_mini.service:app --host 127.0.0.1 --port 8315"
  }
}
```

---

## 🔥 次のステップ

1. **GitHub最適化タスクの動作確認**（現在の優先事項）
2. **TestMiniの実装**（次のステップ）

---

*TestMiniの実装は、GitHub最適化タスクの動作確認後に進めることを推奨します。*




