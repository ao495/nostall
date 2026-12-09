# promotion_e2e_v01 (synthetic)

Knowledge Promotion Layer を「テーマ紐付け → 対応表 → Phase 7C アダプター → Stage 7〜10」まで通しで動かすための**合成データ**です。全レコードに `"synthetic": true` を付けています。実データではありません。

- 生成: `python scripts/generate_promotion_e2e_synthetic_v01.py`（何度実行しても同じ内容になります）
- 実行: `python scripts/run_promotion_e2e_synthetic_v01.py`（結果は `reports/promotion/e2e_synthetic_v01/`）
- テスト: `pytest -q tests/test_promotion_e2e_synthetic_v01.py`

| ファイル | 内容 |
| --- | --- |
| `experience_db.jsonl` | Stage 1 の入力。JSON・設定復旧・リトライの3テーマが収束して1つのクラスタ（SOFT）になり、文字コードのテーマは別クラスタ（格上げされない）になる |
| `phase7c_run_01〜04.json` | phase7c の `save_snapshot` 形式。観測1回ごとに1ファイル |
| `soft_gate_audit_run_01〜04.jsonl` | Stage 7 が読む soft-gate の監査ログ（クラスタごとに12件・環境3種類・参加者4人） |

## シナリオ

パターン7件：JSON ×2、設定 ×1、リトライ ×1、文字コード ×1、2テーマに当てはまるもの ×1、どのテーマにも当てはまらないもの ×1。操作名 `code_fix` はクラスタをまたいで使われているため、振り分けには pattern_hash が必要になります。

| 観測 | リトライの decay | 劣化フラグ | Stage 6 | Stage 10 の結果 |
| --- | --- | --- | --- | --- |
| 1 | 0.95 | なし | HARD_ELIGIBLE | HARD_ELIGIBLE |
| 2 | 0.82 | なし | HARD_ELIGIBLE | HARD_ELIGIBLE（低い回は1回だけ） |
| 3 | 0.80 | なし | HARD_ELIGIBLE | **WATCHING**（2回続けて 0.85 未満） |
| 4 | 0.78 | タイムアウト・復旧遅延 | DEGRADED | DEGRADED |

格上げされていない文字コードのパターンと、曖昧・該当なしのパターンは UNKNOWN_CLUSTER になり、その警告が Stage 9 の履歴に毎回残ります。
