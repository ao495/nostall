"""Utility for composing DriverMini specs and emitting hybrid YAML/JSON manifests."""

from __future__ import annotations

import json
import uuid
from copy import deepcopy
from dataclasses import dataclass
from datetime import datetime
from typing import Iterable, List, Mapping, Optional

import yaml


def _iso_ts() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


@dataclass
class IoSchemaField:
    name: str
    type: str
    required: bool = True
    description: Optional[str] = None

    def as_dict(self) -> Mapping[str, object]:
        result = {"name": self.name, "type": self.type, "required": self.required}
        if self.description:
            result["description"] = self.description
        return result


@dataclass
class TriggerDefinition:
    trigger_type: str
    condition: str
    action: str
    note: Optional[str] = None

    def as_dict(self) -> Mapping[str, str]:
        result = {
            "trigger_type": self.trigger_type,
            "condition": self.condition,
            "action": self.action,
        }
        if self.note:
            result["note"] = self.note
        return result


@dataclass
class RetryPolicy:
    policy: str = "linear"
    max_attempts: int = 3
    backoff_seconds: float = 1.0

    def as_dict(self) -> Mapping[str, object]:
        return {
            "policy": self.policy,
            "max_attempts": self.max_attempts,
            "backoff_seconds": self.backoff_seconds,
        }


class DriverMiniTemplate:
    """Builder for the Hybrid DriverMini manifest described in NoStall's Driver OS vision."""

    def __init__(
        self,
        target_type: str,
        target_name: str,
        endpoint: str,
        capabilities: Optional[Iterable[str]] = None,
        driver_version: str = "1.0.0",
        notes: str = "",
    ) -> None:
        self.driver_id = str(uuid.uuid4())
        self.driver_version = driver_version
        self.created_at = _iso_ts()
        self.updated_at = self.created_at
        self.notes = notes
        self.capabilities = list(capabilities or [])
        self._pipeline_hooks: List[Mapping[str, object]] = []
        self._spec = {
            "driver_id": self.driver_id,
            "driver_version": self.driver_version,
            "created_at": self.created_at,
            "updated_at": self.updated_at,
            "target": {
                "type": target_type,
                "name": target_name,
                "endpoint": endpoint,
                "capabilities": self.capabilities,
            },
            "io_pattern": {
                "input_schema": [],
                "output_schema": [],
                "triggers": [],
            },
            "protocol": {
                "transport": "http",
                "auth": "none",
                "retry": RetryPolicy().as_dict(),
                "timeout_ms": 5000,
            },
            "syncfield_metrics": {
                "stability": 0.5,
                "latency_score": 0.5,
                "error_rate": 0.0,
                "coherence": 0.5,
                "sync_sigma": 0.0,
            },
            "diff_patch": {
                "last_patch_id": None,
                "patch_history": [],
            },
            "rollback": {
                "enabled": True,
                "rollback_points": [],
            },
            "tests": {
                "sanity": [],
                "integration": [],
                "edge_cases": [],
            },
            "notes": self.notes,
            "pipeline_hooks": self._pipeline_hooks,
        }

    def _touch(self) -> None:
        self.updated_at = _iso_ts()
        self._spec["updated_at"] = self.updated_at

    def add_input_schema(
        self,
        name: str,
        type: str,
        required: bool = True,
        description: Optional[str] = None,
    ) -> DriverMiniTemplate:
        field = IoSchemaField(name=name, type=type, required=required, description=description)
        self._spec["io_pattern"]["input_schema"].append(field.as_dict())
        self._touch()
        return self

    def add_output_schema(
        self,
        name: str,
        type: str,
        description: Optional[str] = None,
    ) -> DriverMiniTemplate:
        field = IoSchemaField(name=name, type=type, required=False, description=description)
        self._spec["io_pattern"]["output_schema"].append(field.as_dict())
        self._touch()
        return self

    def add_trigger(
        self,
        trigger_type: str,
        condition: str,
        action: str,
        note: Optional[str] = None,
    ) -> DriverMiniTemplate:
        trigger = TriggerDefinition(trigger_type, condition, action, note)
        self._spec["io_pattern"]["triggers"].append(trigger.as_dict())
        self._touch()
        return self

    def configure_protocol(
        self,
        transport: str,
        auth: str,
        retry: Optional[RetryPolicy] = None,
        timeout_ms: int = 5000,
    ) -> DriverMiniTemplate:
        self._spec["protocol"].update(
            {
                "transport": transport,
                "auth": auth,
                "retry": (retry or RetryPolicy()).as_dict(),
                "timeout_ms": timeout_ms,
            }
        )
        self._touch()
        return self

    def update_syncfield_metrics(
        self,
        stability: Optional[float] = None,
        latency_score: Optional[float] = None,
        error_rate: Optional[float] = None,
        coherence: Optional[float] = None,
        sync_sigma: Optional[float] = None,
    ) -> DriverMiniTemplate:
        metrics = self._spec["syncfield_metrics"]
        override = {
            "stability": stability,
            "latency_score": latency_score,
            "error_rate": error_rate,
            "coherence": coherence,
            "sync_sigma": sync_sigma,
        }
        for key, value in override.items():
            if value is not None:
                metrics[key] = value
        self._touch()
        return self

    def record_patch(
        self,
        patch_id: str,
        diff: str,
        reason: str,
        score_change: float,
    ) -> DriverMiniTemplate:
        entry = {
            "patch_id": patch_id,
            "reason": reason,
            "diff": diff,
            "applied_at": _iso_ts(),
            "score_change": score_change,
        }
        self._spec["diff_patch"]["patch_history"].append(entry)
        self._spec["diff_patch"]["last_patch_id"] = patch_id
        self._touch()
        return self

    def register_rollback_point(
        self,
        version: str,
        stability: float,
        metadata: Optional[Mapping[str, object]] = None,
    ) -> DriverMiniTemplate:
        payload = {
            "version": version,
            "stability": stability,
            "recorded_at": _iso_ts(),
        }
        if metadata:
            payload["metadata"] = metadata
        self._spec["rollback"]["rollback_points"].append(payload)
        self._touch()
        return self

    def add_test(self, phase: str, description: str) -> DriverMiniTemplate:
        bucket = self._spec["tests"].get(phase)
        if bucket is None:
            raise ValueError(f"Unknown test phase: {phase}")
        bucket.append(description)
        self._touch()
        return self

    def add_pipeline_hook(self, hook_name: str, description: str, parameters: Optional[Mapping[str, object]] = None) -> DriverMiniTemplate:
        hook = {"name": hook_name, "description": description, "parameters": parameters or {}}
        self._pipeline_hooks.append(hook)
        self._touch()
        return self

    def set_notes(self, notes: str) -> DriverMiniTemplate:
        self._spec["notes"] = notes
        self.notes = notes
        self._touch()
        return self

    def to_dict(self) -> Mapping[str, object]:
        return deepcopy(self._spec)

    def to_json(self, **kwargs) -> str:
        return json.dumps(self.to_dict(), **kwargs)

    def to_yaml(self, **kwargs) -> str:
        return yaml.safe_dump(self.to_dict(), sort_keys=False, **kwargs)


