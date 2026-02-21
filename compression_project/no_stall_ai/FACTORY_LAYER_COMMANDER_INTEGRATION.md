# Factory Layer Commander統合仕様

## 概要

Factory Layer（TestPyPI/GitHubRelease）をCommander API経由で呼び出せるようにする統合仕様。

---

## APIエンドポイント設計

### 1. `/api/factory/register` - パッケージ登録

**目的**: TestPyPI/PyPIへの自動登録

**メソッド**: `POST`

**リクエストボディ**:
```json
{
  "package_name": "nostall-clarify-tool",
  "package_path": "./no_stall_ai",
  "version": "1.0.0",
  "description": "NoStall Clarify Tool - AI-powered clarification system",
  "author": "NoStall Team",
  "author_email": "team@nostall.ai",
  "repository_url": "https://github.com/nostall/nostall-cli",
  "target": "testpypi",  // "testpypi" | "pypi"
  "skip_tests": false,
  "metadata": {
    "keywords": ["ai", "clarify", "automation"],
    "classifiers": [
      "Development Status :: 4 - Beta",
      "Intended Audience :: Developers"
    ]
  }
}
```

**レスポンス**:
```json
{
  "status": "ok",
  "message": "Package registered successfully",
  "package_name": "nostall-clarify-tool",
  "version": "1.0.0",
  "testpypi_url": "https://test.pypi.org/project/nostall-clarify-tool/1.0.0/",
  "pypi_url": null,
  "uploaded_at": "2024-01-15T10:30:00Z",
  "pattern_log": {
    "pattern_hash": "abc123...",
    "success": true,
    "execution_time_ms": 1234
  }
}
```

**エラーレスポンス**:
```json
{
  "status": "error",
  "message": "Test execution failed",
  "error_type": "test_failure",
  "details": {
    "test_results": {...},
    "failed_tests": ["test_clarify_basic", "test_pattern_extraction"]
  }
}
```

---

### 2. `/api/factory/release` - GitHubリリース作成

**目的**: GitHubリリースの自動生成

**メソッド**: `POST`

**リクエストボディ**:
```json
{
  "repository": "nostall/nostall-cli",
  "version": "1.0.0",
  "tag_name": "v1.0.0",
  "release_title": "NoStall CLI v1.0.0 - Clarify特化AI",
  "changelog": "auto",  // "auto" | "manual" | null
  "changelog_content": null,  // changelog="manual"の場合に使用
  "target_commitish": "main",
  "prerelease": false,
  "draft": false,
  "assets": [
    {
      "path": "./dist/nostall-cli-1.0.0.tar.gz",
      "label": "Source Distribution"
    },
    {
      "path": "./dist/nostall_cli-1.0.0-py3-none-any.whl",
      "label": "Wheel Distribution"
    }
  ],
  "auto_increment_version": true
}
```

**レスポンス**:
```json
{
  "status": "ok",
  "message": "Release created successfully",
  "release_id": 123456,
  "release_url": "https://github.com/nostall/nostall-cli/releases/tag/v1.0.0",
  "tag_name": "v1.0.0",
  "version": "1.0.0",
  "created_at": "2024-01-15T10:35:00Z",
  "pattern_log": {
    "pattern_hash": "def456...",
    "success": true,
    "execution_time_ms": 2345
  }
}
```

**エラーレスポンス**:
```json
{
  "status": "error",
  "message": "Failed to create release",
  "error_type": "github_api_error",
  "details": {
    "github_error": "Tag already exists",
    "suggestion": "Use auto_increment_version=true or specify a different tag_name"
  }
}
```

---

### 3. `/api/factory/register_and_release` - 一括登録・リリース

**目的**: パッケージ登録とGitHubリリースを一括実行

**メソッド**: `POST`

