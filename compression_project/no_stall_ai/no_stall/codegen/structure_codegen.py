from __future__ import annotations

from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Mapping, Optional
import ast
import re


def _safe_name(node_id: str) -> str:
    token = re.sub(r"[^0-9a-zA-Z_]+", "_", str(node_id).strip())
    if not token:
        token = "node"
    if token[0].isdigit():
        token = f"n_{token}"
    return token.lower()


def _safe_field_name(name: str) -> str:
    token = re.sub(r"[^0-9a-zA-Z_]+", "_", str(name).strip())
    if not token:
        token = "field"
    if token[0].isdigit():
        token = f"f_{token}"
    return token


def _pascal_name(token: str) -> str:
    parts = [p for p in _safe_name(token).split("_") if p]
    if not parts:
        return "Node"
    return "".join(p[:1].upper() + p[1:] for p in parts)


def _index_nodes(structure_graph: Mapping[str, Any]) -> dict[str, Mapping[str, Any]]:
    nodes = structure_graph.get("nodes")
    if not isinstance(nodes, list):
        return {}
    out: dict[str, Mapping[str, Any]] = {}
    for node in nodes:
        if isinstance(node, Mapping) and isinstance(node.get("id"), str):
            out[node["id"]] = node
    return out


def _route_nodes(structure_graph: Mapping[str, Any], structure_result: Optional[Mapping[str, Any]]) -> list[str]:
    if isinstance(structure_result, Mapping):
        path = structure_result.get("path")
        if isinstance(path, list):
            route = [str(item) for item in path if str(item)]
            if route:
                return route
    start = structure_graph.get("start")
    goal = structure_graph.get("goal")
    if isinstance(start, str) and start and isinstance(goal, str) and goal:
        if start == goal:
            return [start]
        return [start, goal]
    return []


def _node_comment_lines(node: Mapping[str, Any]) -> list[str]:
    lines: list[str] = []
    intent = str(node.get("intent") or "")
    if intent:
        lines.append(f'    """{intent}"""')
    else:
        lines.append('    """Auto-generated node step."""')
    constraints = node.get("constraints")
    if isinstance(constraints, list) and constraints:
        joined = ", ".join(str(c) for c in constraints if str(c))
        lines.append(f"    # TODO: constraints: {joined}")
    io_schema = node.get("io_schema")
    if isinstance(io_schema, Mapping) and io_schema:
        lines.append("    # TODO: io_schema validation")
    return lines


def _normalize_io_schema(node: Mapping[str, Any]) -> tuple[dict[str, str], dict[str, str]]:
    io_schema = node.get("io_schema")
    if not isinstance(io_schema, Mapping):
        return {}, {}
    input_raw = io_schema.get("input")
    if not isinstance(input_raw, Mapping):
        input_raw = io_schema.get("inputs")
    output_raw = io_schema.get("output")
    if not isinstance(output_raw, Mapping):
        output_raw = io_schema.get("outputs")

    in_schema: dict[str, str] = {}
    out_schema: dict[str, str] = {}
    if isinstance(input_raw, Mapping):
        for k, v in input_raw.items():
            key = str(k).strip()
            if key:
                in_schema[key] = str(v)
    if isinstance(output_raw, Mapping):
        for k, v in output_raw.items():
            key = str(k).strip()
            if key:
                out_schema[key] = str(v)
    return in_schema, out_schema


def _map_type_expr(expr: str) -> str:
    token = str(expr or "").strip()
    if not token:
        return "Any"

    low = token.lower()
    base_map = {
        "str": "str",
        "string": "str",
        "int": "int",
        "integer": "int",
        "float": "float",
        "number": "float",
        "bool": "bool",
        "boolean": "bool",
        "any": "Any",
        "dict": "Dict[str, Any]",
        "object": "Dict[str, Any]",
        "list": "List[Any]",
        "array": "List[Any]",
    }
    if low in base_map:
        return base_map[low]

    normalized = re.sub(r"\blist\s*\[", "List[", token, flags=re.IGNORECASE)
    normalized = re.sub(r"\bdict\s*\[", "Dict[", normalized, flags=re.IGNORECASE)
    if re.fullmatch(r"[A-Za-z0-9_\[\],\s\|\.]+", normalized):
        return normalized
    return "Any"


