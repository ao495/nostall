"""Flow/metric helpers for Gen-1 API reduction analysis."""

import re
from typing import Any, Dict, Iterable, List, Sequence

TOKEN_PATTERN = re.compile(r"[A-Za-z0-9_\u3040-\u30ff\u4e00-\u9fff]+")


def _tokenize(text: str) -> List[str]:
    return [token for token in TOKEN_PATTERN.findall(text) if token.strip()]


def _count_sentences(text: str) -> int:
    """Count sentences by punctuation marks."""
    return len(re.split(r'[。.!?！？\n]+', text)) - 1


def _count_code_blocks(text: str) -> int:
    """Count markdown code blocks."""
    return len(re.findall(r'```', text)) // 2


def _measure_hierarchy_depth(text: str) -> float:
    """Measure document hierarchy depth (0-1)."""
    lines = text.split('\n')
    max_indent = 0
    for line in lines:
        indent = len(line) - len(line.lstrip())
        if line.strip():
            max_indent = max(max_indent, indent)
    # Normalize to 0-1 where 40+ spaces = 1.0
    return min(max_indent / 40.0, 1.0)


def _measure_structural_complexity(text: str) -> float:
    """Measure structural complexity via headers, lists, code."""
    headers = len(re.findall(r'^[#]+\s', text, re.MULTILINE))
    lists = len(re.findall(r'^[\s]*[-*•]\s', text, re.MULTILINE))
    code_blocks = _count_code_blocks(text)
    
    # Normalize: sum of structural markers / total lines
    lines = text.split('\n')
    total_lines = max(len(lines), 1)
    structural_markers = headers + lists + (code_blocks * 2)
    complexity = min(structural_markers / total_lines, 1.0)
    return complexity


def capture_structure_snapshot(text: str) -> Dict[str, float]:
    """Capture structural features of text for evolution delta.
    
    Structure score emphasizes:
    - Diversity (30%): unique terms / total terms (abstraction level)
    - Complexity (32%): markers + structure (explanation depth)
    - Hierarchy (18%): nested levels (organization)
    - Precision (20%): code blocks (concrete examples - PRIORITIZED)
    """
    tokens = _tokenize(text)
    sentences = _count_sentences(text)
    code_blocks = _count_code_blocks(text)
    hierarchy = _measure_hierarchy_depth(text)
    complexity = _measure_structural_complexity(text)
    
    # Unique keywords as abstraction proxy
    unique_tokens = len(set(tokens)) if tokens else 0
    diversity = unique_tokens / max(len(tokens), 1)
    
    # Precision: code examples / total lines
    # Higher weight on concrete examples as proof of understanding
    lines = text.split('\n')
    precision = min((code_blocks * 2) / max(len(lines), 1), 1.0)
    
    return {
        "token_count": len(tokens),
        "sentence_count": max(sentences, 1),
        "code_blocks": code_blocks,
        "hierarchy_depth": hierarchy,
        "complexity": complexity,
        "token_diversity": diversity,
        "precision": precision,
        "structure_score": diversity * 0.30 + complexity * 0.32 + hierarchy * 0.18 + precision * 0.20,
    }


def estimate_structure_delta(
    current_structure: Dict[str, float], 
    previous_structure: Dict[str, float]
) -> float:
    """Measure structural improvement delta.
    
    Prioritizes:
    1. Diversity improvement (abstraction): +unique tokens
    2. Entropy reduction: compression with quality (redundancy decrease)
    3. Precision gain: more examples/code blocks
    4. Complexity efficiency: more structure per line
    """
    # Token efficiency: more unique tokens with fewer total = higher diversity
    diversity_delta = (
        float(current_structure.get("token_diversity", 0.0)) -
        float(previous_structure.get("token_diversity", 0.0))
    )
    
    # Precision: more code/examples = better concrete proof
    precision_delta = (
        float(current_structure.get("precision", 0.0)) -
        float(previous_structure.get("precision", 0.0))
    )
    
    # Complexity efficiency: more structure markers per line
    complexity_delta = (
        float(current_structure.get("complexity", 0.0)) -
        float(previous_structure.get("complexity", 0.0))
    )
    
    # Entropy reduction: smaller token count with similar diversity = compression
    token_reduction = (
        float(previous_structure.get("token_count", 1.0)) -
        float(current_structure.get("token_count", 1.0))
    ) / max(float(previous_structure.get("token_count", 1.0)), 1.0)
    
    # Weighted composite (entropy reduction + diversity + precision)
    # Prioritizes: concrete examples > compression > abstraction > structure
    # Philosophy: "quality proof > word count > ideas > organization"
    composite = (
        max(0.0, precision_delta) * 0.25 +            # Concrete examples (BOOSTED)
        max(0.0, token_reduction) * 0.30 +            # Compression efficiency
        max(0.0, diversity_delta) * 0.30 +            # Abstraction improvement
        max(0.0, complexity_delta) * 0.15              # Structure efficiency
    )
    
    return min(composite, 1.0)


def compute_information_density(answer: str) -> float:
    tokens = _tokenize(answer)
    if not tokens:
        return 0.0
    unique = len(set(tokens))
    density = unique / max(len(tokens), 1)
    return min(max(density, 0.0), 1.0)


def compute_redundancy(answer: str, baseline_density: float = 0.02) -> float:
    density = compute_information_density(answer)
    effective_density = max(density, baseline_density)
    return min(10.0, 1.0 / max(effective_density, 1e-6))


def update_density_history(
    history: Sequence[float], density: float, limit: int = 64
) -> List[float]:
    clipped = list(history[-(limit - 1) :]) if limit > 1 else []
    clipped.append(density)
    return clipped[-limit:]


def baseline_density_from_history(
    history: Sequence[float], percentile: float = 0.25, minimum: float = 0.02
) -> float:
    if not history:
        return minimum
    sorted_history = sorted(history)
    idx = min(max(int(len(sorted_history) * percentile), 0), len(sorted_history) - 1)
    baseline = sorted_history[idx]
    return max(minimum, baseline)


def capture_flow_snapshot(answer: str, timeline: List[Dict[str, Any]]) -> Dict[str, float]:
    durations_ms = sum(item.get("duration_ms", 0) for item in timeline)
    token_count = len(_tokenize(answer))
    flow_score = token_count + durations_ms / 1000.0
    return {
        "answer_length": len(answer),
        "token_count": token_count,
        "duration_sec": durations_ms / 1000.0,
        "flow_score": max(flow_score, 0.0),
    }


def estimate_evolution_delta(
    snapshot: Dict[str, float], 
    previous_snapshot: Dict[str, float],
    structure_snapshot: Dict[str, float] = None,
    previous_structure: Dict[str, float] = None,
) -> float:
    """Estimate evolution delta from flow and structural improvements."""
    # Flow score delta
    current_score = float(snapshot.get("flow_score", 0.0))
    previous_score = float(previous_snapshot.get("flow_score", 0.0))
    flow_delta = max(0.0, current_score - previous_score)
    baseline = max(current_score, previous_score, 1.0)
    flow_normalized = min(flow_delta / baseline, 1.0)
    
    # Structural delta (if provided)
    structure_normalized = 0.0
    if structure_snapshot is not None and previous_structure is not None:
        structure_normalized = estimate_structure_delta(
            structure_snapshot, previous_structure
        )
    
    # Composite: 60% flow + 40% structure
    # Structure drives Gen-4 advancement
    composite_delta = flow_normalized * 0.6 + structure_normalized * 0.4
    return min(composite_delta, 1.0)
