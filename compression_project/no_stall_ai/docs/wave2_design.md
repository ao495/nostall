# 第2波設計書：NoStall AI OS 進化計画

## 概要

第2波は NoStall を「AI OS」に進化させる3つの柱を実装する。

1. **HSA（Hierarchical Sparse Attention）** - 長期記憶 OS 化
2. **ZeroToken 通信 v2（Latent直結）** - 通信コストほぼゼロ化
3. **GFlowNet + ToT（探索）** - 最良解探索の AI 化

---

## 1. HSA（Hierarchical Sparse Attention）- 長期記憶 OS 化

### 設計思想

NoStall の既存ログ（Loop Logs, Pattern Logs, Experience Data）を階層的に管理し、
Commander が長期記憶に基づいて判断できるようにする。

### 階層構造

```
┌─────────────────────────────────────┐
│  上層：メタ記憶（Meta Memory）        │
│  - Mini パフォーマンストレンド        │
│  - Pattern 寿命・衰退パターン         │
│  - OS 全体の成長曲線                 │
└─────────────────────────────────────┘
           ↓
┌─────────────────────────────────────┐
│  中層：集約記憶（Aggregated Memory） │
│  - 日次/週次タスクサマリ              │
│  - Pattern 統計（採用・破棄・転移）   │
│  - タスクタイプ別の成功率トレンド     │
└─────────────────────────────────────┘
           ↓
┌─────────────────────────────────────┐
│  下層：詳細記憶（Detailed Memory）    │
│  - 個別ループログ                    │
│  - ステップごとの実行履歴             │
│  - Self-Check 結果                   │
└─────────────────────────────────────┘
```

### クラス構成

```python
# no_stall/hsa_memory.py

class HSAMemory:
    """
    Hierarchical Sparse Attention Memory
    
    階層的スパースアテンション記憶システム
    """
    
    def __init__(self):
        self.lower_layer = DetailedMemory()  # 下層：詳細記憶
        self.middle_layer = AggregatedMemory()  # 中層：集約記憶
        self.upper_layer = MetaMemory()  # 上層：メタ記憶
    
    def query(self, query: Dict[str, Any]) -> Dict[str, Any]:
        """
        階層的にクエリを実行
        
        1. 上層でメタ情報を取得
        2. 中層で集約情報を取得
        3. 下層で詳細情報を取得（必要に応じて）
        """
        pass
    
    def update(self, event: Dict[str, Any]) -> None:
        """
        階層的に記憶を更新
        
        1. 下層に詳細を記録
        2. 中層を集約更新
        3. 上層をメタ更新
        """
        pass


class DetailedMemory:
    """
    下層：詳細記憶
    
    個別ループログ、ステップ履歴、Self-Check 結果
    """
    
    def store_loop(self, loop_data: Dict[str, Any]) -> None:
        """ループログを保存"""
        pass
    
    def get_recent_loops(self, task_type: str, limit: int = 100) -> List[Dict[str, Any]]:
        """最近のループを取得"""
        pass


class AggregatedMemory:
    """
    中層：集約記憶
    
    日次/週次サマリ、Pattern 統計、タスクタイプ別統計
    """
    
    def aggregate_daily(self, date: str) -> Dict[str, Any]:
        """日次サマリを生成"""
        pass
    
    def aggregate_weekly(self, week: str) -> Dict[str, Any]:
        """週次サマリを生成"""
        pass
    
    def get_pattern_stats(self, pattern_hash: str) -> Dict[str, Any]:
        """パターン統計を取得"""
        pass


class MetaMemory:
    """
    上層：メタ記憶
    
    Mini パフォーマンストレンド、Pattern 寿命、OS 成長曲線
    """
    
    def get_mini_trend(self, mini_name: str, days: int = 30) -> Dict[str, Any]:
        """Mini のパフォーマンストレンドを取得"""
        pass
    
    def get_pattern_lifespan(self, pattern_hash: str) -> Dict[str, Any]:
        """パターンの寿命情報を取得"""
        pass
    
    def get_os_growth_curve(self, metric: str) -> List[float]:
        """OS 全体の成長曲線を取得"""
        pass
```

### 統合ポイント

- `Commander` の判断時に HSA を参照
- `ReActPlanner` が過去の成功パターンを HSA から取得
- `MiniScorer` が Mini の長期トレンドを HSA から取得
- `PatternRegistry` がパターンの寿命を HSA から取得

---

## 2. ZeroToken 通信 v2（Latent直結）- 通信コストほぼゼロ化

### 設計思想

