# 第2層設計（Layer 2 Design）実装完了

## 概要

「始まり→終わりを詰まらせない設計」（第1層）の上に構築される、
**「途中・失敗・ズレ」を前提にした設計**。

## 実装内容

### ✅ ① ズレ設計（Deviation Design）

**想定どおり進まないこと自体を前提にする設計**

- **実装**: `deviation_handler.py`
- **機能**:
  - ズレ検出 → ログ記録
  - 自動修正 ❌（ズレは失敗じゃなく「イベント」）
  - ズレた事実を固定して次の分岐へ

**APIエンドポイント**:
- `POST /api/factory/deviation/detect` - ズレを検出して記録
- `GET /api/factory/deviation/stats` - ズレ統計を取得

**ズレの種類**:
- `design_implementation` - 設計と実装のズレ
- `model_response` - モデルの回答が想定外
- `goal_interpretation` - ゴールの解釈がブレ
- `execution_path` - 実行パスのズレ
- `expected_outcome` - 期待結果とのズレ

---

### ✅ ② 疲労設計（Cognitive Load Design）

**判断回数を設計で削る**

- **実装**: `cognitive_load_handler.py`
- **機能**:
  - Yes/Noで終わる判断しか要求しない
  - 「保留」という正式ルートを用意
  - 再開が前提の設計

**APIエンドポイント**:
- `POST /api/factory/decision/create` - 判断を要求
- `POST /api/factory/decision/defer` - 判断を保留
- `POST /api/factory/decision/resolve` - 判断を解決
- `GET /api/factory/decision/pending` - 保留中の判断を取得

**判断の種類**:
- `yes_no` - Yes/Noのみ
- `select_one` - 1つ選択（最大3択）
- `defer` - 保留

---

### ✅ ③ 責任分離設計（Responsibility Design）

**誰も"全部の責任"を持たない設計**

- **実装**: `responsibility_handler.py`
- **機能**:
  - モデル：考える・提案する
  - NoStall：止める・進める・配置を変える
  - 人間：最終決定（必要な時だけ）

**APIエンドポイント**:
- `POST /api/factory/responsibility/model` - モデルに考える・提案させる
- `POST /api/factory/responsibility/nostall` - NoStallに制御させる
- `POST /api/factory/responsibility/human` - 人間に最終決定させる
- `GET /api/factory/responsibility/summary/{task_id}` - 責任分離サマリーを取得

---

### ✅ ④ 観測設計（Observability Design）

**「動いているか」ではなく「どこが弱いか」を見る設計**

- **実装**: `observability_handler.py`
- **機能**:
  - STOP理由の偏りを記録
  - 粒度再調整の頻度を記録
  - 同じCPでの停滞回数を記録
  - 役割×モデルの相性劣化を記録
  - ログは監視じゃなく"進化材料"

**APIエンドポイント**:
- `POST /api/factory/observability/stop-reason` - STOP理由を記録
- `GET /api/factory/observability/weak-points` - 弱いポイントを分析
- `POST /api/factory/observability/export` - 進化材料をエクスポート

**観測項目**:
- 上位STOP理由（上位3つ）
- 粒度再調整頻度（最近7日間）
- 停滞が多いチェックポイント（上位3つ）
- 相性が悪い役割×モデル（成功率50%未満）

---

### ✅ ⑤ 終了設計（Exit Design）

**「やめる」が失敗にならない設計**

- **実装**: `exit_handler.py`
- **機能**:
  - 正常終了（ゴール達成）
  - 健全終了（今回は無理と判断）
  - 一時終了（保留）
  - 全部"成功扱い"

**APIエンドポイント**:
- `POST /api/factory/exit` - 終了を記録

**終了の種類**:
- `success` - 正常終了（ゴール達成）
- `healthy` - 健全終了（今回は無理と判断）
- `temporary` - 一時終了（保留）

---

## 全体像

```
進行設計（第1層 - できてる）
 ├─ ズレ設計 ✅
 ├─ 疲労設計 ✅
 ├─ 責任分離 ✅
 ├─ 観測設計 ✅
 └─ 終了設計 ✅
```

## 設計思想

> **良い設計は、
> 始まりから終わりまでを描くことじゃない**
> **"途中で起きる全部"を扱えること**

### 実現されること

- ✅ 「最後まで詰まらない」だけじゃなく
- ✅ 「途中で壊れない」
- ✅ 「無理をしない」
- ✅ 「続けられる」

---

## 使い方

### ズレが起きた時

```python
# ズレを検出して記録
result = deviation_handler.detect_deviation(
    DeviationType.MODEL_RESPONSE,
    expected="コード生成",
    actual="エラーメッセージ",
    next_branch="retry_with_clarification"
)
# → 次の分岐へ進む（失敗ではない）
```

### 判断が必要な時

```python
# Yes/No判断を要求
decision = cognitive_load_handler.create_decision(
    decision_id="task_123",
    question="この実装で進めますか？",
    decision_type=DecisionType.YES_NO
)

# 保留も可能
cognitive_load_handler.defer_decision("task_123", "後で確認")
```

### 終了する時

```python
# 健全終了（今回は無理と判断）
exit_handler.exit_healthy(
    task_id="task_123",
    reason="リソース不足のため今回は見送り"
)
# → 成功扱い
```

---

---

### ✅ ⑥ 粒度設計（Granularity Design）

**粒度は「判断が1つで済む大きさ」**

- **実装**: `granularity_handler.py`
- **機能**:
  - 粒度 = 「1判断・1成果・1セッション」
  - 30〜90分で到達できる
  - 成果物が1つだけある
  - 失敗しても"位置"が確定する
  - CPは5前後が最強

**APIエンドポイント**:
- `POST /api/factory/granularity/create` - タスクのチェックポイントを作成
- `POST /api/factory/granularity/start` - チェックポイントを開始
- `POST /api/factory/granularity/complete` - チェックポイントを完了（Yes/No/保留）
- `POST /api/factory/granularity/position` - チェックポイントの位置を記録（失敗時）
- `GET /api/factory/granularity/status/{task_id}` - タスクの状態を取得

**推奨チェックポイントテンプレート**:
- CP0: スタート（設計） - 目的、やらないこと、制約
- CP1: 構造 - モジュール分割、データの流れ、境界
- CP2: 最小動作 - 1ルート通る、ダミーOK
- CP3: 失敗系 - エラー1つ通す、巻き取り確認
- CP4: 完成 - 要件満たす、ログ残る

**粒度検証ルール**:
- ✅ 30〜90分で到達できる
- ✅ 成果物が1つだけある
- ✅ 判断質問がある（Yes/No/保留）
- ✅ CP数は5±2が最強

---

## 全体像（更新）

```
進行設計（第1層 - できてる）
 ├─ ズレ設計 ✅
 ├─ 疲労設計 ✅
 ├─ 責任分離 ✅
 ├─ 観測設計 ✅
 ├─ 終了設計 ✅
 └─ 粒度設計 ✅
```

## 次のステップ

第2層設計が完成したので、次は：

👉 **「ズレが起きた時の正式ルートを1つ決める」**

これで一気に完成度が上がります。

