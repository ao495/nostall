# 🚀 NoStall Cluster Manager (Phase 1)

NoStallクラスタの自動起動・状態管理ツール（フェーズ1）

## 📁 構成

```
cluster_manager/
├── __init__.py
├── mini_scanner.py        # scriptsフォルダからMini一覧を自動抽出
├── cluster_launcher.py   # 優先度順でサービスを起動
└── cluster_status.py      # クラスタの状態を表示

nostall_cluster.py         # CLIエントリーポイント
```

## 🚀 使い方

### 1. スクリプトの再スキャン

```powershell
python nostall_cluster.py rescan
```

`scripts/`フォルダをスキャンして、`.nostall/cluster_minis.json`にキャッシュを保存します。

### 2. 全サービス起動

```powershell
python nostall_cluster.py start
```

優先度順（hub → router → commander → projectmap → clarify → commit）で全サービスを起動します。

### 3. 状態確認

```powershell
python nostall_cluster.py status
```

以下の情報を表示：
- キャッシュされたスクリプト一覧
- ポート状態（OPEN/CLOSED）
- Hubに登録されているMini一覧
- Commanderから見たMiniステータス

## 🔧 動作原理

### Mini検出ロジック

1. `scripts/`フォルダ内の`.ps1`ファイルをスキャン
2. ファイル名から`role`と`id`を推論
   - `run_hub.ps1` → role: `hub`, id: `hub`
   - `run_mini_clarify_001.ps1` → role: `clarify`, id: `clarify_001`
   - `run_project_map_mini.ps1` → role: `projectmap`, id: `project_map_mini`
3. 優先度を決定（小さいほど先に起動）

### 起動順序

```
0:  hub
10: router
20: commander
30: projectmap
40: clarify
50: commit
60: other
```

## 📊 出力例

### `nostall_cluster.py status`

```
============================================================
NoStall Cluster Status
============================================================

=== Cluster Scripts (from cache) ===
  - hub             hub                       scripts/run_hub.ps1
  - router          router_mini               scripts/run_router_mini.ps1
  - commander       commander                 scripts/run_commander.ps1
  ...

=== Port Status ===
  - hub                  8100: OPEN
  - clarify              8101: OPEN
  - commander            8200: OPEN
  ...

=== Hub Minis Registry ===
  Status: ok, Count: 2
  Registered Minis:
    - mini_clarify_001    role=clarify            depth=0 status=idle health=active
    ...
```

## 🎯 次のステップ（Phase 2）

- **Auto-Repair**: depth不整合やhandshake失敗を自動検出・修復
- **Auto-Evolution**: 利用頻度に応じてMiniを自動増減
- **Health Monitoring**: 継続的な監視とアラート

## 🔍 カスタマイズ

### 新しいroleの追加

`mini_scanner.py`の`ROLE_KEYWORDS`に追加：

```python
ROLE_KEYWORDS = [
    ...
    ("new_keyword", "new_role"),
]
```

### 優先度の変更

`mini_scanner.py`の`priority_for_role()`関数を修正：

```python
order = {
    "hub": 0,
    "new_role": 5,  # hubの次に起動
    ...
}
```













