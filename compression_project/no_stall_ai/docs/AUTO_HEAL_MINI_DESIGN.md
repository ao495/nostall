# AutoHealMini 設計仕様

## 概要

AutoHealMiniは、統合テスト結果を監視し、失敗パターンを検知して自動修正を試みる「自己修復システム」です。

## 目的

- 統合テストの失敗パターンを自動検知
- 失敗原因を分析して修正案を生成
- 修正を適用して再テストを実行
- "テスト→修復→再テスト"のループを自律実行

## アーキテクチャ

```
統合テスト実行
  ↓
結果分析（AutoHealMini）
  ├─ 失敗パターン検知
  ├─ 原因分析
  └─ 修正案生成
  ↓
修正適用
  ├─ 設定ファイル修正
  ├─ コード修正（将来的に）
  └─ 環境設定修正
  ↓
再テスト実行
  ↓
結果をPattern Registryに記録
```

## 主要機能

### 1. 失敗パターン検知

統合テスト結果から失敗パターンを抽出：

- **API接続エラー**: Commander APIが起動していない
- **認証エラー**: 認証情報が設定されていない
- **パッケージエラー**: テストパッケージが存在しない
- **タイムアウトエラー**: 実行時間が長すぎる
- **依存関係エラー**: 必要な依存パッケージが不足

### 2. 原因分析

失敗パターンに基づいて原因を分析：

```python
def analyze_failure(test_result: Dict[str, Any]) -> Dict[str, Any]:
    """
    失敗原因を分析
    
    Returns
    -------
    Dict[str, Any]
        原因分析結果
        {
            "error_type": "api_connection_error",
            "root_cause": "Commander API is not running",
            "suggested_fix": "Start Commander API: uvicorn no_stall.commander_api:app --host 0.0.0.0 --port 8000",
            "fix_priority": "high"
        }
    """
```

### 3. 修正案生成

原因に基づいて修正案を生成：

- **自動修正可能**: 設定ファイルの修正、環境変数の設定など
- **手動修正必要**: コード修正、外部サービスの設定など

### 4. 修正適用

自動修正可能な項目を適用：

- 環境変数の設定
- 設定ファイルの修正
- テストパッケージの作成
- 依存パッケージのインストール

### 5. 再テスト実行

修正後に再テストを実行：

```python
def auto_heal_loop(max_iterations: int = 3) -> Dict[str, Any]:
    """
    自動修復ループ
    
    Parameters
    ----------
    max_iterations : int
        最大試行回数
    
    Returns
    -------
    Dict[str, Any]
        修復結果
    """
    for iteration in range(max_iterations):
        # テスト実行
        test_result = run_integration_test()
        
        # 成功したら終了
        if test_result["success_rate"] == 100.0:
            return {"status": "healed", "iterations": iteration + 1}
        
        # 失敗パターンを分析
        failure_analysis = analyze_failures(test_result)
        
        # 修正を適用
        fixes_applied = apply_fixes(failure_analysis)
        
        # 修正が適用できなかったら終了
        if not fixes_applied:
            return {"status": "manual_fix_required", "analysis": failure_analysis}
    
    return {"status": "max_iterations_reached", "final_result": test_result}
```

## 実装計画

### Phase 1: 基本機能

1. **失敗パターン検知**
   - 統合テスト結果から失敗を抽出
   - エラーメッセージをパターンマッチング

2. **原因分析**
   - エラータイプの分類
   - 根本原因の特定

3. **修正案生成**
   - 修正手順の生成
   - 優先度の設定

### Phase 2: 自動修正

1. **環境変数設定**
   - 不足している環境変数の検出
   - 設定ファイルの自動生成

2. **テストパッケージ作成**
   - テストパッケージが存在しない場合の自動生成

3. **依存関係インストール**
   - 不足しているパッケージの自動インストール

### Phase 3: 学習統合

1. **Pattern Registry統合**
   - 失敗パターンをPattern Registryに記録
   - 成功した修正をGoodPatternとして登録

2. **修正履歴の管理**
   - 修正履歴を記録
   - 修正の効果を評価

## 統合テスト結果との連携

統合テスト結果から以下の情報を取得：

```json
{
  "total_tests": 6,
  "passed": 5,
  "failed": 1,
  "errors": 0,
  "success_rate": 83.33,
  "stability_index": 0.83,
  "test_results": [
    {
      "test_name": "Dashboard API",
      "status": "passed",
      "duration_ms": 123.45
    },
    {
      "test_name": "Package Check",
      "status": "failed",
      "error": "Test package not found",
      "duration_ms": 12.34
    }
  ]
}
```

AutoHealMiniは、この結果から：
1. `Package Check`が失敗していることを検知
2. エラーメッセージ「Test package not found」を分析
3. 修正案「`python scripts/create_test_package.py`を実行」を生成
4. 修正を適用（自動実行）
5. 再テストを実行

## 将来の拡張

- **コード修正**: AIを使用してコードの自動修正
- **設定最適化**: パフォーマンスに基づく設定の自動調整
- **予測的メンテナンス**: 失敗パターンから将来の問題を予測

## 参考

- [Factory Layer Documentation](./factory_layer.md)
- [Phase 1.5 Verification Guide](./PHASE_1_5_VERIFICATION_GUIDE.md)
- [Pattern Registry Documentation](../pattern_registry.json)



