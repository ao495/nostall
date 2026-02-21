# Factory Layer 設計書

## 概要

NoStall Core（Clarify/Pattern学習）が生み出した成果物（Mini/CLI）を、自動で登録・テスト・公開・収益化する「Factory Layer」の設計。

## 三層アーキテクチャ

```
┌─────────────────────────────────────────────────────────┐
│  🧠 NoStall Core                                        │
│  Clarify / Pattern学習 / Commander                      │
│  「何を生み出すか」判断・設計する知能層                      │
└─────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────┐
│  ⚙️ Factory Layer（今回構築）                           │
│  「生まれた成果物を社会へ出す」自動処理層                      │
└─────────────────────────────────────────────────────────┘
                        ↓
┌─────────────────────────────────────────────────────────┐
│  💰 Revenue Loop                                        │
│  「得た利益を次の開発へ回す」持続層                          │
└─────────────────────────────────────────────────────────┘
```

---

## 第1層：登録・リリース自動化Mini群

### 1.1 TestPyPI/PyPI自動登録Mini

**役割**: Pythonパッケージの自動登録・公開

**機能**:
- `setup.cfg` / `pyproject.toml` の自動生成
- TestPyPIへの自動アップロード
- メール認証・APIトークン管理
- PyPI本番への昇格判定

**API設計**:
```python
class PyPIRegistryMini:
    def register_package(
        self,
        package_name: str,
        version: str,
        description: str,
        author: str,
        metadata: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        TestPyPI/PyPIにパッケージを登録
        """
        pass
    
    def promote_to_production(
        self,
        package_name: str,
        test_pypi_version: str
    ) -> Dict[str, Any]:
        """
        TestPyPI → PyPI本番への昇格
        """
        pass
```

**統合ポイント**:
- Commanderの`/api/factory/register_package`エンドポイント
- Pattern Registryから「リリース候補パターン」を抽出

---

### 1.2 GitHubReleaseMini

**役割**: GitHubリリースの自動生成・管理

**機能**:
- リリースノートの自動生成（CHANGELOG.mdから）
- タグ付け（semantic versioning）
- README.mdの自動更新
- リリースアセットの添付

**API設計**:
```python
class GitHubReleaseMini:
    def create_release(
        self,
        repo: str,
        version: str,
        changelog: str,
        assets: List[Path]
    ) -> Dict[str, Any]:
        """
        GitHubリリースを作成
        """
        pass
    
    def generate_changelog(
        self,
        repo: str,
        since_version: Optional[str] = None
    ) -> str:
        """
        CHANGELOGを自動生成
        """
        pass
```

**統合ポイント**:
- Commanderの`/api/factory/create_release`エンドポイント
- PyPIRegistryMiniと連携（PyPI登録 → GitHubRelease）

---

### 1.3 StripeMini拡張版

**役割**: 自動プラン登録・Webhook監視

**機能**:
- プラン自動登録（Free / Pro / Biz）
- Webhookイベントの監視・処理
- サブスクリプション管理
- 決済エラーハンドリング

**API設計**:
```python
class StripeRegistryMini:
    def register_product(
        self,
        product_name: str,
        description: str,
        pricing_tiers: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """
        Stripeに商品を登録
        """
        pass
    
    def setup_webhook(
        self,
        webhook_url: str,
        events: List[str]
    ) -> Dict[str, Any]:
        """
        Webhookを設定
        """
        pass
```

**統合ポイント**:
- Commanderの`/api/factory/register_product`エンドポイント
- SalesTrackerMiniと連携

---

## 第2層：テスト＆デプロイMini群

### 2.1 TestRunnerMini

**役割**: パッケージ単位でのテスト実行

**機能**:
- pytestの自動実行
- テスト結果をJSON出力
- カバレッジレポート生成
- 失敗時の自動再試行

**API設計**:
```python
class TestRunnerMini:
    def run_tests(
        self,
        package_path: Path,
        test_pattern: str = "test_*.py"
    ) -> Dict[str, Any]:
        """
        テストを実行して結果を返す
        """
        pass
```

**統合ポイント**:
- PyPIRegistryMiniの前段階で実行
- テスト失敗時は登録をブロック

---

### 2.2 PackageCheckerMini

**役割**: パッケージ整合性チェック

**機能**:
- 依存パッケージの整合性チェック
- README.mdの存在・形式チェック
- setup.cfg / pyproject.tomlの整合性チェック
- ライセンスファイルの確認

**API設計**:
```python
class PackageCheckerMini:
    def check_package(
        self,
        package_path: Path
    ) -> Dict[str, Any]:
        """
        パッケージの整合性をチェック
        """
        pass
```

**統合ポイント**:
- PyPIRegistryMiniの前段階で実行
- チェック失敗時は登録をブロック

---

### 2.3 AutoVersionMini

**役割**: バージョン自動increment

**機能**:
- 変更検知（git diff）
- セマンティックバージョニング（major/minor/patch）
- バージョン番号の自動更新
- CHANGELOG.mdの自動更新

