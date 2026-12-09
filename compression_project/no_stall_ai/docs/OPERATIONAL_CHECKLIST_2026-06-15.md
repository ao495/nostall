# LRI-22 Official Decision Execution Checklist

**Date:** 2026-06-15  
**Owner:** ao495  
**Status:** Operational (WARN-only mode, v0.1)  
**Command:** `python no_stall/scripts/run_official_decision.py --live`

---

## Overview

Execute LRI-22 decision on 2026-06-15 with full audit trail. This is a WARN-only operation (v0.1). No auto-block, no baseline modification, pure observation-only mode.

**Decision Outcomes:**
- GO → Allow + Log (deploy soft-gate v0.1)
- WATCH → Warn + Log (investigate, reassess)
- HOLD → Warn-high + Log (block, resolve blocker)
- INVALID → Reject + Dead-letter (schema violation)

---

## 1. PRE-RUN CHECKLIST (2026-06-14 EOD)

### 1.1 Environment Setup

- [ ] Python 3.13+ installed
- [ ] Project directory: `c:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai`
- [ ] Virtual environment activated
- [ ] Dependencies installed: `pip install -e .`

```bash
# Verify Python version
python --version
# Expected: Python 3.13.x

# Verify project structure
ls -la no_stall/soft_gate/
ls -la no_stall/scripts/
ls -la reports/lri22/
```

### 1.2 Audit Directory Setup

- [ ] `no_stall/soft_gate/audit/` directory exists
- [ ] Directory permissions: readable + writable
- [ ] `decision_output_audit.jsonl` exists (from smoke test)
- [ ] `decision_output_dead_letter.jsonl` exists (may be empty)

```bash
# Create audit directory if missing
mkdir -p no_stall/soft_gate/audit

# Verify permissions
ls -la no_stall/soft_gate/audit/

# Check existing audit entries
wc -l no_stall/soft_gate/audit/decision_output_audit.jsonl
```

**Current state (smoke test):**
- decision_output_audit.jsonl: ~2 entries (from --dry-run)
- decision_output_dead_letter.jsonl: 0 entries

### 1.3 Decision Output File

- [ ] Official decision_output file exists: `reports/lri22/decision_output_official_2026-06-15.json`
- [ ] File is valid JSON
- [ ] File contains all 10 required fields (decision, timestamp, active_profile, gate_results, reasons, next_actions, monitoring, reassessment_date, reassessment_criteria, decision_rationale)

```bash
# Check file exists
ls -la reports/lri22/decision_output_official_2026-06-15.json

# Validate JSON structure
python -c "import json; f=open('reports/lri22/decision_output_official_2026-06-15.json'); json.load(f); print('Valid JSON')"

# Check required fields
python -c "
import json
with open('reports/lri22/decision_output_official_2026-06-15.json') as f:
    d = json.load(f)
    fields = ['decision', 'timestamp', 'active_profile', 'gate_results', 'reasons', 'next_actions', 'monitoring', 'reassessment_date', 'reassessment_criteria', 'decision_rationale']
    for field in fields:
        print(f'{field}: {\"PRESENT\" if field in d else \"MISSING\"}')"
```

### 1.4 Script Verification

- [ ] run_official_decision.py exists and is executable
- [ ] Script has no syntax errors
- [ ] Smoke test (--dry-run) passed on 2026-06-14

```bash
# Check script exists
ls -la no_stall/scripts/run_official_decision.py

# Verify syntax
python -m py_compile no_stall/scripts/run_official_decision.py

# Run smoke test one more time
python no_stall/scripts/run_official_decision.py --dry-run
# Expected: [PASS] EXECUTION SUCCESSFUL
```

### 1.5 Backup Plan

- [ ] Backup of `reports/lri22/` directory created
- [ ] Backup location documented
- [ ] Git branch backed up (current branch: feature/sandbox-breaker)

```bash
# Create backup
cp -r reports/lri22 reports/lri22.backup.2026-06-15

# Document current git status
git status > /tmp/git_status_prerun.txt
git log --oneline -5 > /tmp/git_log_prerun.txt

# Verify backups
ls -la reports/lri22.backup.2026-06-15/
```

---

## 2. RUN CHECKLIST (2026-06-15 Execution)

### 2.1 Pre-Execution Environment

- [ ] Timezone verified: UTC or consistent
- [ ] No other processes modifying `reports/lri22/` or `no_stall/soft_gate/audit/`
- [ ] Sufficient disk space: > 100 MB free in audit directory
- [ ] Network (if applicable): stable connection for any external calls