現在の Zero-Token 通信（記号ベース）をさらに進化させ、
Latent 表現（意味ID + 短トークン）に圧縮し、将来的には hidden state / KV-cache を直接転送。

### 通信プロトコル進化

```
現在（v1）:
  Natural Language → Symbolic JSON → Mini

v2（段階1）:
  Natural Language → Symbolic JSON → Latent ID + Short Tokens → Mini

v2（段階2・将来）:
  Natural Language → Hidden State / KV-Cache → Mini (直接転送)
```

### クラス構成

```python
# no_stall/zero_token_v2.py

class LatentEncoder:
    """
    Latent エンコーダー
    
    記号 → ID → 短トークン に圧縮
    """
    
    def __init__(self):
        self.symbol_to_id: Dict[str, int] = {}
        self.id_to_symbol: Dict[int, str] = {}
        self.compression_ratio = 0.1  # 10%に圧縮
    
    def encode(self, symbolic_json: Dict[str, Any]) -> Dict[str, Any]:
        """
        記号JSONをLatent表現にエンコード
        
        Returns
        -------
        Dict[str, Any]
            {
                "latent_ids": [1, 2, 3, ...],
                "short_tokens": ["op", "intent", ...],
                "compression_ratio": 0.1,
            }
        """
        pass
    
    def decode(self, latent_data: Dict[str, Any]) -> Dict[str, Any]:
        """
        Latent表現を記号JSONにデコード
        """
        pass


class ZeroTokenRouterV2:
    """
    Zero-Token Router v2
    
    Latent 通信を使用したルーティング
    """
    
    def __init__(self):
        self.encoder = LatentEncoder()
        self.router = ZeroTokenRouter()  # v1 を継承
    
    def route_latent(self, latent_request: Dict[str, Any]) -> Dict[str, Any]:
        """
        Latent リクエストをルーティング
        
        1. Latent をデコード
        2. v1 Router でルーティング
        3. レスポンスを Latent にエンコード
        """
        pass


class HiddenStateTransfer:
    """
    Hidden State / KV-Cache 転送（将来実装）
    
    ローカルLLMの hidden state を直接転送
    """
    
    def transfer_hidden_state(
        self,
        source_mini: str,
        target_mini: str,
        hidden_state: Any,
    ) -> None:
        """
        Hidden State を転送
        
        将来的にローカルLLM間で直接転送
        """
        pass
```

### 統合ポイント

- `ZeroTokenRouter` を v2 に拡張
- Mini の `/zero_token/execute` エンドポイントを Latent 対応
- 通信コストの削減率を計測・可視化

---

## 3. GFlowNet + ToT（探索）- 最良解探索の AI 化

### 設計思想

第1波の並列実行機構を「Tree of Thoughts の枝」と見なし、
GFlowNet で高スコアのルートを多くサンプリングする。

### 探索フロー

```
Task Input
    ↓
[ReActPlanner] 計画生成
    ↓
[GFlowNet] 並列探索開始
    ├─ Branch 1: Mini A → Mini B → Mini C
    ├─ Branch 2: Mini A → Mini D → Mini E
    └─ Branch 3: Mini A → Mini B → Mini F
    ↓
[Scorer] 各ブランチをスコアリング
    - 成功率
    - Pattern 使用率
    - ステップ数
    - Self-Correct 発動回数
    ↓
[GFlowNet] 高スコアブランチを優先サンプリング
    ↓
[Commander] 最良解を選択して実行
```

### クラス構成

