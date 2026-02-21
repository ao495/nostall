"""Simple dependency graph utilities that detect and repair cycles."""

from typing import Any, Dict, List, Optional, Tuple


def build_dependency_graph(registry: Dict[str, Any]) -> Dict[str, List[str]]:
    graph: Dict[str, List[str]] = {}
    if not isinstance(registry, dict):
        return graph
    for name, info in registry.items():
        deps = info.get("depends_on") if isinstance(info, dict) else None
        deps = deps or info.get("prereqs") if isinstance(info, dict) else deps
        deps = deps or info.get("related") if isinstance(info, dict) else deps
        if isinstance(deps, (str, int)):
            deps = [str(deps)]
        entries: List[str] = []
        if isinstance(deps, list):
            entries = [str(item) for item in deps if item and str(item) != str(name)]
        graph[str(name)] = entries
    return graph


def detect_cycle(graph: Dict[str, List[str]]) -> Optional[List[str]]:
    visited: Dict[str, int] = {}
    path: List[str] = []

    def dfs(node: str) -> Optional[List[str]]:
        if visited.get(node, 0) == 1:
            if node in path:
                idx = path.index(node)
                return path[idx:] + [node]
            return [node]
        visited[node] = 1
        path.append(node)
        for neighbor in graph.get(node, []):
            cycle = dfs(neighbor)
            if cycle:
                return cycle
        path.pop()
        visited[node] = 2
        return None

    for node in graph:
        if visited.get(node, 0) == 0:
            found = dfs(node)
            if found:
                return found
    return None


def break_cycle(graph: Dict[str, List[str]], cycle: Optional[List[str]]) -> Dict[str, List[str]]:
    cleaned = {node: list(deps) for node, deps in graph.items()}
    if not cycle:
        return cleaned
    for idx in range(len(cycle) - 1):
        src = cycle[idx]
        dst = cycle[idx + 1]
        if dst in cleaned.get(src, []):
            cleaned[src].remove(dst)
            return cleaned
    if len(cycle) >= 2:
        src = cycle[-2]
        dst = cycle[-1]
        if dst in cleaned.get(src, []):
            cleaned[src].remove(dst)
    return cleaned