def _render_typed_models(
    node_index: Mapping[str, Mapping[str, Any]],
    route: list[str],
) -> tuple[list[str], dict[str, str], dict[str, str]]:
    lines: list[str] = []
    input_models: dict[str, str] = {}
    output_models: dict[str, str] = {}

    for node_id in route:
        node = node_index.get(node_id)
        if not isinstance(node, Mapping):
            continue
        in_schema, out_schema = _normalize_io_schema(node)
        class_stem = _pascal_name(node_id)
        in_name = f"{class_stem}InputModel"
        out_name = f"{class_stem}OutputModel"

        if in_schema:
            input_models[node_id] = in_name
            lines.append(f"class {in_name}(TypedDict, total=False):")
            for field, raw_type in in_schema.items():
                lines.append(f"    {_safe_field_name(field)}: {_map_type_expr(raw_type)}")
            lines.append("")
        if out_schema:
            output_models[node_id] = out_name
            lines.append(f"class {out_name}(TypedDict, total=False):")
            for field, raw_type in out_schema.items():
                lines.append(f"    {_safe_field_name(field)}: {_map_type_expr(raw_type)}")
            lines.append("")

    return lines, input_models, output_models


def _node_neighbors(structure_graph: Mapping[str, Any], node_id: str) -> tuple[list[str], list[str]]:
    prev_nodes: list[str] = []
    next_nodes: list[str] = []
    edges = structure_graph.get("edges")
    if not isinstance(edges, list):
        return prev_nodes, next_nodes
    for edge in edges:
        if not isinstance(edge, Mapping):
            continue
        src = str(edge.get("from") or "")
        dst = str(edge.get("to") or "")
        if dst == node_id and src:
            prev_nodes.append(src)
        if src == node_id and dst:
            next_nodes.append(dst)
    return prev_nodes, next_nodes


def _constraint_to_guard(constraint: str) -> tuple[Optional[str], Optional[str]]:
    text = str(constraint or "").strip()
    if not text:
        return None, None

    if text.lower().startswith("requires:"):
        return None, f"    # Law constraint (non-runtime): {text}"
    if "must satisfy type schema" in text.lower():
        return None, f"    # TODO: schema constraint (non-runtime): {text}"

    m = re.match(r"^([A-Za-z_][\w\.]*)\s*(>=|<=|==|!=|>|<)\s*(-?\d+(?:\.\d+)?)$", text)
    if m:
        path, op, rhs = m.groups()
        expr = f"_get_path(data, context, {path!r})"
        guard = (
            f"    if not (_is_number({expr}) and ({expr} {op} {rhs})):\n"
            f"        raise ValueError({f'constraint failed: {text}'!r})"
        )
        return guard, None

    m = re.match(r"^len\(\s*([A-Za-z_][\w\.]*)\s*\)\s*(>=|<=|==|!=|>|<)\s*(\d+)$", text)
    if m:
        path, op, rhs = m.groups()
        expr = f"_safe_len(_get_path(data, context, {path!r}))"
        guard = (
            f"    if not ({expr} {op} {rhs}):\n"
            f"        raise ValueError({f'constraint failed: {text}'!r})"
        )
        return guard, None

    m = re.match(r"^([A-Za-z_][\w\.]*)\s+in\s+range\(\s*(-?\d+)\s*,\s*(-?\d+)\s*\)$", text)
    if m:
        path, lo, hi = m.groups()
        expr = f"_get_path(data, context, {path!r})"
        guard = (
            f"    if not (_is_number({expr}) and int({expr}) in range({lo}, {hi})):\n"
            f"        raise ValueError({f'constraint failed: {text}'!r})"
        )
        return guard, None

    m = re.match(r"^([A-Za-z_][\w\.]*)\s+in\s*(\[[^\]]*\])$", text)
    if m:
        path, literal = m.groups()
        try:
            values = ast.literal_eval(literal)
        except (ValueError, SyntaxError):
            values = None
        if isinstance(values, list):
            expr = f"_get_path(data, context, {path!r})"
            guard = (
                f"    if not ({expr} in {values!r}):\n"
                f"        raise ValueError({f'constraint failed: {text}'!r})"
            )
            return guard, None

    m = re.match(r"^([A-Za-z_][\w\.]*)\s+is\s+(dict|list|str|int|float|bool)$", text, flags=re.IGNORECASE)
    if m:
        path, typ = m.groups()
        type_map = {
            "dict": "dict",
            "list": "list",
            "str": "str",
            "int": "int",
            "float": "float",
            "bool": "bool",
        }
        py_type = type_map[typ.lower()]
        expr = f"_get_path(data, context, {path!r})"
        guard = (
            f"    if not isinstance({expr}, {py_type}):\n"
            f"        raise TypeError({f'constraint failed: {text}'!r})"
        )
        return guard, None

    return None, f"    # TODO: unresolved constraint: {text}"


def _constraint_lines(node: Mapping[str, Any]) -> list[str]:
    constraints = node.get("constraints")
    if not isinstance(constraints, list) or not constraints:
        return []

    lines: list[str] = ["    # Auto-generated constraints"]
    for item in constraints:
        guard, comment = _constraint_to_guard(str(item))
        if guard:
            lines.extend(guard.splitlines())
        elif comment:
            lines.append(comment)
    return lines


