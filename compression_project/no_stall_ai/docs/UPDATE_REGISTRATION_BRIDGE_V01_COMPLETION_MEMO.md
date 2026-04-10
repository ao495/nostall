# Update Registration Bridge V01 Completion Memo

## Completion Status
- `update_registration_bridge_v01` は completed candidate として固定可能な状態。
- 役割は `git diff -> minimal metadata -> register_update()` に限定されている。

## What V01 Does
- `build_update_metadata_from_git_diff(...)`
  - 変更ファイル一覧から最小メタデータを構築する。
- `register_update_from_git_diff(...)`
  - `git diff --name-only` を使って対象差分を収集する。
  - `working_tree` の場合は未追跡ファイルを追加収集する。
  - `UpdateManagerV01.register_update()` を呼び、登録のみ行う。

## Intentional Non-Scope
- `evaluate_shadow()` の自動実行
- `apply_update()` / `rollback_update()` の自動実行
- diff の意味分類（高度な判定）
- GitHub / PR 連携
- promotion gate との直接統合
- JSONL監査ログ出力

## strict_scope Meaning
- `strict_scope=True` は、許可範囲外ファイルが含まれた時点で登録を拒否する。
- 汚れた worktree での誤登録防止を優先するためのガード。

## Why Include Untracked Files on working_tree
- `git diff --name-only` 単独では未追跡ファイルが取得できない。
- 実運用では新規ファイル追加も更新候補に含まれるため、
  `git ls-files --others --exclude-standard` を統合して取りこぼしを防ぐ。

## Boundary with UpdateManagerV01
- Bridge は「登録入口」のみ担当。
- UpdateManager は「更新ライフサイクル管理（評価・適用・復元）」を担当。
- これにより、入口層の薄さと中核層の安定性を分離できる。

## Verified Evidence
- `tests/test_update_registration_bridge_v01.py` で `5 passed`。
- 主な確認点:
  - metadata 構築
  - register 呼び出しと registry 反映
  - 変更0件拒否
  - strict scope 拒否
  - `update_id` 衝突回避性（差分による変化）

## Next Expansion Candidates (Not Started)
- docs index への導線追加
- `strict_scope=False` 時の混在許容テスト強化
- diff range バリエーション検証
- JSONL監査ログ
- promotion gate 接続
