# Resident Layer v1 Overview

What:
- Local Observer (v01-v04)
- Mini Daemon (v01-v02)
- Resume Command (v01-v03)

Why:
- セッション非依存で作業を再開するため
- ログとリポジトリ痕跡から現在地を復元するため

How:
- append-only log (mini_daemon)
- read-only reconstruction (observer)
- CLI entrypoint (resume)

Quick demo:
- `python scripts/run_mini_daemon_v01.py --cycles 2 --interval-sec 0`
- `python scripts/run_resume_command_v03.py`

Example summary:
- Status: Resident Layer v1 fixed
- Last seen: 2026-05-07T13:51:25Z
- Next: Continue from latest handoff summary

Guarantees:
- 再起動後も復元可能
- stale handoff 検出可能
- 自動書き換えなし（安全）

Non-goals (v1):
- 自動修正
- Gate判断
- 外部連携
- LLM呼び出し

Next:
- resume_command_v04 (read-only handoff refresh preview)
- mini_daemon_v02.1 (atomic write / recovery)
