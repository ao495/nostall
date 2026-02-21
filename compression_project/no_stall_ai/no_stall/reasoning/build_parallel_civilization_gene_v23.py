from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List


DEFAULT_MULTI_COMPARE_JSON = Path("no_stall/reasoning/output/convergence_parallel_multi_compare_v22.json")
DEFAULT_OUTPUT_JSON = Path("no_stall/reasoning/output/convergence_parallel_civilization_gene_v23.json")


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return obj if isinstance(obj, dict) else {}


def _to_float(v: Any, default: float = 0.0) -> float:
    try:
        x = float(v)
    except (TypeError, ValueError):
        return default
    if x != x or x in (float("inf"), float("-inf")):
        return default
    return x


def _clamp01(v: float) -> float:
    return max(0.0, min(1.0, _to_float(v, 0.0)))


def _extract_winner_profile_row(payload: Dict[str, Any]) -> Dict[str, Any]:
    winner = payload.get("winner", {}) if isinstance(payload.get("winner"), dict) else {}
    winner_profile = str(winner.get("profile", ""))
    profiles = payload.get("profiles", []) if isinstance(payload.get("profiles"), list) else []
    for row in profiles:
        if isinstance(row, dict) and str(row.get("profile", "")) == winner_profile:
            return row
    return winner if isinstance(winner, dict) else {}


def build_parallel_civilization_gene_v23(
    *,
    multi_compare_json: Path,
    output_json: Path,
    top_n: int = 4,
) -> Path:
    payload = _read_json(multi_compare_json)
    winner = _extract_winner_profile_row(payload)
    winner_contrib = (
        winner.get("winner_contributions", {})
        if isinstance(winner.get("winner_contributions"), dict)
        else {}
    )
    selected_traits = (
        winner.get("selected_traits", {})
        if isinstance(winner.get("selected_traits"), dict)
        else {}
    )

    gene_axes = [
        ("policy_net", "policy"),
        ("evolution_net", "evolution"),
        ("civilization_trend_net", "civilization_trend"),
        ("driver_affinity_net", "driver_affinity"),
    ]

    signature: List[Dict[str, Any]] = []
    for key, name in gene_axes:
        v = _to_float(winner_contrib.get(key, 0.0), 0.0)
        direction = "neutral"
        if v > 0:
            direction = "positive"
        elif v < 0:
            direction = "negative"
        signature.append(
            {
                "gene": name,
                "key": key,
                "value": v,
                "direction": direction,
                "strength": abs(v),
            }
        )
    signature_sorted = sorted(signature, key=lambda x: _to_float(x.get("strength", 0.0), 0.0), reverse=True)
    top = signature_sorted[: max(1, int(top_n))]

    pos_sum = sum(max(0.0, _to_float(x.get("value", 0.0), 0.0)) for x in signature)
    neg_sum = sum(abs(min(0.0, _to_float(x.get("value", 0.0), 0.0))) for x in signature)
    net_sum = sum(_to_float(x.get("value", 0.0), 0.0) for x in signature)
    stability_index = _clamp01(0.5 + net_sum * 2.5 - neg_sum * 0.8)

    traits: List[str] = []
    if bool(selected_traits.get("conservative", False)):
        traits.append("conservative")
    if bool(selected_traits.get("depth_heavy", False)):
        traits.append("depth_heavy")
    if bool(selected_traits.get("reset_heavy", False)):
        traits.append("reset_heavy")
    trait_name = str(selected_traits.get("name", "")).strip()
    if trait_name:
        traits.append(f"name:{trait_name}")

    dominant_gene = top[0] if top else {"gene": "-", "value": 0.0, "strength": 0.0, "direction": "neutral"}
    explanation = (
        f"winner={str(winner.get('profile', '-'))}, dominant_gene={str(dominant_gene.get('gene', '-'))}, "
        f"stability_index={stability_index:.3f}, traits={','.join(traits) if traits else '-'}"
    )

    out = {
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "v2.3",
        "source_multi_compare": str(multi_compare_json),
        "winner_profile": str(winner.get("profile", "-")),
        "winner_branch_id": str(winner.get("selected_branch_id", "-")),
        "winner_contributions": winner_contrib,
        "selected_traits": selected_traits,
        "trait_signature": traits,
        "gene_signature_top": top,
        "dominant_gene": dominant_gene,
        "contribution_summary": {
            "positive_sum": pos_sum,
            "negative_sum": neg_sum,
            "net_sum": net_sum,
            "stability_index": stability_index,
        },
        "explanation": explanation,
    }

    output_json.parent.mkdir(parents=True, exist_ok=True)
    output_json.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    return output_json


def main() -> None:
    p = argparse.ArgumentParser(description="Build civilization gene signature from v2.2 compare output.")
    p.add_argument("--multi-compare-json", default=str(DEFAULT_MULTI_COMPARE_JSON))
    p.add_argument("--output-json", default=str(DEFAULT_OUTPUT_JSON))
    p.add_argument("--top-n", type=int, default=4)
    args = p.parse_args()

    out = build_parallel_civilization_gene_v23(
        multi_compare_json=Path(args.multi_compare_json),
        output_json=Path(args.output_json),
        top_n=max(1, int(args.top_n)),
    )
    payload = _read_json(out)
    print(f"convergence_parallel_civilization_gene_json={out}")
    print(f"civilization_gene_winner={str(payload.get('winner_profile', '-'))}")
    print(
        "civilization_gene_stability_index="
        f"{_to_float((payload.get('contribution_summary', {}) or {}).get('stability_index', 0.0), 0.0):.6f}"
    )


if __name__ == "__main__":
    main()