**API設計**:
```python
class AutoVersionMini:
    def detect_changes(
        self,
        repo_path: Path,
        since_version: str
    ) -> Dict[str, Any]:
        """
        変更を検知してバージョンタイプを判定
        """
        pass
    
    def increment_version(
        self,
        current_version: str,
        change_type: str  # "major" | "minor" | "patch"
    ) -> str:
        """
        バージョンをincrement
        """
        pass
```

**統合ポイント**:
- GitHubReleaseMiniと連携
- PyPIRegistryMiniと連携

---

## 第3層：収益ループ統合Mini群

### 3.1 SalesTrackerMini

**役割**: 売上データの自動取得・可視化

**機能**:
- Stripe APIから売上を自動取得
- 売上データの可視化（ダッシュボード）
- 売上トレンド分析
- パターン学習ログへの統合

**API設計**:
```python
class SalesTrackerMini:
    def get_sales_data(
        self,
        start_date: datetime,
        end_date: datetime
    ) -> Dict[str, Any]:
        """
        Stripeから売上データを取得
        """
        pass
    
    def integrate_to_patterns(
        self,
        sales_data: Dict[str, Any]
    ) -> None:
        """
        売上データをパターン学習ログに統合
        """
        pass
```

**統合ポイント**:
- Pattern Registryと連携
- Commanderの`/api/factory/sales_dashboard`エンドポイント

---

### 3.2 FeedbackCollectorMini

**役割**: ユーザー評価・DL数の収集

**機能**:
- PyPIダウンロード数の取得
- GitHubスター数の取得
- ユーザーフィードバックの収集
- 評価データのパターン学習への統合

**API設計**:
```python
class FeedbackCollectorMini:
    def collect_feedback(
        self,
        package_name: str
    ) -> Dict[str, Any]:
        """
        フィードバックを収集
        """
        pass
```

**統合ポイント**:
- Pattern Registryと連携
- SalesTrackerMiniと連携

---

### 3.3 AutoReinvestMini

**役割**: 利益→API費用→開発再投資の循環

**機能**:
- 利益計算（売上 - コスト）
- API費用の自動支払い
- 開発再投資の自動配分
- 投資効果の追跡

**API設計**:
```python
class AutoReinvestMini:
    def calculate_profit(
        self,
        sales_data: Dict[str, Any],
        costs: Dict[str, Any]
    ) -> Dict[str, Any]:
        """
        利益を計算
        """
        pass
    
    def reinvest(
        self,
        profit: float,
        allocation: Dict[str, float]
    ) -> Dict[str, Any]:
        """
        利益を再投資
        """
        pass
```

**統合ポイント**:
- SalesTrackerMiniと連携
- Commanderの`/api/factory/reinvest`エンドポイント

---

## 統合フロー（最短ルート）

### 基本フロー

```
1. NoStall CoreがMini/CLIを生成
   ↓
2. TestRunnerMini + PackageCheckerMini（品質チェック）
   ↓
3. AutoVersionMini（バージョン更新）
   ↓
4. PyPIRegistryMini（TestPyPI登録）
   ↓
5. GitHubReleaseMini（リリース作成）
   ↓
6. PyPIRegistryMini（PyPI本番昇格）
   ↓
7. StripeRegistryMini（商品登録）
   ↓
8. SalesTrackerMini（売上追跡）
   ↓
9. AutoReinvestMini（再投資）
```

---

## Commander統合エンドポイント

### `/api/factory/register_package`
- TestPyPI/PyPIへの自動登録
- TestRunnerMini + PackageCheckerMiniを自動実行

### `/api/factory/create_release`
- GitHubリリースの自動生成
- AutoVersionMiniと連携

### `/api/factory/register_product`
- Stripeへの商品登録
- プラン自動設定

### `/api/factory/sales_dashboard`
- 売上データの可視化
- SalesTrackerMiniと連携

### `/api/factory/reinvest`
- 利益の再投資
- AutoReinvestMiniと連携

---

## パターン学習との統合

### GoodPatternから「リリース候補パターン」を抽出

```python
def extract_release_candidates(
    pattern_registry: PatternRegistry
) -> List[Dict[str, Any]]:
    """
    GoodPatternからリリース候補を抽出
    """
    good_patterns = pattern_registry.get_good_patterns()
    
    # リリース候補の条件
    candidates = [
        p for p in good_patterns
        if (
            p.get("success_rate", 0.0) >= 0.3 and
            p.get("execution_count", 0) >= 10 and
            "clarify" in str(p.get("step_sequence", [])).lower()
        )
    ]
    
    return candidates
```

---

## 実装優先順位

### Phase 1（最短ルート）
1. TestPyPI自動登録Mini
2. GitHubReleaseMini
3. Commander統合エンドポイント

### Phase 2
4. TestRunnerMini
5. PackageCheckerMini
6. AutoVersionMini

### Phase 3
7. StripeRegistryMini拡張
8. SalesTrackerMini
9. FeedbackCollectorMini
10. AutoReinvestMini

---

## 次のステップ

1. **Phase 1の実装開始**
   - TestPyPI自動登録Miniの実装
   - GitHubReleaseMiniの実装
   - Commander統合エンドポイントの追加

2. **パターン学習との統合**
   - GoodPatternからリリース候補を抽出する機能
   - リリース候補パターンの可視化

3. **テスト・検証**
   - 実際のMini/CLIでテスト
   - エラーハンドリングの確認



