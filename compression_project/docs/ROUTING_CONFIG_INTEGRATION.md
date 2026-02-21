# Routing Profiles 統合ガイド

## 概要

`routing_profiles.json` を Commander に統合するための修正案です。

## 修正箇所

### 1. `commander.py` のインポート追加

```python
# commander.py の先頭に追加
from .routing_config import get_routing_config
```

### 2. `run_clarify()` 関数の修正

```python
def run_clarify(text: str, retries: Optional[int] = None) -> Dict[str, Any]:
    """
    Clarify処理を実行
    
    Parameters
    ----------
    text : str
        入力テキスト
    retries : Optional[int]
        リトライ回数（None の場合は設定ファイルから取得）
    
    Returns
    -------
    Dict[str, Any]
        Clarify結果
    """
    # 設定ファイルから retry 回数を取得
    if retries is None:
        routing_config = get_routing_config()
        retries = routing_config.get_max_retries_clarify()
    
    # 以下、既存のコード...
```

### 3. `run_commit()` 関数の修正

```python
def run_commit(text: str, operation: str = "summarize", retries: Optional[int] = None) -> Dict[str, Any]:
    """
    Commit処理を実行
    
    Parameters
    ----------
    text : str
        入力テキスト
    operation : str
        操作名
    retries : Optional[int]
        リトライ回数（None の場合は設定ファイルから取得）
    
    Returns
    -------
    Dict[str, Any]
        Commit結果
    """
    # 設定ファイルから retry 回数を取得
    if retries is None:
        routing_config = get_routing_config()
        retries = routing_config.get_max_retries_commit()
    
    # 以下、既存のコード...
```

### 4. `select_clarify_mini()` と `select_commit_mini()` での weight 適用

```python
def select_clarify_mini() -> Optional[Dict[str, Any]]:
    """Clarify Miniを選択"""
    try:
        status_data = get_minis_status()
        # ... 既存のコード ...
        
        routing_config = get_routing_config()
        
        for mini in minis:
            abilities = mini.get("abilities", [])
            status = mini.get("status", "unknown")
            mini_id = mini.get("mini_id", "unknown")
            
            if "clarify" in abilities and status == "idle":
                score = mini.get("score", 0.0)
                load = mini.get("load", 0)
                
                # weight を適用
                adjusted_score = routing_config.apply_mini_weight(score, mini_id)
                
                candidates.append((mini, adjusted_score, load))
                logger.info(f"[SelectClarify] Found candidate: {mini_id}, score={score}, adjusted_score={adjusted_score}, load={load}")
        
        # ... 既存のコード ...
```

同様に `select_commit_mini()` でも weight を適用します。

### 5. `clarify_threshold` の使用（必要に応じて）

clarify を実行するかどうかの判定で使用する場合：

```python
def should_use_clarify(text: str) -> bool:
    """clarify を使用するかどうかを判定"""
    routing_config = get_routing_config()
    threshold = routing_config.get_clarify_threshold()
    
    # 簡易的な判定ロジック（実際の実装に応じて調整）
    # 例: テキストの長さや曖昧さに基づいて判定
    return some_condition(text, threshold)
```

## 設定ファイルの再読み込み

定期的に設定ファイルを再読み込みする場合：

```python
from .routing_config import reload_routing_config

# 定期的に再読み込み（例: 1分ごと）
def periodic_reload():
    reload_routing_config()
```

または、API エンドポイントから再読み込み：

```python
@app.post("/commander/reload-config")
async def reload_config():
    """設定ファイルを再読み込み"""
    reload_routing_config()
    return {"status": "ok", "message": "Config reloaded"}
```

## テスト方法

1. `routing_profiles.json` を編集
2. Commander を再起動、または `/commander/reload-config` を呼び出し
3. リクエストを送信して、設定が反映されているか確認

## 注意事項

- 設定ファイルの変更は Commander の再起動または明示的な再読み込みが必要
- weight の適用はスコア計算時にのみ影響（既存のロジックを壊さない）
- デフォルト値は設定ファイルが存在しない場合でも動作するように実装済み














