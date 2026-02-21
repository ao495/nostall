from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

from .dictionary_absorber_v01 import absorb_entry


def _read_json(path: Path) -> Any:
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def _write_json(path: Path, payload: Dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def run_dictionary_absorb_v01(
    *,
    input_json: Path,
    dictionary_dir: Path,
    output_json: Path,
) -> Path:
    obj = _read_json(input_json)
    if obj is None:
        payload = {"status": "skipped", "reason": "input_not_found_or_invalid", "processed": 0, "results": []}
        _write_json(output_json, payload)
        return output_json

    entries: List[Dict[str, Any]]
    if isinstance(obj, dict):
        wrapped = obj.get("entries")
        if isinstance(wrapped, list):
            entries = [x for x in wrapped if isinstance(x, dict)]
        else:
            entries = [obj]
    elif isinstance(obj, list):
        entries = [x for x in obj if isinstance(x, dict)]
    else:
        entries = []

    results: List[Dict[str, Any]] = []
    for e in entries:
        results.append(absorb_entry(e, dictionary_dir=dictionary_dir))

    summary = {
        "status": "ok",
        "processed": len(entries),
        "absorbed_new": sum(1 for r in results if str(r.get("status", "")) == "absorbed_new"),
        "merged_partial": sum(1 for r in results if str(r.get("status", "")) == "merged_partial"),
        "skipped": sum(1 for r in results if str(r.get("status", "")) == "skipped"),
        "rejected": sum(1 for r in results if str(r.get("status", "")) == "rejected"),
        "results": results,
    }
    _write_json(output_json, summary)
    return output_json


def main() -> None:
    p = argparse.ArgumentParser(description="Absorb net-mini knowledge into dictionary mini (v0.1).")
    p.add_argument("--input-json", default="no_stall/reasoning/output/net_mini_knowledge_v01.json")
    p.add_argument("--dictionary-dir", default="no_stall/dictionary")
    p.add_argument("--output-json", default="no_stall/dictionary/dictionary_absorb_result_v01.json")
    args = p.parse_args()

    out = run_dictionary_absorb_v01(
        input_json=Path(args.input_json),
        dictionary_dir=Path(args.dictionary_dir),
        output_json=Path(args.output_json),
    )
    print(f"dictionary_absorb_result={out}")


if __name__ == "__main__":
    main()