def _render_module(
    structure_graph: Mapping[str, Any],
    structure_result: Optional[Mapping[str, Any]] = None,
    metadata: Optional[Mapping[str, Any]] = None,
) -> str:
    metadata = metadata or {}
    nodes = _index_nodes(structure_graph)
    route = _route_nodes(structure_graph, structure_result)
    if not route:
        route = list(nodes.keys())
    model_lines, input_models, output_models = _render_typed_models(nodes, route)

    lines: list[str] = []
    lines.append("# Auto-generated by StructureCodeGen v0.1")
    lines.append("from typing import Any, Dict, List, TypedDict")
    lines.append("")
    lines.append("")
    lines.append("def _normalize_path(path: str) -> tuple[str, list[str]]:")
    lines.append("    token = str(path or '').strip()")
    lines.append("    if not token:")
    lines.append("        return 'data', []")
    lines.append("    parts = token.split('.')")
    lines.append("    head = parts[0]")
    lines.append("    if head in {'input', 'output', 'data'}:")
    lines.append("        return 'data', parts[1:]")
    lines.append("    if head == 'context':")
    lines.append("        return 'context', parts[1:]")
    lines.append("    return 'data', parts")
    lines.append("")
    lines.append("")
    lines.append("def _get_path(data: Dict[str, Any], context: Dict[str, Any], path: str) -> Any:")
    lines.append("    root_name, parts = _normalize_path(path)")
    lines.append("    current: Any = context if root_name == 'context' else data")
    lines.append("    for part in parts:")
    lines.append("        if isinstance(current, dict) and part in current:")
    lines.append("            current = current[part]")
    lines.append("        else:")
    lines.append("            return None")
    lines.append("    return current")
    lines.append("")
    lines.append("")
    lines.append("def _is_number(value: Any) -> bool:")
    lines.append("    return isinstance(value, (int, float)) and not isinstance(value, bool)")
    lines.append("")
    lines.append("")
    lines.append("def _safe_len(value: Any) -> int:")
    lines.append("    try:")
    lines.append("        return len(value)")
    lines.append("    except Exception:")
    lines.append("        return 0")
    lines.append("")
    lines.append("")
    lines.append("def _run_step_with_mini(")
    lines.append("    *,")
    lines.append("    node_id: str,")
    lines.append("    intent: str,")
    lines.append("    data: Dict[str, Any],")
    lines.append("    context: Dict[str, Any],")
    lines.append("    input_schema: Dict[str, str],")
    lines.append("    output_schema: Dict[str, str],")
    lines.append("    constraints: List[str],")
    lines.append("    prev_nodes: List[str],")
    lines.append("    next_nodes: List[str],")
    lines.append("    structure_route: List[str],")
    lines.append("    strategy_mode: str,")
    lines.append("    router_cause: str,")
    lines.append("    router_mode: str,")
    lines.append("    router_confidence: Any,")
    lines.append(") -> Any:")
    lines.append("    try:")
    lines.append("        from no_stall_ai.no_stall.codegen.step_filler_mini import fill_step_logic")
    lines.append("    except Exception:")
    lines.append("        return None")
    lines.append("    try:")
    lines.append("        return fill_step_logic(")
    lines.append("            node_id=node_id,")
    lines.append("            intent=intent,")
    lines.append("            data=data,")
    lines.append("            context=context,")
    lines.append("            input_schema=input_schema,")
    lines.append("            output_schema=output_schema,")
    lines.append("            constraints=constraints,")
    lines.append("            prev_nodes=prev_nodes,")
    lines.append("            next_nodes=next_nodes,")
    lines.append("            structure_route=structure_route,")
    lines.append("            strategy_mode=strategy_mode,")
    lines.append("            router_dominant_cause=router_cause,")
    lines.append("            router_mode=router_mode,")
    lines.append("            router_confidence=router_confidence,")
    lines.append("        )")
    lines.append("    except Exception:")
    lines.append("        return None")
    if model_lines:
        lines.append("")
        lines.extend(model_lines)
    lines.append("")
    lines.append("")
    lines.append("def run(data: Dict[str, Any]) -> Dict[str, Any]:")
    lines.append('    """Entry point generated from structure graph."""')
    lines.append("    context: Dict[str, Any] = {}")
    router_cause = str(metadata.get("router_dominant_cause") or "unknown")
    router_mode = str(metadata.get("router_selected_mode") or "")
    router_conf = metadata.get("router_confidence")
    lines.append(f"    context['__router_dominant_cause__'] = {router_cause!r}")
    lines.append(f"    context['__router_selected_mode__'] = {router_mode!r}")
    lines.append(f"    context['__router_confidence__'] = {router_conf!r}")
    lines.append(f"    context['router_dominant_cause'] = {router_cause!r}")
    lines.append(f"    context['router_selected_mode'] = {router_mode!r}")
    lines.append(f"    context['router_confidence'] = {router_conf!r}")
    lines.append("    current: Dict[str, Any] = data")
    if route:
        lines.append(f"    # ROUTE: {' -> '.join(route)}")
    mode = metadata.get("structure_strategy_mode")
    if mode:
        lines.append(f"    # strategy_mode: {mode}")
    if isinstance(structure_result, Mapping):
        for key in ("avg_sigma", "law_score", "cost", "drift_after"):
            value = structure_result.get(key)
            if value is not None:
                lines.append(f"    # {key}: {value}")
    for node_id in route:
        lines.append(f"    current = step_{_safe_name(node_id)}(current, context)")
    lines.append("    return current")
    lines.append("")

    rendered = set()
    for node_id in route:
        node = nodes.get(node_id, {"id": node_id, "intent": ""})
        fn_name = f"step_{_safe_name(node_id)}"
        if fn_name in rendered:
            continue
        rendered.add(fn_name)
        in_type = input_models.get(node_id, "Dict[str, Any]")
        out_type = output_models.get(node_id, "Dict[str, Any]")
        in_schema, out_schema = _normalize_io_schema(node)
        constraints = [str(c) for c in node.get("constraints", [])] if isinstance(node.get("constraints"), list) else []
        prev_nodes, next_nodes = _node_neighbors(structure_graph, node_id)
        intent = str(node.get("intent") or "")
        lines.append("")
        lines.append(f"def {fn_name}(data: {in_type}, context: Dict[str, Any]) -> {out_type}:")
        lines.extend(_node_comment_lines(node))
        lines.extend(_constraint_lines(node))
        lines.append("    mini_result = _run_step_with_mini(")
        lines.append(f"        node_id={node_id!r},")
        lines.append(f"        intent={intent!r},")
        lines.append("        data=data,")
        lines.append("        context=context,")
        lines.append(f"        input_schema={in_schema!r},")
        lines.append(f"        output_schema={out_schema!r},")
        lines.append(f"        constraints={constraints!r},")
        lines.append(f"        prev_nodes={prev_nodes!r},")
        lines.append(f"        next_nodes={next_nodes!r},")
        lines.append(f"        structure_route={route!r},")
        lines.append(f"        strategy_mode={str(metadata.get('structure_strategy_mode') or '')!r},")
        lines.append("        router_cause=str(context.get('__router_dominant_cause__') or context.get('router_dominant_cause') or 'unknown'),")
        lines.append("        router_mode=str(context.get('__router_selected_mode__') or context.get('router_selected_mode') or ''),")
        lines.append("        router_confidence=context.get('__router_confidence__', context.get('router_confidence')),")
        lines.append("    )")
        lines.append("    if isinstance(mini_result, dict):")
        lines.append("        return mini_result")
        lines.append("    # TODO: implement node logic")
        lines.append("    return data")

    edges = structure_graph.get("edges")
    if isinstance(edges, list) and edges:
        lines.append("")
        lines.append("# Edge dependencies")
        for edge in edges:
            if not isinstance(edge, Mapping):
                continue
            src = str(edge.get("from") or "")
            dst = str(edge.get("to") or "")
            et = str(edge.get("type") or "")
            if src and dst:
                lines.append(f"# {et or 'depends_on'}: {src} -> {dst}")

    return "\n".join(lines).rstrip() + "\n"