```bash
# Check timestamp
date -u
# Expected: 2026-06-15 HH:MM:SS UTC

# Check disk space
du -sh no_stall/soft_gate/audit/
df -h /

# Verify no running processes
ps aux | grep -i "decision\|soft-gate"
```

### 2.2 Execute Official Decision

```bash
# Navigate to project directory
cd c:\Users\kuron\Desktop\gemini_test\compression_project\no_stall_ai

# Run official decision execution
python no_stall/scripts/run_official_decision.py --live
```

**Expected Output:**
```
2026-06-15 [INFO] lri22: Config validated: ...
2026-06-15 [INFO] lri22: Loaded official decision: GO | WATCH | HOLD
2026-06-15 [INFO] lri22: Executing LRI-22 decision (mode: live)
2026-06-15 [INFO] lri22: Decision: GO | WATCH | HOLD
2026-06-15 [INFO] lri22: Profile: medium_pressure | low_pressure | high_pressure
2026-06-15 [INFO] soft-gate: ...

================================================================================
LRI-22 OFFICIAL DECISION EXECUTION REPORT
================================================================================

Timestamp: 2026-06-15T[HH]:[MM]:[SS]Z
Mode:      live
Decision:  GO | WATCH | HOLD
Action:    allow | warn | warn_high
Status:    READY_FOR_SOFT_GATE_PROMOTION | REQUIRES_INVESTIGATION | BLOCKED
Success:   True

Next Step: Deploy soft-gate v0.1 in WARN-only mode | Execute recommended actions | Resolve blocker

Audit ID:  soft-gate-[12-char-id]
Audit Dir: no_stall/soft_gate/audit

================================================================================
AUDIT TRAIL VERIFICATION
================================================================================
Audit file exists:       True
Dead letter file exists: False | True
Audit entries:          N (>= 1)
Dead letter entries:    0 | N
Latest decision:        GO | WATCH | HOLD
Verification status:    PASS

================================================================================
[PASS] EXECUTION SUCCESSFUL - AUDIT VERIFIED
================================================================================
```

### 2.3 Capture Output

- [ ] Copy output to log file
- [ ] Record execution timestamp (precise to second)
- [ ] Note any warnings or errors

```bash
# Capture to file
python no_stall/scripts/run_official_decision.py --live | tee /tmp/lri22_decision_2026-06-15.log

# Record audit ID from output
grep "Audit ID:" /tmp/lri22_decision_2026-06-15.log
# Expected: soft-gate-[12-char-id]
```

---

## 3. POST-RUN CHECKLIST (Immediate After Execution)

### 3.1 Verify Execution Success

- [ ] Script exit code was 0 (success)
- [ ] Output shows `[PASS] EXECUTION SUCCESSFUL`
- [ ] Decision was GO / WATCH / HOLD (not error)
- [ ] Audit ID captured

```bash
# Check exit code
echo $?
# Expected: 0

# Verify success in log
grep "EXECUTION SUCCESSFUL" /tmp/lri22_decision_2026-06-15.log
```

### 3.2 Audit Trail Verification

- [ ] `no_stall/soft_gate/audit/decision_output_audit.jsonl` updated
- [ ] New entry contains correct decision (GO/WATCH/HOLD)
- [ ] Timestamp in entry matches execution time (±1 second)
- [ ] Audit ID matches output

```bash
# Check audit file updated
stat no_stall/soft_gate/audit/decision_output_audit.jsonl
# Expected: modification time = 2026-06-15 [execution time]

# Verify latest entry
tail -1 no_stall/soft_gate/audit/decision_output_audit.jsonl | python -m json.tool
# Expected: decision, action, timestamp, audit_id

# Count total entries
wc -l no_stall/soft_gate/audit/decision_output_audit.jsonl
# Expected: N >= 1
```

### 3.3 Decision-Specific Actions

**If GO:**
```
- [ ] Next step: "Deploy soft-gate v0.1 in WARN-only mode"
- [ ] Document deployment in issue/project
- [ ] Schedule Task 2 (soft-gate deployment) for 2026-06-16 ~ 20
```

**If WATCH:**
```
- [ ] Capture reassessment_date from decision_output
- [ ] Document reasons for WATCH
- [ ] Schedule recommended next_actions with owners
- [ ] Set reassessment reminder for reassessment_date
```

**If HOLD:**
```
- [ ] Capture blocker reason from decision_output
- [ ] Document critical issue
- [ ] Schedule root-cause analysis
- [ ] Set reassessment reminder for reassessment_date
- [ ] Alert stakeholders if needed
```

