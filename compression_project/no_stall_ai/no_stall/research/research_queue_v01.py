from __future__ import annotations

import hashlib
import json
import os
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Tuple


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_slug(v: str) -> str:
    s = "".join(ch for ch in str(v) if ch.isalnum() or ch in ("_", "-")).strip()
    return s or "item"


@dataclass(frozen=True)
class ResearchQueuePaths:
    root: Path
    events_dir: Path
    commands_dir: Path
    archive_events_dir: Path
    archive_commands_dir: Path
    tasks_jsonl: Path
    queue_index_json: Path
    queue_lock: Path
    research_map_jsonl: Path


def ensure_queue_dirs(root_dir: str = "no_stall/research/queue") -> ResearchQueuePaths:
    root = Path(root_dir)
    events = root / "events"
    commands = root / "commands"
    archive_events = root / "archive" / "events"
    archive_commands = root / "archive" / "commands"
    tasks_jsonl = root / "research_queue.jsonl"
    queue_index_json = root / "queue_index.json"
    queue_lock = root / "queue.lock"
    research_map_jsonl = root / "research_map.jsonl"
    for p in (events, commands, archive_events, archive_commands):
        p.mkdir(parents=True, exist_ok=True)
    return ResearchQueuePaths(
        root=root,
        events_dir=events,
        commands_dir=commands,
        archive_events_dir=archive_events,
        archive_commands_dir=archive_commands,
        tasks_jsonl=tasks_jsonl,
        queue_index_json=queue_index_json,
        queue_lock=queue_lock,
        research_map_jsonl=research_map_jsonl,
    )


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def _read_json(path: Path) -> Dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    if not path.exists():
        return []
    rows: List[Dict[str, Any]] = []
    try:
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            obj = json.loads(line)
            if isinstance(obj, dict):
                rows.append(obj)
    except Exception:
        return []
    return rows


def _append_jsonl(path: Path, row: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(row, ensure_ascii=False) + "\n")


def _append_research_map_event(paths: ResearchQueuePaths, row: Dict[str, Any]) -> None:
    obj = dict(row)
    obj.setdefault("node_type", str(obj.get("type", "")).strip() or "event")
    payload = {"timestamp": _now_iso(), **obj}
    _append_jsonl(paths.research_map_jsonl, payload)


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except Exception:
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _safe_int(v: Any, default: int = 0) -> int:
    try:
        return int(v)
    except Exception:
        return default


@contextmanager
def _file_lock(lock_path: Path, timeout_sec: float = 5.0, poll_sec: float = 0.05):
    deadline = time.time() + max(0.1, _safe_float(timeout_sec, 5.0))
    while True:
        try:
            fd = os.open(str(lock_path), os.O_CREAT | os.O_EXCL | os.O_RDWR)
            break
        except FileExistsError:
            if time.time() >= deadline:
                raise TimeoutError(f"queue lock timeout: {lock_path}")
            time.sleep(max(0.01, _safe_float(poll_sec, 0.05)))
    try:
        os.write(fd, str(os.getpid()).encode("utf-8", errors="ignore"))
        yield
    finally:
        try:
            os.close(fd)
        finally:
            try:
                lock_path.unlink(missing_ok=True)
            except Exception:
                pass


def _default_index() -> Dict[str, List[str]]:
    return {"queued": [], "running": [], "done": [], "failed": [], "canceled": []}


def _normalize_status(v: Any) -> str:
    s = str(v or "queued").strip().lower()
    return s if s in {"queued", "running", "done", "failed", "canceled", "deferred"} else "queued"


def _normalize_research_phase(v: Any) -> str:
    phase = str(v or "exploration").strip().lower()
    return phase if phase in {"exploration", "exploitation", "validation"} else "exploration"


def _load_tasks_state(paths: ResearchQueuePaths) -> Tuple[Dict[str, Dict[str, Any]], Dict[str, List[str]]]:
    rows = _read_jsonl(paths.tasks_jsonl)
    tasks: Dict[str, Dict[str, Any]] = {}
    for row in rows:
        task_id = str(row.get("task_id", "")).strip()
        if task_id:
            tasks[task_id] = dict(row)
    raw_index = _read_json(paths.queue_index_json)
    index = _default_index()
    for key in index.keys():
        vals = raw_index.get(key, [])
        if isinstance(vals, list):
            index[key] = [str(x) for x in vals]

    known_ids = set(tasks.keys())
    clean_index = _default_index()
    for key, ids in index.items():
        clean_index[key] = [task_id for task_id in ids if task_id in known_ids]
    for task_id, task in tasks.items():
        status = _normalize_status(task.get("status"))
        if status in clean_index and task_id not in clean_index[status]:
            clean_index[status].append(task_id)
    return tasks, clean_index


