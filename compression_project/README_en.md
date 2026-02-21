

---

````markdown
# 🚀 NoStall × Flux Pro — AutoPDCA System

An integrated **AI self-improvement and communication framework**.  
**NoStall** handles stability, loops, and recovery.  
**Flux Pro** visualizes performance, trends, and token efficiency.

---

## 🌟 Features

| Feature | Description |
|----------|-------------|
| 🔁 **Auto PDCA Loop** | Runs self-tuning cycles with scoring, retry, and automatic pausing when no improvement is detected. |
| 📊 **Flux Pro Integration** | Generates weekly KPI reports (compression, recovery, token-saving, speed). |
| 🧠 **Config Driven Execution** | External JSON config controls thresholds, loop limits, and output paths. |
| 📦 **Auto Archiver** | Automatically compresses old report folders into ZIP archives. |
| 🧩 **Dummy Safe Mode** | All core modules can run locally in mock mode for safe offline testing. |

---

## ⚙️ Installation

```bash
git clone https://github.com/ao495/nostall-flux-pro.git
cd nostall-flux-pro/compression_project
pip install -r requirements.txt
````

---

## 🧰 Usage

### 1️⃣ Run a single PDCA cycle

```bash
python no_stall_ai/no_stall/auto_pdca.py --run
```

### 2️⃣ Run continuous loop (auto mode)

```bash
python no_stall_ai/no_stall/auto_pdca.py --loop
```

### 3️⃣ Generate Flux weekly report only

```bash
python no_stall_ai/no_stall/auto_pdca.py --report-only
```

### 4️⃣ Load a custom configuration

```bash
python no_stall_ai/no_stall/auto_pdca.py --config custom_config.json
```

---

## 🧾 Configuration Example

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

## 📈 Output Structure

```
flux_pro/reports/2025-11-09_cycle-007/
  ├─ weekly_report.md
  ├─ trend_bar.png
  └─ logs.json
```

Older folders are automatically packed into
`archived_reports_YYYYMMDD_HHMMSS.zip`.

---

## 💳 Licensing & Stripe

Commercial users can enable premium Flux Pro analytics
via Stripe authentication.
Free mode includes all local PDCA and reporting features.

---

## 🧩 Developer Notes

* Fully modular design — each Dummy* class can be replaced with a real AI module.
* Hooks between NoStall and Flux Pro allow custom model orchestration or API integration.
* Stable for 24/7 continuous self-evaluation.

---

## 📜 Version

**v1.0.0 — Commercial Release Candidate (Nov 2025)**

* External configuration system
* Full CLI interface
* Auto-archiving mechanism
* Stable Flux Pro integration


