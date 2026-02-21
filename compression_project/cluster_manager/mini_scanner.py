# cluster_manager/mini_scanner.py
from __future__ import annotations
import os
import json
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import List, Dict

ROOT_DIR = Path(__file__).resolve().parents[1]
SCRIPTS_DIR = ROOT_DIR / "scripts"
CACHE_DIR = ROOT_DIR / ".nostall"
CACHE_FILE = CACHE_DIR / "cluster_minis.json"


@dataclass
class MiniInfo:
    id: str          # 例: hub, commander, clarify_001
    role: str        # 例: hub, commander, clarify, commit, projectmap, other
    script: str      # PS1のパス（相対）
    priority: int    # 起動順の優先度（小さいほど先に起動）


ROLE_KEYWORDS = [
    ("hub", "hub"),
    ("router", "router"),
    ("commander", "commander"),
    ("shadow_commander", "shadow_commander"),
    ("project_map", "projectmap"),
    ("projectmap", "projectmap"),
    ("log_curator", "log_curator"),
    ("health", "health"),
    ("test_runner", "test_runner"),
    ("clarify", "clarify"),
    ("commit", "commit"),
]


def infer_role_from_name(name: str) -> str:
    lower = name.lower()
    for key, role in ROLE_KEYWORDS:
        if key in lower:
            return role
    return "other"


def infer_id_from_name(name: str, role: str) -> str:
    # run_mini_clarify_001 → clarify_001
    base = name
    if base.startswith("run_"):
        base = base[len("run_"):]
    if base.startswith("mini_"):
        base = base[len("mini_"):]
    # roleが含まれている場合はそこから後ろをIDにする
    if role != "other" and role in base:
        idx = base.find(role)
        suffix = base[idx + len(role):].lstrip("_")
        return f"{role}_{suffix}" if suffix else role
    return base


def priority_for_role(role: str) -> int:
    # 起動順: hub → router → commander → shadow_commander → projectmap → log_curator → health → test_runner → その他Mini
    order = {
        "hub": 0,
        "router": 10,
        "commander": 20,
        "shadow_commander": 25,
        "projectmap": 30,
        "log_curator": 35,
        "health": 36,
        "test_runner": 37,
        "clarify": 40,
        "commit": 50,
        "other": 60,
    }
    return order.get(role, 90)


def scan_scripts() -> List[MiniInfo]:
    minis: List[MiniInfo] = []
    if not SCRIPTS_DIR.exists():
        print(f"[mini_scanner] scripts dir not found: {SCRIPTS_DIR}")
        return minis

    for ps1 in SCRIPTS_DIR.glob("*.ps1"):
        name = ps1.stem  # run_hub, run_commander, run_mini_clarify_001, ...
        role = infer_role_from_name(name)
        mini_id = infer_id_from_name(name, role)
        priority = priority_for_role(role)
        rel_path = os.path.relpath(ps1, ROOT_DIR)

        minis.append(MiniInfo(id=mini_id, role=role, script=rel_path, priority=priority))

    minis.sort(key=lambda m: m.priority)
    return minis


def save_cache(minis: List[MiniInfo]) -> None:
    CACHE_DIR.mkdir(exist_ok=True)
    data = [asdict(m) for m in minis]
    with CACHE_FILE.open("w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def load_cache() -> List[MiniInfo]:
    if not CACHE_FILE.exists():
        return []
    with CACHE_FILE.open("r", encoding="utf-8") as f:
        data = json.load(f)
    minis = [MiniInfo(**item) for item in data]
    minis.sort(key=lambda m: m.priority)
    return minis


def scan_and_cache() -> List[MiniInfo]:
    minis = scan_scripts()
    save_cache(minis)
    return minis