def build_cursor_driver_template() -> DriverMiniTemplate:
    template = DriverMiniTemplate(
        target_type="device",
        target_name="Cursor",
        endpoint="cursor://local",
        capabilities=["read", "write", "event", "command"],
        notes="Cursor is the first reference device to prove the DriverMini lifecycle.",
    )
    template.add_input_schema("cursor_command", "string", True, "Natural-language instruction for Cursor.")
    template.add_input_schema("context", "json", False, "Ambient metadata passed from Mini.")
    template.add_output_schema("ack", "string", "Acknowledgement channel for Cursor feedback.")
    template.add_output_schema("trace", "json", "Structured activity log for pipeline scoring.")
    template.add_trigger(
        "event",
        condition="cursor_command != ''",
        action="invoke_mini",
        note="Mini normalizes instructions before dispatch.",
    )
    template.configure_protocol("custom", "device_pairing", RetryPolicy(policy="exponential", max_attempts=5, backoff_seconds=0.5), timeout_ms=20000)
    template.update_syncfield_metrics(stability=0.82, latency_score=0.73, coherence=0.88, sync_sigma=0.12)
    template.add_test("sanity", "Cursor command/ack path rounds trip without error.")
    template.add_test("integration", "Mini diff loop annotates Cursor events and logs to pipeline_history.")
    template.add_pipeline_hook(
        "cursor_command_dispatch",
        "Dispatches natural-language command to the Cursor driver and records scores for SyncField.",
        parameters={"priority": "high", "timeout_ms": 20000},
    )
    return template


if __name__ == "__main__":
    template = build_cursor_driver_template()
    print("# DriverMini Hybrid Manifest (Cursor)")
    print(template.to_yaml())