def _save_index(paths: ResearchQueuePaths, index: Dict[str, List[str]]) -> None:
    payload: Dict[str, Any] = {}
    for key in _default_index().keys():
        vals = index.get(key, [])
        payload[key] = [str(x) for x in vals] if isinstance(vals, list) else []
    _write_json(paths.queue_index_json, payload)


def _task_family_id(kind: str, params: Dict[str, Any]) -> str:
    params_blob = json.dumps(params, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"{kind}:{hashlib.sha1(params_blob.encode('utf-8')).hexdigest()[:12]}"


def _task_dedupe_key(kind: str, params: Dict[str, Any], parent_task_id: str | None = None) -> str:
    params_blob = json.dumps(params, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    return f"{kind}|{params_blob}|{str(parent_task_id or '').strip()}"


def _default_result_ref(task_id: str) -> str:
    return f"artifacts/research/{_safe_slug(task_id)}/result.json"


class TokenBucket:
    def __init__(self, *, rate: float, burst: float, now_ts: float | None = None):
        self.rate = max(0.0, float(rate))
        self.burst = max(1.0, float(burst))
        self.tokens = self.burst
        self.last = float(time.time() if now_ts is None else now_ts)

    def allow(self, now_ts: float | None = None, cost: float = 1.0) -> bool:
        now = float(time.time() if now_ts is None else now_ts)
        elapsed = max(0.0, now - self.last)
        self.last = now
        self.tokens = min(self.burst, self.tokens + elapsed * self.rate)
        need = max(0.0, float(cost))
        if self.tokens >= need:
            self.tokens -= need
            return True
        return False


class QueueAdmissionController:
    def __init__(self):
        self.buckets = {
            "observer": TokenBucket(rate=3.0 / 60.0, burst=6.0),
            "evaluator": TokenBucket(rate=2.0 / 60.0, burst=4.0),
            "user": TokenBucket(rate=100.0 / 60.0, burst=100.0),
        }
        self.weights = {
            "gain": 0.5,
            "uncertainty": 0.2,
            "novelty": 0.2,
            "cost": 0.07,
            "risk": 0.03,
        }
        self.threshold = 0.05

    def compute_score(
        self,
        *,
        expected_gain: float,
        uncertainty: float,
        novelty: float,
        cost_estimate: float,
        risk: float,
    ) -> float:
        w = self.weights
        score = (
            w["gain"] * expected_gain
            + w["uncertainty"] * uncertainty
            + w["novelty"] * novelty
            - w["cost"] * cost_estimate
            - w["risk"] * risk
        )
        return _safe_float(score, 0.0)

    def allow_task(
        self,
        task: Dict[str, Any],
        *,
        family_failures: int = 0,
        now_ts: float | None = None,
    ) -> Tuple[bool, str, float]:
        source = str(task.get("source", "observer")).strip().lower() or "observer"
        bucket = self.buckets.get(source, self.buckets["observer"])
        if not bucket.allow(now_ts=now_ts):
            return False, "rate_limited", 0.0
        if int(family_failures) >= 3:
            return False, "cooldown_family", 0.0

        score = self.compute_score(
            expected_gain=_safe_float(task.get("expected_gain", 0.0), 0.0),
            uncertainty=_safe_float(task.get("uncertainty", 0.0), 0.0),
            novelty=_safe_float(task.get("novelty", 1.0), 1.0),
            cost_estimate=_safe_float(task.get("cost_estimate", 0.0), 0.0),
            risk=_safe_float(task.get("risk", 0.0), 0.0),
        )
        if score < self.threshold:
            return False, "score_too_low", score
        return True, "accepted", score


def _family_failure_counts(tasks: Dict[str, Dict[str, Any]]) -> Dict[str, int]:
    counts: Dict[str, int] = {}
    for task in tasks.values():
        family_id = str(task.get("family_id", "")).strip()
        if not family_id:
            continue
        if _normalize_status(task.get("status")) != "failed":
            continue
        counts[family_id] = counts.get(family_id, 0) + 1
    return counts


def _novelty_from_existing(tasks: Dict[str, Dict[str, Any]], family_id: str) -> float:
    if not family_id:
        return 1.0
    similar = 0
    for task in tasks.values():
        if str(task.get("family_id", "")).strip() == family_id:
            similar += 1
    return 1.0 / (1.0 + float(similar))


def _task_effective_priority(task: Dict[str, Any], *, now_ts: float | None = None, aging_factor: float = 0.01) -> float:
    now = float(time.time() if now_ts is None else now_ts)
    base = _safe_float(task.get("priority", 0.0), 0.0)
    attempt = max(0, _safe_int(task.get("attempt", 0), 0))
    decayed = base * (0.7 ** attempt)
    created_at = str(task.get("created_at", "")).strip()
    wait_minutes = 0.0
    try:
        if created_at:
            dt = datetime.fromisoformat(created_at.replace("Z", "+00:00"))
            wait_minutes = max(0.0, (now - dt.timestamp()) / 60.0)
    except Exception:
        wait_minutes = 0.0
    return decayed + max(0.0, _safe_float(aging_factor, 0.01)) * wait_minutes


def _phase_targets_default() -> Dict[str, float]:
    return {
        "exploration": 0.4,
        "exploitation": 0.4,
        "validation": 0.2,
    }


def enqueue_research_task_v01(
    *,
    kind: str,
    priority: float,
    params: Dict[str, Any] | None = None,
    research_phase: str = "exploration",
    source: str = "observer",
    parent_task_id: str | None = None,
    cycles: int = 0,
    expected_gain: float = 0.0,
    uncertainty: float = 0.0,
    cost_estimate: float = 0.0,
    risk: float = 0.0,
    root_dir: str = "no_stall/research/queue",
    admission: QueueAdmissionController | None = None,
    now_ts: float | None = None,
) -> Dict[str, Any]:
    paths = ensure_queue_dirs(root_dir)
    now_iso = _now_iso()
    now = float(time.time() if now_ts is None else now_ts)
    params_obj = dict(params or {})
    kind_s = str(kind).strip()
    family_id = _task_family_id(kind_s, params_obj)
    dedupe_key = _task_dedupe_key(kind_s, params_obj, parent_task_id)
    ctl = admission or QueueAdmissionController()

    with _file_lock(paths.queue_lock):
        tasks, index = _load_tasks_state(paths)
        for task in tasks.values():
            if str(task.get("dedupe_key", "")).strip() == dedupe_key and _normalize_status(task.get("status")) in {
                "queued",
                "running",
            }:
                return {"ok": False, "reason": "duplicate_active_task", "dedupe_key": dedupe_key}

        novelty = _novelty_from_existing(tasks, family_id)
        family_failures = _family_failure_counts(tasks).get(family_id, 0)
        draft = {
            "source": str(source).strip().lower() or "observer",
            "expected_gain": _safe_float(expected_gain, 0.0),
            "uncertainty": _safe_float(uncertainty, 0.0),
            "novelty": novelty,
            "cost_estimate": _safe_float(cost_estimate, 0.0),
            "risk": _safe_float(risk, 0.0),
        }
        accepted, reason, score = ctl.allow_task(draft, family_failures=family_failures, now_ts=now)
        if not accepted:
            return {"ok": False, "reason": reason, "admission_score": score, "family_id": family_id}

        task_id = f"task_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
        task = {
            "version": "v0.1",
            "task_id": task_id,
            "kind": kind_s,
            "research_phase": _normalize_research_phase(research_phase),
            "priority": _safe_float(priority, 0.0),
            "effective_priority": _safe_float(priority, 0.0),
            "params": params_obj,
            "cycles": max(0, _safe_int(cycles, 0)),
            "status": "queued",
            "source": str(source).strip().lower() or "observer",
            "parent_task_id": str(parent_task_id or "").strip() or None,
            "family_id": family_id,
            "dedupe_key": dedupe_key,
            "attempt": 0,
            "worker_id": None,
            "result_ref": None,
            "heartbeat_at": None,
            "cooldown_until": None,
            "expected_gain": _safe_float(expected_gain, 0.0),
            "uncertainty": _safe_float(uncertainty, 0.0),
            "novelty": novelty,
            "cost_estimate": _safe_float(cost_estimate, 0.0),
            "risk": _safe_float(risk, 0.0),
            "admission_score": score,
            "created_at": now_iso,
            "updated_at": now_iso,
        }
        tasks[task_id] = task
        index["queued"].append(task_id)
        _append_jsonl(paths.tasks_jsonl, task)
        _save_index(paths, index)
        _append_research_map_event(
            paths,
            {
                "type": "task_created",
                "task_id": task_id,
                "kind": kind_s,
                "research_phase": task["research_phase"],
                "source": task["source"],
                "parent_task_id": task["parent_task_id"],
                "priority": task["priority"],
                "family_id": family_id,
            },
        )
        return {"ok": True, "task_id": task_id, "task": task}


def lease_next_task_v01(
    *,
    root_dir: str = "no_stall/research/queue",
    now_ts: float | None = None,
    aging_factor: float = 0.01,
    worker_id: str | None = None,
    phase_targets: Dict[str, float] | None = None,
    phase_balance_weight: float = 1.0,
) -> Dict[str, Any]:
    paths = ensure_queue_dirs(root_dir)
    now = float(time.time() if now_ts is None else now_ts)
    now_iso = datetime.fromtimestamp(now, tz=timezone.utc).isoformat()
    with _file_lock(paths.queue_lock):
        tasks, index = _load_tasks_state(paths)
        targets = dict(_phase_targets_default())
        if isinstance(phase_targets, dict):
            for k in targets.keys():
                if k in phase_targets:
                    targets[k] = max(0.0, _safe_float(phase_targets.get(k), targets[k]))
        t_sum = sum(targets.values())
        if t_sum > 0:
            targets = {k: v / t_sum for k, v in targets.items()}

        running_counts = {"exploration": 0, "exploitation": 0, "validation": 0}
        running_total = 0
        for task_id in list(index.get("running", [])):
            task = tasks.get(task_id, {})
            if not task:
                continue
            phase = _normalize_research_phase(task.get("research_phase"))
            running_counts[phase] += 1
            running_total += 1

        candidates: List[Tuple[float, float, str]] = []
        for task_id in list(index.get("queued", [])):
            task = tasks.get(task_id, {})
            if not task:
                continue
            cooldown_until = str(task.get("cooldown_until", "") or "").strip()
            if cooldown_until:
                try:
                    if datetime.fromisoformat(cooldown_until.replace("Z", "+00:00")).timestamp() > now:
                        continue
                except Exception:
                    pass
            eff = _task_effective_priority(task, now_ts=now, aging_factor=aging_factor)
            phase = _normalize_research_phase(task.get("research_phase"))
            current_ratio = (running_counts.get(phase, 0) / float(running_total)) if running_total > 0 else 0.0
            deficit = targets.get(phase, 0.0) - current_ratio
            phase_bonus = max(0.0, deficit) * max(0.0, _safe_float(phase_balance_weight, 1.0))
            candidates.append((eff + phase_bonus, eff, task_id))
        if not candidates:
            return {"ok": False, "reason": "no_queued_tasks"}

        candidates.sort(key=lambda x: (x[0], x[1]), reverse=True)
        _, _, chosen_id = candidates[0]
        task = tasks[chosen_id]
        task["status"] = "running"
        if worker_id:
            task["worker_id"] = str(worker_id)
        task["effective_priority"] = _task_effective_priority(task, now_ts=now, aging_factor=aging_factor)
        task["heartbeat_at"] = now_iso
        task["updated_at"] = now_iso
        if chosen_id in index["queued"]:
            index["queued"].remove(chosen_id)
        if chosen_id not in index["running"]:
            index["running"].append(chosen_id)
        _append_jsonl(paths.tasks_jsonl, dict(task))
        _save_index(paths, index)
        return {"ok": True, "task_id": chosen_id, "task": task}


def heartbeat_task_v01(*, task_id: str, root_dir: str = "no_stall/research/queue", now_ts: float | None = None) -> Dict[str, Any]:
    paths = ensure_queue_dirs(root_dir)
    now = float(time.time() if now_ts is None else now_ts)
    now_iso = datetime.fromtimestamp(now, tz=timezone.utc).isoformat()
    with _file_lock(paths.queue_lock):
        tasks, index = _load_tasks_state(paths)
        task = tasks.get(task_id)
        if not task:
            return {"ok": False, "reason": "not_found", "task_id": task_id}
        if _normalize_status(task.get("status")) != "running":
            return {"ok": False, "reason": "not_running", "task_id": task_id}
        task["heartbeat_at"] = now_iso
        task["updated_at"] = now_iso
        _append_jsonl(paths.tasks_jsonl, dict(task))
        _save_index(paths, index)
        return {"ok": True, "task_id": task_id}


def complete_task_v01(
    *,
    task_id: str,
    result_ref: str | None = None,
    root_dir: str = "no_stall/research/queue",
) -> Dict[str, Any]:
    paths = ensure_queue_dirs(root_dir)
    now_iso = _now_iso()
    with _file_lock(paths.queue_lock):
        tasks, index = _load_tasks_state(paths)
        task = tasks.get(task_id)
        if not task:
            return {"ok": False, "reason": "not_found", "task_id": task_id}
        task["status"] = "done"
        task["result_ref"] = str(result_ref or "").strip() or str(task.get("result_ref") or "").strip() or _default_result_ref(task_id)
        task["updated_at"] = now_iso
        if task_id in index["running"]:
            index["running"].remove(task_id)
        if task_id not in index["done"]:
            index["done"].append(task_id)
        _append_jsonl(paths.tasks_jsonl, dict(task))
        _save_index(paths, index)
        _append_research_map_event(
            paths,
            {
                "type": "experiment_result",
                "task_id": task_id,
                "kind": str(task.get("kind", "")),
                "status": "done",
                "result_ref": str(task.get("result_ref", "")),
            },
        )
        return {"ok": True, "task_id": task_id}


def fail_task_v01(
    *,
    task_id: str,
    cooldown_minutes: float = 30.0,
    root_dir: str = "no_stall/research/queue",
) -> Dict[str, Any]:
    paths = ensure_queue_dirs(root_dir)
    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()
    with _file_lock(paths.queue_lock):
        tasks, index = _load_tasks_state(paths)
        task = tasks.get(task_id)
        if not task:
            return {"ok": False, "reason": "not_found", "task_id": task_id}
        task["status"] = "failed"
        task["attempt"] = max(0, _safe_int(task.get("attempt", 0), 0)) + 1
        if cooldown_minutes > 0:
            task["cooldown_until"] = (now.timestamp() + 60.0 * _safe_float(cooldown_minutes, 30.0))
            task["cooldown_until"] = datetime.fromtimestamp(task["cooldown_until"], timezone.utc).isoformat()
        task["updated_at"] = now_iso
        if task_id in index["running"]:
            index["running"].remove(task_id)
        if task_id not in index["failed"]:
            index["failed"].append(task_id)
        _append_jsonl(paths.tasks_jsonl, dict(task))
        _save_index(paths, index)
        return {"ok": True, "task_id": task_id}


def append_law_candidate_event_v01(
    *,
    task_id: str,
    law_id: str,
    summary: str = "",
    derived_from: str | None = None,
    metric: str = "",
    improvement: float | None = None,
    confidence: float | None = None,
    root_dir: str = "no_stall/research/queue",
) -> Dict[str, Any]:
    paths = ensure_queue_dirs(root_dir)
    metric_s = str(metric).strip()
    _append_research_map_event(
        paths,
        {
            "type": "law_candidate",
            "task_id": str(task_id),
            "law_id": str(law_id),
            "summary": str(summary),
            "derived_from": str(derived_from or task_id),
            "metric": metric_s or "score",
            "improvement": _safe_float(improvement, 0.0) if improvement is not None else None,
            "confidence": _safe_float(confidence, 0.0) if confidence is not None else None,
        },
    )
    return {"ok": True, "task_id": str(task_id), "law_id": str(law_id)}


def recover_stale_running_tasks_v01(
    *,
    heartbeat_timeout_sec: float = 300.0,
    root_dir: str = "no_stall/research/queue",
    now_ts: float | None = None,
) -> Dict[str, Any]:
    paths = ensure_queue_dirs(root_dir)
    now = float(time.time() if now_ts is None else now_ts)
    now_iso = datetime.fromtimestamp(now, tz=timezone.utc).isoformat()
    recovered: List[str] = []
    with _file_lock(paths.queue_lock):
        tasks, index = _load_tasks_state(paths)
        for task_id in list(index.get("running", [])):
            task = tasks.get(task_id, {})
            hb = str(task.get("heartbeat_at", "") or "").strip()
            if not hb:
                stale = True
            else:
                try:
                    stale = (now - datetime.fromisoformat(hb.replace("Z", "+00:00")).timestamp()) > _safe_float(
                        heartbeat_timeout_sec, 300.0
                    )
                except Exception:
                    stale = True
            if not stale:
                continue
            task["status"] = "queued"
            task["attempt"] = max(0, _safe_int(task.get("attempt", 0), 0)) + 1
            task["updated_at"] = now_iso
            task["heartbeat_at"] = None
            if task_id in index["running"]:
                index["running"].remove(task_id)
            if task_id not in index["queued"]:
                index["queued"].append(task_id)
            _append_jsonl(paths.tasks_jsonl, dict(task))
            recovered.append(task_id)
        _save_index(paths, index)
    return {"ok": True, "recovered_count": len(recovered), "task_ids": recovered}


def emit_event_v01(
    *,
    event_type: str,
    message: str,
    options: List[str] | None = None,
    payload: Dict[str, Any] | None = None,
    root_dir: str = "no_stall/research/queue",
) -> Dict[str, Any]:
    q = ensure_queue_dirs(root_dir)
    event_id = f"evt_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    body = {
        "version": "v0.1",
        "event_id": event_id,
        "created_at": _now_iso(),
        "type": str(event_type),
        "message": str(message),
        "options": [str(x) for x in (options or [])],
        "payload": dict(payload or {}),
        "status": "pending",
    }
    out = q.events_dir / f"{_safe_slug(event_id)}.json"
    _write_json(out, body)
    body["path"] = str(out)
    return body


def submit_command_v01(
    *,
    command: str,
    args: Dict[str, Any] | None = None,
    event_id: str | None = None,
    root_dir: str = "no_stall/research/queue",
) -> Dict[str, Any]:
    q = ensure_queue_dirs(root_dir)
    command_id = f"cmd_{datetime.now(timezone.utc).strftime('%Y%m%d_%H%M%S')}_{uuid.uuid4().hex[:6]}"
    body = {
        "version": "v0.1",
        "command_id": command_id,
        "created_at": _now_iso(),
        "event_id": (str(event_id).strip() if event_id else None),
        "command": str(command),
        "args": dict(args or {}),
        "status": "pending",
    }
    out = q.commands_dir / f"{_safe_slug(command_id)}.json"
    _write_json(out, body)
    body["path"] = str(out)
    return body


def list_pending_commands_v01(
    *,
    root_dir: str = "no_stall/research/queue",
    max_items: int = 20,
) -> List[Dict[str, Any]]:
    q = ensure_queue_dirs(root_dir)
    out: List[Dict[str, Any]] = []
    for path in sorted(q.commands_dir.glob("*.json"))[: max(1, int(max_items))]:
        row = _read_json(path)
        if not row:
            continue
        if str(row.get("status", "pending")).strip().lower() != "pending":
            continue
        row["path"] = str(path)
        out.append(row)
    return out


def ack_command_v01(
    *,
    command_id: str,
    result: Dict[str, Any] | None = None,
    root_dir: str = "no_stall/research/queue",
) -> Dict[str, Any]:
    q = ensure_queue_dirs(root_dir)
    cmd_file = q.commands_dir / f"{_safe_slug(command_id)}.json"
    if not cmd_file.exists():
        return {"ok": False, "reason": "not_found", "command_id": command_id}
    row = _read_json(cmd_file)
    row["status"] = "done"
    row["acked_at"] = _now_iso()
    row["result"] = dict(result or {})
    archived = q.archive_commands_dir / cmd_file.name
    _write_json(archived, row)
    cmd_file.unlink(missing_ok=True)
    return {"ok": True, "command_id": command_id, "archived_path": str(archived)}