**リクエストボディ**:
```json
{
  "package": {
    "package_name": "nostall-clarify-tool",
    "package_path": "./no_stall_ai",
    "version": "1.0.0",
    "description": "NoStall Clarify Tool",
    "author": "NoStall Team",
    "target": "testpypi"
  },
  "release": {
    "repository": "nostall/nostall-cli",
    "tag_name": "v1.0.0",
    "release_title": "NoStall CLI v1.0.0",
    "changelog": "auto",
    "prerelease": false
  },
  "options": {
    "skip_tests": false,
    "auto_increment_version": true,
    "promote_to_pypi": false  // TestPyPI → PyPI本番への昇格
  }
}
```

**レスポンス**:
```json
{
  "status": "ok",
  "message": "Package registered and release created",
  "package": {
    "package_name": "nostall-clarify-tool",
    "version": "1.0.0",
    "testpypi_url": "https://test.pypi.org/project/nostall-clarify-tool/1.0.0/"
  },
  "release": {
    "release_id": 123456,
    "release_url": "https://github.com/nostall/nostall-cli/releases/tag/v1.0.0",
    "tag_name": "v1.0.0"
  },
  "pattern_log": {
    "pattern_hash": "ghi789...",
    "success": true,
    "execution_time_ms": 4567
  }
}
```

---

### 4. `/api/factory/status` - 登録・リリース状態確認

**目的**: パッケージ・リリースの状態を確認

**メソッド**: `GET`

**クエリパラメータ**:
- `package_name`: パッケージ名（オプション）
- `repository`: リポジトリ名（オプション）
- `version`: バージョン（オプション）

**レスポンス**:
```json
{
  "status": "ok",
  "packages": [
    {
      "package_name": "nostall-clarify-tool",
      "versions": ["1.0.0", "0.9.0"],
      "latest_version": "1.0.0",
      "testpypi_url": "https://test.pypi.org/project/nostall-clarify-tool/",
      "pypi_url": null,
      "registered_at": "2024-01-15T10:30:00Z"
    }
  ],
  "releases": [
    {
      "repository": "nostall/nostall-cli",
      "tag_name": "v1.0.0",
      "version": "1.0.0",
      "release_url": "https://github.com/nostall/nostall-cli/releases/tag/v1.0.0",
      "created_at": "2024-01-15T10:35:00Z"
    }
  ]
}
```

---

## パターン学習との統合

### パターンログの記録

Factory Layerの実行結果をPattern Registryに記録：

```python
def log_factory_pattern(
    pattern_registry: PatternRegistry,
    operation: str,  # "register" | "release" | "register_and_release"
    result: Dict[str, Any],
    metadata: Dict[str, Any]
) -> str:
    """
    Factory Layerの実行結果をパターンとして記録
    
    Returns
    -------
    str
        パターンハッシュ
    """
    # パターンシーケンスを構築
    step_sequence = [
        {
            "step": "factory",
            "operation": operation,
            "package_name": metadata.get("package_name"),
            "version": metadata.get("version"),
            "repository": metadata.get("repository")
        }
    ]
    
    # 成功/失敗を判定
    success = result.get("status") == "ok"
    
    # パターンを登録
    pattern_hash = pattern_registry.register_pattern(
        step_sequence=step_sequence,
        success=success,
        execution_time_ms=result.get("execution_time_ms", 0),
        metadata={
            "factory_operation": operation,
            "package_name": metadata.get("package_name"),
            "version": metadata.get("version"),
            **metadata
        }
    )
    
    return pattern_hash
```

### GoodPatternからリリース候補を抽出