def generate_code(
    structure_graph: Mapping[str, Any],
    structure_result: Optional[Mapping[str, Any]] = None,
    metadata: Optional[Mapping[str, Any]] = None,
    out_dir: str | Path = "nostall_os/generated",
) -> str:
    node_index = _index_nodes(structure_graph)
    if not node_index:
        raise ValueError("structure_graph.nodes must contain at least one node with id")
    if not isinstance(structure_graph.get("edges"), list):
        raise ValueError("structure_graph.edges must be a list")

    output_dir = Path(out_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    out_path = output_dir / f"codegen_{ts}.py"
    content = _render_module(
        structure_graph=structure_graph,
        structure_result=structure_result,
        metadata=metadata,
    )
    out_path.write_text(content, encoding="utf-8")
    return str(out_path)


def generate_code_safe(
    structure_graph: Optional[Mapping[str, Any]],
    structure_result: Optional[Mapping[str, Any]] = None,
    metadata: Optional[Mapping[str, Any]] = None,
    out_dir: str | Path = "nostall_os/generated",
) -> Optional[str]:
    if not isinstance(structure_graph, Mapping):
        return None
    try:
        return generate_code(
            structure_graph=structure_graph,
            structure_result=structure_result,
            metadata=metadata,
            out_dir=out_dir,
        )
    except Exception:
        return None