```python
# no_stall/gflownet_explorer.py

class TreeOfThoughtsBranch:
    """
    Tree of Thoughts の枝
    
    並列実行される探索パス
    """
    
    def __init__(self, branch_id: str, plan: Plan):
        self.branch_id = branch_id
        self.plan = plan
        self.execution_history: List[Dict[str, Any]] = []
        self.score: float = 0.0
        self.status: str = "running"  # running, success, failed


class GFlowNetExplorer:
    """
    GFlowNet + Tree of Thoughts 探索器
    
    並列探索を実行し、高スコアルートを優先サンプリング
    """
    
    def __init__(self):
        self.branches: List[TreeOfThoughtsBranch] = []
        self.sampling_temperature = 1.0
    
    def explore(
        self,
        task_type: str,
        target: str,
        metadata: Dict[str, Any],
        num_branches: int = 3,
    ) -> List[TreeOfThoughtsBranch]:
        """
        並列探索を実行
        
        Parameters
        ----------
        task_type : str
            タスクタイプ
        target : str
            ターゲット
        metadata : Dict[str, Any]
            メタデータ
        num_branches : int
            探索ブランチ数
        
        Returns
        -------
        List[TreeOfThoughtsBranch]
            探索結果のブランチリスト
        """
        # 1. ReActPlanner で複数の計画候補を生成
        plans = self._generate_plan_candidates(task_type, target, metadata, num_branches)
        
        # 2. 各計画を並列実行
        branches = []
        for plan in plans:
            branch = TreeOfThoughtsBranch(
                branch_id=f"branch_{len(branches)}",
                plan=plan,
            )
            branches.append(branch)
            self._execute_branch_async(branch)
        
        # 3. 実行結果をスコアリング
        scored_branches = self._score_branches(branches)
        
        # 4. GFlowNet でサンプリング
        sampled_branches = self._sample_with_gflownet(scored_branches)
        
        return sampled_branches
    
    def _generate_plan_candidates(
        self,
        task_type: str,
        target: str,
        metadata: Dict[str, Any],
        num_candidates: int,
    ) -> List[Plan]:
        """
        複数の計画候補を生成
        
        ReActPlanner を複数回呼び出して多様な計画を生成
        """
        pass
    
    def _execute_branch_async(self, branch: TreeOfThoughtsBranch) -> None:
        """
        ブランチを非同期実行
        """
        pass
    
    def _score_branches(
        self,
        branches: List[TreeOfThoughtsBranch],
    ) -> List[TreeOfThoughtsBranch]:
        """
        ブランチをスコアリング
        
        スコア = (
            w1 * success_rate +
            w2 * pattern_usage_rate +
            w3 * (1 / step_count) +
            w4 * self_correct_score
        )
        """
        pass
    
    def _sample_with_gflownet(
        self,
        branches: List[TreeOfThoughtsBranch],
    ) -> List[TreeOfThoughtsBranch]:
        """
        GFlowNet で高スコアブランチを優先サンプリング
        
        スコアに基づいて確率的にサンプリング
        """
        pass
```

### 統合ポイント

- `ZeroTokenRouter` の並列実行機能を拡張
- `ReActPlanner` で複数の計画候補を生成
- `MiniScorer` でブランチスコアリング
- 探索結果を Pattern Registry に反映

---

## 4. 第2波統合アーキテクチャ

### 統合フロー

```
User Request
    ↓
[Commander]
    ↓
[HSA Memory] 長期記憶を参照
    - Mini トレンド
    - Pattern 寿命
    - 過去の成功パターン
    ↓
[ReActPlanner] 計画生成（HSA を参照）
    ↓
[GFlowNet Explorer] 並列探索
    ├─ Branch 1 (Latent通信)
    ├─ Branch 2 (Latent通信)
    └─ Branch 3 (Latent通信)
    ↓
[Commander] 最良解を選択
    ↓
[ZeroTokenRouter v2] Latent通信で実行
    ↓
[HSA Memory] 結果を記憶
    ↓
Result
```

### 統合クラス

```python
# no_stall/commander_wave2.py

class CommanderWave2:
    """
    第2波統合 Commander
    
    HSA + ZeroToken v2 + GFlowNet/ToT を統合
    """
    
    def __init__(self):
        self.hsa_memory = HSAMemory()
        self.zero_token_router_v2 = ZeroTokenRouterV2()
        self.gflownet_explorer = GFlowNetExplorer()
        self.react_planner = ReActPlanner()
    
    def execute_with_wave2(
        self,
        request: ZeroTokenRequest,
    ) -> Dict[str, Any]:
        """
        第2波機能を統合した実行
        
        1. HSA から長期記憶を参照
        2. ReActPlanner で計画生成（HSA を参照）
        3. GFlowNet で並列探索
        4. ZeroToken v2 で Latent通信実行
        5. HSA に結果を記憶
        """
        pass
```

---

## 実装順序

1. **HSA（長期記憶）** - Foundation
2. **ZeroToken v2（Latent通信）** - Communication Layer
3. **GFlowNet + ToT（探索）** - Optimization Layer

各フェーズで既存システムとの統合を確認しながら進める。

---

## 期待される効果

### HSA 実装後
- Pattern 寿命が延びる
- ReAct Planner の文脈保持が安定
- Commander が過去の成長を参照

### ZeroToken v2 実装後
- 通信コストが100～1000倍削減
- ルーティングが超高速化
- ローカルLLMでもOSの神経回路が成立

### GFlowNet + ToT 実装後
- 複雑タスクの成功率が劇的に向上
- パターン進化が爆速化
- OS全体が「探索して最適化する能力」を獲得

---

## 次のステップ

1. HSA の詳細設計と実装
2. ZeroToken v2 の詳細設計と実装
3. GFlowNet + ToT の詳細設計と実装
4. 統合テストとパフォーマンス測定