```python
def extract_release_candidates(
    pattern_registry: PatternRegistry,
    min_success_rate: float = 0.3,
    min_execution_count: int = 10
) -> List[Dict[str, Any]]:
    """
    GoodPatternからリリース候補を抽出
    
    Parameters
    ----------
    pattern_registry : PatternRegistry
        パターンレジストリ
    min_success_rate : float
        最小成功率（デフォルト: 0.3）
    min_execution_count : int
        最小実行回数（デフォルト: 10）
    
    Returns
    -------
    List[Dict[str, Any]]
        リリース候補パターンのリスト
    """
    good_patterns = pattern_registry.get_good_patterns()
    
    candidates = []
    for pattern in good_patterns:
        success_rate = pattern.get("success_rate", 0.0)
        execution_count = pattern.get("execution_count", 0)
        
        if success_rate >= min_success_rate and execution_count >= min_execution_count:
            # Factory操作を含むパターンを抽出
            step_sequence = pattern.get("step_sequence", [])
            if any(
                step.get("step") == "factory" 
                for step in step_sequence
            ):
                candidates.append({
                    "pattern_hash": pattern.get("pattern_hash"),
                    "success_rate": success_rate,
                    "execution_count": execution_count,
                    "package_name": pattern.get("metadata", {}).get("package_name"),
                    "version": pattern.get("metadata", {}).get("version"),
                    "last_executed": pattern.get("last_executed")
                })
    
    # 成功率と実行回数でソート
    candidates.sort(
        key=lambda x: (x["success_rate"], x["execution_count"]),
        reverse=True
    )
    
    return candidates
```

---

## エラーハンドリング

### エラータイプ

1. **`test_failure`**: テスト実行失敗
2. **`package_check_failure`**: パッケージ整合性チェック失敗
3. **`pypi_upload_error`**: PyPIアップロードエラー
4. **`github_api_error`**: GitHub APIエラー
5. **`version_conflict`**: バージョン競合
6. **`authentication_error`**: 認証エラー

### エラーレスポンス形式

```json
{
  "status": "error",
  "message": "Error description",
  "error_type": "test_failure",
  "error_code": "TEST_FAILED",
  "details": {
    "specific_error_info": "..."
  },
  "suggestion": "Optional suggestion for resolution",
  "retryable": true
}
```

---

## 実装ファイル構成

```
no_stall_ai/
├── no_stall/
│   ├── factory/
│   │   ├── __init__.py
│   │   ├── factory_hub.py          # Factory Hub（統括）
│   │   ├── testpypi_mini.py         # TestPyPI登録Mini
│   │   ├── github_release_mini.py  # GitHubリリースMini
│   │   └── package_checker.py      # パッケージチェッカー
│   └── commander_api.py            # Commander API（統合エンドポイント追加）
└── FACTORY_LAYER_DESIGN.md
```

---

## 実装順序

### Phase 1-1: コア機能実装
1. `testpypi_mini.py` - TestPyPI登録機能
2. `github_release_mini.py` - GitHubリリース機能
3. `factory_hub.py` - Factory Hub統括

### Phase 1-2: Commander統合
4. `commander_api.py`にエンドポイント追加
5. パターン学習との統合
6. エラーハンドリング実装

### Phase 1-3: テスト・検証
7. 実際のMini/CLIでテスト
8. エラーハンドリングの確認
9. パターン学習の動作確認

---

## 環境変数・設定

### TestPyPI/PyPI認証
```bash
# .env または環境変数
TESTPYPI_USERNAME=your_testpypi_username
TESTPYPI_PASSWORD=your_testpypi_password
PYPI_USERNAME=your_pypi_username
PYPI_PASSWORD=your_pypi_password
```

### GitHub認証
```bash
GITHUB_TOKEN=your_github_token
GITHUB_REPOSITORY=nostall/nostall-cli
```

### Factory設定
```json
{
  "factory": {
    "default_target": "testpypi",
    "auto_increment_version": true,
    "skip_tests": false,
    "min_success_rate": 0.3,
    "min_execution_count": 10
  }
}
```

---

## 次のステップ

1. **Phase 1-1の実装開始**
   - `testpypi_mini.py`の実装
   - `github_release_mini.py`の実装
   - `factory_hub.py`の実装

2. **Commander統合**
   - `commander_api.py`にエンドポイント追加
   - パターン学習との統合

3. **テスト・検証**
   - 実際のMini/CLIでテスト
   - エラーハンドリングの確認



