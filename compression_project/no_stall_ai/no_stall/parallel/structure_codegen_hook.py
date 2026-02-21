from __future__ import annotations

from typing import Any, Mapping, MutableMapping, Optional

from no_stall_ai.no_stall.codegen.structure_codegen import generate_code_safe


def attach_structure_codegen(
    ultra_payload: MutableMapping[str, Any],
    selected_mode_entry: Optional[Mapping[str, Any]],
    out_dir: str = "nostall_os/generated",
) -> MutableMapping[str, Any]:
    if not isinstance(selected_mode_entry, Mapping):
        return ultra_payload

    graph = selected_mode_entry.get("structure_graph")
    result = selected_mode_entry.get("structure_result")
    metadata = {
        "structure_strategy_mode": ultra_payload.get("structure_strategy_mode"),
        "router_selected_mode": ultra_payload.get("router_selected_mode"),
        "router_reason": ultra_payload.get("router_reason"),
        "router_dominant_cause": ultra_payload.get("router_dominant_cause"),
        "router_confidence": ultra_payload.get("router_confidence"),
    }
    codegen_path = generate_code_safe(
        structure_graph=graph if isinstance(graph, Mapping) else None,
        structure_result=result if isinstance(result, Mapping) else None,
        metadata=metadata,
        out_dir=out_dir,
    )
    if codegen_path:
        ultra_payload["codegen_output_path"] = codegen_path
        ultra_payload["codegen_generated"] = True
    else:
        ultra_payload["codegen_generated"] = False
    return ultra_payload
