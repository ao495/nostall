from __future__ import annotations

import hashlib
import subprocess
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence

from .update_manager_v01 import UpdateManagerV01


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _normalize_paths(paths: Sequence[str] | None) -> List[str]:
    if not paths:
        return []
    normalized: List[str] = []
    seen: set[str] = set()
    for item in paths:
        text = str(item).replace("\\", "/").strip().strip("/")
        if not text or text in seen:
            continue
        seen.add(text)
        normalized.append(text)
    return normalized


def _run_git_diff_name_only(
    *,
    repo_path: Path,
    include_paths: Sequence[str],
    diff_range: str,
) -> List[str]:
    cmd = ["git", "diff", "--name-only"]
    normalized_range = str(diff_range).strip()
    if normalized_range and normalized_range != "working_tree":
        cmd.append(normalized_range)
    cmd.append("--")
    cmd.extend(include_paths)

    completed = subprocess.run(
        cmd,
        cwd=repo_path,
        capture_output=True,
        text=True,
        check=True,
    )
    files: List[str] = []
    seen: set[str] = set()
    for line in completed.stdout.splitlines():
        item = line.strip().replace("\\", "/")
        if not item or item in seen:
            continue
        seen.add(item)
        files.append(item)

    # `git diff` does not include untracked files. For working-tree intake,
    # we explicitly merge untracked paths so registration can see new files.
    if not normalized_range or normalized_range == "working_tree":
        untracked_cmd = ["git", "ls-files", "--others", "--exclude-standard", "--", *include_paths]
        untracked = subprocess.run(
            untracked_cmd,
            cwd=repo_path,
            capture_output=True,
            text=True,
            check=True,
        )
        for line in untracked.stdout.splitlines():
            item = line.strip().replace("\\", "/")
            if not item or item in seen:
                continue
            seen.add(item)
            files.append(item)
    return files


def _filter_by_allowed_prefixes(
    changed_files: Sequence[str],
    *,
    allowed_prefixes: Sequence[str],
) -> tuple[List[str], List[str]]:
    allowed = _normalize_paths(allowed_prefixes)
    if not allowed:
        unique = _normalize_paths(changed_files)
        return unique, []

    kept: List[str] = []
    excluded: List[str] = []
    for item in _normalize_paths(changed_files):
        if any(item == prefix or item.startswith(prefix + "/") for prefix in allowed):
            kept.append(item)
        else:
            excluded.append(item)
    return kept, excluded


def _generate_update_id(*, layer: str, changed_files: Sequence[str], now: Optional[str] = None) -> str:
    timestamp = (now or _utc_now()).replace(":", "").replace("-", "")
    digest = hashlib.sha1("|".join(sorted(changed_files)).encode("utf-8")).hexdigest()[:10]
    return f"{layer}:{timestamp}:{digest}"


def build_update_metadata_from_git_diff(
    *,
    changed_files: Sequence[str],
    layer: str,
    diff_range: str = "working_tree",
    source: str = "git_diff",
    summary: str = "git diff registered update",
    created_at: Optional[str] = None,
    update_id: Optional[str] = None,
    excluded_files: Sequence[str] | None = None,
) -> Dict[str, Any]:
    normalized_changed = _normalize_paths(changed_files)
    if not normalized_changed:
        raise ValueError("changed_files must not be empty")

    normalized_layer = str(layer).strip() or "policy"
    created = created_at or _utc_now()
    metadata = {
        "update_id": update_id or _generate_update_id(layer=normalized_layer, changed_files=normalized_changed, now=created),
        "layer": normalized_layer,
        "summary": str(summary),
        "changed_files": normalized_changed,
        "source": str(source),
        "created_at": created,
        "diff_range": str(diff_range),
        "excluded_files": _normalize_paths(excluded_files or []),
    }
    return metadata


def register_update_from_git_diff(
    *,
    manager: UpdateManagerV01,
    repo_path: Path | str,
    layer: str,
    artifact_path: str,
    candidate_version: str,
    base_version: str,
    include_paths: Sequence[str],
    allowed_prefixes: Sequence[str] | None = None,
    diff_range: str = "working_tree",
    summary: str = "git diff registered update",
    strict_scope: bool = True,
) -> Dict[str, Any]:
    repo = Path(repo_path)
    normalized_include = _normalize_paths(include_paths)
    if not normalized_include:
        raise ValueError("include_paths must not be empty")

    changed = _run_git_diff_name_only(repo_path=repo, include_paths=normalized_include, diff_range=diff_range)
    if not changed:
        raise ValueError("no changed files detected for include_paths")

    scope_prefixes = _normalize_paths(allowed_prefixes) or normalized_include
    kept, excluded = _filter_by_allowed_prefixes(changed, allowed_prefixes=scope_prefixes)

    if strict_scope and excluded:
        raise ValueError(f"out-of-scope changed files detected: {excluded}")
    if not kept:
        raise ValueError("no in-scope changed files detected")

    metadata = build_update_metadata_from_git_diff(
        changed_files=kept,
        layer=layer,
        diff_range=diff_range,
        summary=summary,
        excluded_files=excluded,
    )

    registered = manager.register_update(
        update_id=str(metadata["update_id"]),
        layer=str(metadata["layer"]),
        artifact_path=artifact_path,
        candidate_version=candidate_version,
        base_version=base_version,
        metadata=metadata,
    )
    return {
        "registered": registered,
        "metadata": metadata,
        "changed_files": kept,
        "excluded_files": excluded,
    }
