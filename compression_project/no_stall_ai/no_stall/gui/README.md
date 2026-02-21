# NoStall GUI

ローカルWeb GUI for NoStall OS（最小構成版）

## 設計思想

- **「賢くする」ではなく「理解可能にする」**
- **沈黙がデフォルト、操作は儀式レベル**
- **状態は静的に、機能は隠す**

## 使い方

### 起動

```bash
python -m no_stall.gui.app
```

または

```bash
cd no_stall/gui
python app.py
```

ブラウザで `http://127.0.0.1:8080` を開く

## 機能

### Tier 1: 必須表示
- Status（OK / HOLD / STOP / ERROR）
- Last Activity（最後の活動時刻）
- 基本操作ボタン（Run / Fast / Sleep / Logs）

### Tier 2: 展開時表示（Detailsクリック時）
- Factory Layer Status
- WatchDog / LoopHeal / Scheduler 状態

### Tier 3: ログ表示時のみ
- ログ一覧（別画面）

## 出さないもの

- 全機能トグル
- フル設定画面
- 自動実行ボタンだらけ
- リアルタイム更新が激しいダッシュボード
- 38機能の一覧
- 判断ロジックの可視化
- ELO / スコアの詳細

## 実装状態

- ✅ 最小構成のプロトタイプ完成
- ⏳ NoStall OSとの実際の統合（TODO）
- ⏳ ログ取得の実装（TODO）


