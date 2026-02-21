# NoStall AI — Stopless Thinking Framework

> 🌐 **NoStall文明の入口はこちら → [Civilization Entry](#civilization-entry-nostall文明の入口)**


*Teach your AI to notice stalls, repair itself, and keep moving.*

NoStall AI is a runtime for agents that need to observe their own outputs, detect repetition or score drops, and automatically route themselves back on track. It ships with a PDCA loop, encrypted logging tied to license fingerprints, and a FastAPI service that keeps the cryptography in sync across every component.

---

## Overview

NoStall AI combines response-quality scoring, loop detection, and self-correction routes so agent runs can recover without manual intervention. The runtime is built around auditable events, deterministic replay for critical state transitions, and license-linked encryption for operational safety.

---

## The short story

> "PDCAをAI自身に学ばせる"—that line in the README convinced the operations team to give NoStall a try. Once installed, the logs started filling with events like pdca_start, parameter_adjustment, and key_rotated. Licenses were renewed, fingerprints changed, and the encryption keys rotated themselves without human intervention.
>
> The full narrative (Japanese) is available in [story.md](story.md), but the takeaway is simple: teach the AI how to check itself, and then protect that audit trail with rotating keys.

---

## Key capabilities

- **Self-healing PDCA** – the router scores each response, detects loops, and injects corrective prompts or self-explanations automatically.
- **Fingerprint-driven encryption** – StateLogger derives a Fernet key from the current license fingerprint; renewals rotate the key, revocations drop into safe mode.
- **License API** – /license/verify_license, /license/renew, /license/revoke expose health, fingerprints, and rotation hooks for downstream services.
- **PDCA + licensing** – the PDCA controller watches license expiry and rotates the log key if fewer than seven days remain.
- **Scheduled automation** – AutoPDCA runs continuous cycles, pauses when improvements stall, and resumes on schedule.

Design notes live in [docs/LICENSE_ENCRYPTION.md](docs/LICENSE_ENCRYPTION.md).

## License Endpoints

- `POST /license/verify_license`
- `POST /license/renew`
- `POST /license/revoke`

These endpoints are also listed in the OpenAPI docs at `/docs` and are designed to trigger key-rotation-safe updates in the runtime.

---

## Quick start

### 1. Install

`
python -m venv .venv
.venv\Scripts\activate         # Windows
pip install -r requirements.txt
`

### 2. CLI trial run

`
python -m no_stall_ai --prompt "demo" --json
`

- Encrypted logs land in 
ostall_log.enc.
- Without a license file (license.json) the system falls back to safe mode.

### 3. Launch the FastAPI server

`
python -m no_stall.server
`

Open http://localhost:8000 for the status endpoint, or http://localhost:8000/docs for the interactive OpenAPI UI. License routes are mounted under /license.

---

## Civilization Entry (NoStall文明の入口)

NoStallの文明進化ラインは、Scheduler/Reasoning/Parallelの循環で進みます。  
まずは1サイクル実行して、Dashboardで状態を観測してください。

### Start one civilization cycle

```powershell
pwsh ./no_stall/research/run_scheduler_pipeline.ps1
```

### Main outputs to check

- `no_stall/scheduler/scheduler_dashboard.html`
- `no_stall/dashboard/research_center.html`
- `no_stall/research/net_mini_outputs/parallel_outputs_log.json`
- `no_stall/research/net_mini_outputs/parallel_outputs_history_v05.jsonl`
- `no_stall/research/net_mini_outputs/parallel_integration_tree_v051.json`

### Civilization roadmap

- `docs/ROADMAP_GEN0_GEN10.md`
- `docs/INDEX.md`

---

## How fingerprint-based encryption works

1. Hash the license key with SHA-256 to obtain a **license fingerprint**.
2. Derive a Fernet key from the fingerprint and let StateLogger encrypt every JSONL entry.
3. /license/renew updates the key → fingerprints change → 
otate_key() writes a key_rotated audit event.
4. /license/revoke disables encryption so operators can inspect plaintext during safe mode.
5. PDCA checks license_manager.verify() during ct() and rotates early if fewer than seven days remain.

In short: the fingerprint is the cryptographic identity that keeps logs, APIs, and PDCA analytics in sync.

---

## Building a single-file executable

PyInstaller is configured via 
ostall-ai.spec to bundle the core modules plus license metadata:

`
pyinstaller nostall-ai.spec --noconfirm --clean
`

`python
# nostall-ai.spec (excerpt)
datas=[
    ('config.yaml', '.'),
    ('license.json', '.'),
    ('version.json', '.'),
    ('no_stall', 'no_stall'),
]
hiddenimports=['tools.no_stall_analyzer', 'no_stall.api.license_server']
`

> Note: include additional binaries (e.g., unicodedata.pyd) if your Python distribution keeps them separate. Code signing is not performed by default.

---

## Version

ersion.json

`json
{
  "name": "no_stall_ai",
  "version": "1.0.0-enterprise"
}
`

See [CHANGELOG.md](CHANGELOG.md) for release notes.

---

## License

MIT License. See [LICENSE](LICENSE).

---

## Further reading

- Architecture memo: [docs/LICENSE_ENCRYPTION.md](docs/LICENSE_ENCRYPTION.md)
- Narrative introduction (JP): [story.md](story.md)
- REST contract: [license.yaml](license.yaml)