### 3.4 Archive Evidence

- [ ] Decision output file archived
- [ ] Audit log file archived
- [ ] Execution transcript archived
- [ ] All files stored with 2026-06-15 timestamp

```bash
# Create evidence archive
mkdir -p reports/lri22/archive_2026-06-15

# Copy decision output
cp reports/lri22/decision_output_official_2026-06-15.json reports/lri22/archive_2026-06-15/

# Copy audit files
cp no_stall/soft_gate/audit/decision_output_audit.jsonl reports/lri22/archive_2026-06-15/
cp no_stall/soft_gate/audit/decision_output_dead_letter.jsonl reports/lri22/archive_2026-06-15/

# Copy execution transcript
cp /tmp/lri22_decision_2026-06-15.log reports/lri22/archive_2026-06-15/

# Create index
cat > reports/lri22/archive_2026-06-15/README.txt << 'EOF'
LRI-22 Official Decision Execution - 2026-06-15

Files:
  - decision_output_official_2026-06-15.json: Input decision output
  - decision_output_audit.jsonl: Audit trail of execution
  - decision_output_dead_letter.jsonl: Rejected inputs (if any)
  - lri22_decision_2026-06-15.log: Execution transcript

Audit ID: [from execution output]
Execution Time: 2026-06-15T[HH:MM:SS]Z
Decision: GO | WATCH | HOLD
Status: PASS | FAIL
EOF
```

---

## 4. FAILURE HANDLING

### 4.1 Script Error (Exit Code != 0)

**Symptoms:**
- Script crashes
- Exception traceback in output
- "EXECUTION FAILED" in output

**Steps:**
```bash
# 1. Capture full error log
python no_stall/scripts/run_official_decision.py --live 2>&1 | tee /tmp/lri22_error.log

# 2. Check common issues
# a) File not found
grep "FileNotFoundError" /tmp/lri22_error.log

# b) JSON decode error
grep "json" /tmp/lri22_error.log

# c) Input contract error
grep "InputContractError" /tmp/lri22_error.log

# 3. If decision_output file invalid, check format
python -c "
import json
try:
    with open('reports/lri22/decision_output_official_2026-06-15.json') as f:
        json.load(f)
    print('JSON valid')
except Exception as e:
    print(f'Error: {e}')"

# 4. If soft-gate builder error, check soft-gate code
grep -n "soft_gate_v01" /tmp/lri22_error.log

# 5. Escalate: contact ao495 with error log
```

### 4.2 Audit Trail Missing

**Symptoms:**
- Script reports success but no audit file created
- Audit file exists but latest entry is old (not from execution)

**Steps:**
```bash
# 1. Check audit directory permissions
ls -la no_stall/soft_gate/audit/

# 2. Try to create file manually
touch no_stall/soft_gate/audit/test.txt
# Expected: succeeds

# 3. Check disk space
df -h /

# 4. If disk full, archive old logs:
# (But first, before 2026-06-15 execution)

# 5. If directory doesn't exist, create it
mkdir -p no_stall/soft_gate/audit
chmod 755 no_stall/soft_gate/audit
```

### 4.3 Decision Output File Invalid

**Symptoms:**
- "decision_output_official_2026-06-15.json" not found
- File exists but JSON is invalid
- Required fields missing

**Steps:**
```bash
# 1. Verify file exists
ls -la reports/lri22/decision_output_official_2026-06-15.json

# 2. If not found: Use dry-run as fallback
# Run against dry-run decision instead
python no_stall/scripts/run_official_decision.py --dry-run

# 3. If file exists but invalid: Check format
python -m json.tool reports/lri22/decision_output_official_2026-06-15.json

# 4. Manually regenerate if possible
# (Depends on 2026-06-15 system state)

# 5. Escalate: Use backup from 2026-06-14 if necessary
cp reports/lri22.backup.2026-06-15/decision_output_official_2026-06-15.json \
   reports/lri22/decision_output_official_2026-06-15.json.bak
```

---

## 5. ROLLBACK CHECKLIST

**Use only if critical issue discovered post-execution.**

### 5.1 Audit Trail Rollback

If audit entry was logged incorrectly:

```bash
# 1. Identify bad entry (usually latest)
tail -1 no_stall/soft_gate/audit/decision_output_audit.jsonl

# 2. Backup current audit file
cp no_stall/soft_gate/audit/decision_output_audit.jsonl \
   no_stall/soft_gate/audit/decision_output_audit.jsonl.backup.2026-06-15

# 3. Remove bad entry
# (Carefully: only if absolutely necessary)
# Back up file, then use tail -n +1 to skip lines, or use a text editor

# 4. Verify audit file still valid
tail -1 no_stall/soft_gate/audit/decision_output_audit.jsonl | python -m json.tool
```

### 5.2 Decision Execution Rollback

**If decision was GO and soft-gate deployment initiated, but needs to be halted:**

```bash
# 1. Do NOT stop soft-gate deployment (already initiated)

# 2. Document decision as "superseded" in issue/project
# "Original decision: GO (2026-06-15 [time])
#  Superseded: [reason] (2026-06-15 [new time])"

# 3. Create amended decision_output
# Copy original, change decision to HOLD, document reason

# 4. Contact stakeholders:
#    - ao495
#    - Engineering leads
#    - Product team
```

**v0.1 Constraint:** No auto-enforcement, so rollback is manual coordination, not code rollback.

---

## 6. EVIDENCE ARCHIVE

### 6.1 Archive Structure

```
reports/lri22/archive_2026-06-15/
├── decision_output_official_2026-06-15.json     (input)
├── decision_output_audit.jsonl                   (audit trail)
├── decision_output_dead_letter.jsonl             (if any rejections)
├── lri22_decision_2026-06-15.log                 (execution transcript)
├── git_status_prerun.txt                         (git state before execution)
├── git_log_prerun.txt                            (recent commits)
└── README.txt                                    (index)
```

### 6.2 Archive After Execution

```bash
# Create archive immediately after execution
mkdir -p reports/lri22/archive_2026-06-15

# Copy all evidence
cp reports/lri22/decision_output_official_2026-06-15.json \
   reports/lri22/archive_2026-06-15/
cp no_stall/soft_gate/audit/*.jsonl \
   reports/lri22/archive_2026-06-15/
cp /tmp/lri22_decision_2026-06-15.log \
   reports/lri22/archive_2026-06-15/

# Create manifest
cat > reports/lri22/archive_2026-06-15/MANIFEST.txt << 'EOF'
LRI-22 Official Decision Execution Archive
Date: 2026-06-15
Audit ID: [from execution]
Decision: GO | WATCH | HOLD
Status: PASS | FAIL

Files:
  decision_output_official_2026-06-15.json  (input decision output)
  decision_output_audit.jsonl               (execution audit trail)
  decision_output_dead_letter.jsonl         (rejected inputs)
  lri22_decision_2026-06-15.log             (execution transcript)

Archival Time: [ISO 8601]
Archived By: ao495
EOF

# Verify archive
ls -la reports/lri22/archive_2026-06-15/
```

### 6.3 Long-Term Storage

- Archive path: `reports/lri22/archive_2026-06-15/`
- Retention: Permanent (decision execution record)
- Access: Read-only (after archival)
- Backup: Include in regular project backups

---

## Operational Constraints (v0.1)

**NEVER:**
```
✗ Auto-block (v0.2+)
✗ Modify baseline control flow
✗ Enforce soft-gate without approval
✗ Skip audit logging
✗ Ignore invalid decision_output
```

**ALWAYS:**
```
✓ Log all decisions (audit trail)
✓ Verify audit recorded correctly
✓ Document decision + rationale
✓ Keep evidence archive
✓ Escalate anomalies (non-standard outputs)
```

---

## Contact & Escalation

**On Success:**
- Document decision in project
- Proceed with next phase per decision output
- Archive evidence

**On Partial Success (WATCH/HOLD):**
- Execute recommended next_actions
- Schedule reassessment for reassessment_date
- Alert stakeholders

**On Failure:**
- Capture full error log
- Check checklist items 4.1-4.3
- Contact: ao495
- Do not retry without root-cause analysis

---

## Sign-Off

This checklist is ready for 2026-06-15 execution.

**Created:** 2026-06-07  
**Owner:** ao495  
**Status:** Approved for 2026-06-15 execution  
**Version:** 1.0 (Final)

**Checklist Review:**
- [ ] Pre-run: All items checked
- [ ] Run: Execution completed successfully
- [ ] Post-run: Audit verified, evidence archived
- [ ] Failure handling: Reviewed (hopefully not needed)
- [ ] Rollback: Understood (hopefully not needed)

Date Executed: _______________  
Executed By: _______________  
Audit ID: _______________  
Decision: _______________  
Status: _______________  
