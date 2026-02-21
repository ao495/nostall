"""Bridge structure-node constraints to LawEngine-friendly law candidates."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Dict, Iterable, List, Tuple
import hashlib
import re


_EXPR_RE = re.compile(r"^\s*([A-Za-z_][A-Za-z0-9_\.-]*)\s*(>=|<=|==|!=|>|<|=)\s*(.+?)\s*$")


@dataclass(frozen=True)
class ConstraintTerm:
    """Normalized constraint expression."""

    key: str
    operator: str
    value: Any


def _to_scalar(raw: str) -> Any:
    token = raw.strip()
    lowered = token.lower()
    if lowered in {"true", "false"}:
        return lowered == "true"
    try:
        if "." in token:
            return float(token)
        return int(token)
    except ValueError:
        return token


def parse_constraint_expr(expr: str) -> ConstraintTerm:
    """Parse one constraint string into key/operator/value."""
    text = expr.strip()
    if not text:
        raise ValueError("empty constraint")

    match = _EXPR_RE.match(text)
    if match:
        key, operator, value = match.groups()
        return ConstraintTerm(key=key, operator=operator, value=_to_scalar(value))

    # Bare token -> treat as boolean flag.
    return ConstraintTerm(key=text, operator="==", value=True)


def constraints_to_conditions(constraints: Iterable[str]) -> Dict[str, Any]:
    """Convert constraint list to LawEngine-like conditions dict."""
    conditions: Dict[str, Any] = {}
    extended: Dict[str, Dict[str, Any]] = {}

    for item in constraints:
        term = parse_constraint_expr(item)
        if term.operator in {"==", "="}:
            conditions[term.key] = term.value
            continue

        # For threshold-like fields keep top-level key where possible.
        if term.key == "min_confidence" and isinstance(term.value, (int, float)):
            conditions[term.key] = float(term.value)
            continue

        extended[term.key] = {"operator": term.operator, "value": term.value}

    if extended:
        conditions["_expr"] = extended
    return conditions


def node_to_law_candidate(node: Dict[str, Any]) -> Dict[str, Any]:
    """Build a law candidate object from one structure node."""
    node_id = str(node.get("id", "unknown_node"))
    node_type = str(node.get("type", "Process"))
    intent = str(node.get("intent", "")).strip()
    constraints = node.get("constraints") or []
    if not isinstance(constraints, list):
        constraints = []
    constraints = [str(v) for v in constraints if str(v).strip()]

    law_id_seed = f"{node_id}|{node_type}|{intent}|{'|'.join(constraints)}"
    law_id = "lawnode_" + hashlib.sha1(law_id_seed.encode("utf-8")).hexdigest()[:12]

    confidence = 0.5
    risk = node.get("risk")
    if isinstance(risk, (int, float)):
        # Lower risk can be promoted to higher confidence conservatively.
        confidence = max(0.2, min(0.9, 0.7 - float(risk) * 0.4))

    effect = intent if intent else f"Apply node {node_id} ({node_type})"

    return {
        "law_id": law_id,
        "name": f"NodeLaw:{node_type}:{node_id}",
        "type": "structure_node",
        "conditions": constraints_to_conditions(constraints),
        "effect": effect,
        "confidence": round(confidence, 6),
        "source_pattern": node_id,
        "metadata": {
            "node_type": node_type,
            "raw_constraints": constraints,
            "io_schema": node.get("io_schema", {}),
            "cost": node.get("cost"),
            "risk": node.get("risk"),
        },
    }


def graph_to_law_candidates(graph: Dict[str, Any]) -> Tuple[List[Dict[str, Any]], List[str]]:
    """Convert structure graph to law candidates.

    Returns:
        laws: converted law candidates
        errors: node-level validation errors
    """
    nodes = graph.get("nodes") or []
    if not isinstance(nodes, list):
        return [], ["nodes must be a list"]

    laws: List[Dict[str, Any]] = []
    errors: List[str] = []
    for idx, node in enumerate(nodes):
        if not isinstance(node, dict):
            errors.append(f"node[{idx}] is not an object")
            continue
        if not node.get("id") or not node.get("type") or not node.get("intent"):
            errors.append(f"node[{idx}] missing required id/type/intent")
            continue
        try:
            laws.append(node_to_law_candidate(node))
        except ValueError as exc:
            errors.append(f"node[{idx}] constraint parse error: {exc}")
    return laws, errors
