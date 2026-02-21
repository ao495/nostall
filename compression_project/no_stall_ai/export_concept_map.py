"""Export NoStall world kernel to Mermaid/Graphviz/JSON."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Dict

BASE_DIR = Path("C:/Users/kuron/Desktop/gemini_test/compression_project/no_stall_ai/nostall_os")
STATE_PATH = BASE_DIR / "state" / "learning_state.json"
EXPORT_DIR = BASE_DIR / "exports"


def load_state() -> Dict[str, Any]:
    try:
        if STATE_PATH.exists():
            return json.loads(STATE_PATH.read_text(encoding="utf-8"))
    except Exception:
        pass
    return {}


def export_json(state: Dict[str, Any]) -> str:
    payload = {
        "world_kernel": state.get("world_kernel", {}),
        "meta_concepts": state.get("meta_concepts", {}),
    }
    return json.dumps(payload, ensure_ascii=False, indent=2)


def export_mermaid(state: Dict[str, Any]) -> str:
    wk = state.get("world_kernel", {})
    links = wk.get("links", {}) if isinstance(wk, dict) else {}
    lines = ["graph TD"]
    for key, weight in links.items():
        if "::" not in key:
            continue
        src, dst = key.split("::", 1)
        lines.append(f"  {src} -->|{weight}| {dst}")
    return "\n".join(lines)


def export_graphviz(state: Dict[str, Any]) -> str:
    wk = state.get("world_kernel", {})
    links = wk.get("links", {}) if isinstance(wk, dict) else {}
    lines = ["digraph NoStall {", "  rankdir=LR;"]
    for key, weight in links.items():
        if "::" not in key:
            continue
        src, dst = key.split("::", 1)
        lines.append(f'  "{src}" -> "{dst}" [label="{weight}"];')
    lines.append("}")
    return "\n".join(lines)


def main() -> None:
    state = load_state()
    EXPORT_DIR.mkdir(parents=True, exist_ok=True)
    (EXPORT_DIR / "concept_map.json").write_text(export_json(state), encoding="utf-8")
    (EXPORT_DIR / "concept_map.mmd").write_text(export_mermaid(state), encoding="utf-8")
    (EXPORT_DIR / "concept_map.dot").write_text(export_graphviz(state), encoding="utf-8")


if __name__ == "__main__":
    main()
