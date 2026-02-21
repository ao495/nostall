

---

````markdown
# 🚀 NoStall × Flux Pro — 自動PDCAシステム

> English version available here → [README_en.md](./README_en.md)

AIの自己改善と通信を統合した次世代フレームワーク。  
**NoStall** が安定性・循環・復旧を担い、  
**Flux Pro** が成果の分析と可視化を行います。

---

## 🌟 主な特徴

| 機能 | 説明 |
|------|------|
| 🔁 **AutoPDCAループ** | スコアリング・再試行・自己停止を含む自動PDCA |
| 📊 **Flux Pro連携** | 各サイクル後にKPIレポートを自動生成 |
| 🧠 **設定ファイル制御** | JSON設定でループ回数・しきい値・出力先を自由に変更 |
| 📦 **自動アーカイブ** | 古いレポートを自動ZIP化・軽量化 |
| 🧩 **安全なダミーモード** | すべてのAIモジュールをダミー動作可能、安全にローカル検証 |

---

## ⚙️ インストール

```bash
git clone https://github.com/ao495/nostall-flux-pro.git
cd nostall-flux-pro/compression_project
pip install -r requirements.txt
````

---

## 🧰 使い方

### 単発実行

```bash
python no_stall_ai/no_stall/auto_pdca.py --run
```

### 自動ループ実行

```bash
python no_stall_ai/no_stall/auto_pdca.py --loop
```

### Fluxレポートのみ生成

```bash
python no_stall_ai/no_stall/auto_pdca.py --report-only
```

### 外部設定ファイルを利用

```bash
python no_stall_ai/no_stall/auto_pdca.py --config custom_config.json
```

---

## 🧾 設定ファイル例

`no_stall_ai/configs/auto_cycle_config.json`

```json
{
  "loop_limit": 5,
  "score_threshold": 0.03,
  "report_base_path": "flux_pro/reports",
  "enable_flux_report": true,
  "archive_after_cycles": 10
}
```

---

## 📈 出力構造

```
flux_pro/reports/2025-11-09_cycle-007/
  ├─ weekly_report.md
  ├─ trend_bar.png
  └─ logs.json
```

古いフォルダは自動で
`archived_reports_YYYYMMDD_HHMMSS.zip`
にまとめられます。

---

## 💰 商用ライセンス / Stripe

商用ユーザーは Stripe 認証を通じて
Flux Pro の拡張分析レポートを利用可能。
フリーモードでもPDCA〜可視化は利用できます。

---

## 🧩 開発メモ

* 構造は完全モジュール化。
* NoStallとFlux Pro間のHook追加でAPI拡張も可能。
* `--loop` で24時間運転も安定。

---

## 📜 バージョン

**v1.0.0 — 商用リリース候補 (2025-11)**

* 設定ファイル統合
* CLIモード完備
* 自動アーカイブ機能追加
* Fluxレポート連携安定化

```

---


