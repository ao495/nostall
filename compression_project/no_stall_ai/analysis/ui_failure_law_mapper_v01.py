from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List


def load_law_definitions(path: str | Path = "analysis/ui_failure_laws_v01.json") -> Dict[str, Any]:
    return json.loads(Path(path).read_text(encoding="utf-8"))


def map_classifier_results_to_laws(
    classifier_payload: Dict[str, Any],
    law_definitions: Dict[str, Any],
) -> Dict[str, Any]:
    laws = law_definitions.get("laws", {})
    subtype_to_laws = law_definitions.get("subtype_to_laws", {})
    law_counts: Dict[str, int] = {}
    scenario_to_laws: List[Dict[str, Any]] = []

    for item in classifier_payload.get("results", []):
        subtype = str(item.get("failure_type", "unknown_generic"))
        scenario = str(item.get("scenario", ""))
        law_ids = list(subtype_to_laws.get(subtype, []))
        if not law_ids and subtype == "unknown_generic":
            law_ids = []
        for law_id in law_ids:
            law_counts[law_id] = law_counts.get(law_id, 0) + 1
        scenario_to_laws.append(
            {
                "scenario": scenario,
                "failure_family": item.get("failure_family", "other"),
                "failure_type": subtype,
                "laws": law_ids,
                "law_titles": [laws[law_id]["title"] for law_id in law_ids if law_id in laws],
            }
        )

    sorted_law_counts = dict(sorted(law_counts.items(), key=lambda kv: (-kv[1], kv[0])))
    top_laws = [
        {
            "law_id": law_id,
            "count": count,
            "title": laws.get(law_id, {}).get("title", law_id),
            "summary": laws.get(law_id, {}).get("summary", ""),
        }
        for law_id, count in list(sorted_law_counts.items())[:10]
    ]
    return {
        "version": "ui_failure_law_map_v01",
        "law_counts": sorted_law_counts,
        "scenario_to_laws": scenario_to_laws,
        "top_laws": top_laws,
        "laws": laws,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="Map classified UI failures to failure laws.")
    parser.add_argument("--classifier-json", required=True)
    parser.add_argument("--laws-path", default="analysis/ui_failure_laws_v01.json")
    parser.add_argument("--output-dir", required=True)
    args = parser.parse_args()

    classifier_payload = json.loads(Path(args.classifier_json).read_text(encoding="utf-8"))
    law_definitions = load_law_definitions(args.laws_path)
    payload = map_classifier_results_to_laws(classifier_payload, law_definitions)

    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    output_path = output_dir / "ui_failure_law_map_v01.json"
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"law_map_json={output_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
