"""
pattern_theme_linker_v01.py
Phase 5.1 - Pattern Theme Linker (theme node -> pattern_hash, automatic).

The cluster map writer needs to know which phase7c pattern_hashes realize each
promotion node. Promotion nodes are Stage 1 *themes* (e.g.
``Retry_Backoff_Strategy``), defined by a keyword signature; phase7c patterns
are keyed by ``pattern_hash`` and carry an ``operation_name`` (plus, in the
pattern registry, a ``step_sequence`` and free-form metadata).

This module links the two with the SAME rule Stage 1 uses to assign evidence to
a theme: tokenize the pattern's descriptive text and call the theme's own
``match`` (>= ``min_hits`` keywords). No new similarity measure is invented.

    phase7c records / pattern_registry.json ─┐
    Stage 1 themes (DEFAULT_THEMES)          ├─> link_patterns_to_themes
    node_ids of the current network          ┘        │
                                                      v
                          {node_id: [pattern_hash]}  -> cluster_map_writer_v01

Guarantees:
    - FROZEN CORE UNTOUCHED: Stage 1 is only *read* (its themes and tokenizer),
      imported lazily for the defaults; nothing in Stage 1-7 is edited.
    - NO GUESSING: a pattern matching two or more candidate themes is
      ambiguous and left unlinked (with a warning); a pattern matching none is
      reported as unmatched. Either way the adapter later reports
      UNKNOWN_CLUSTER + a warning for it, as before.
    - Manual links (``overrides``) always win over automatic ones, so a person
      can pin or correct a pattern without touching code.

Text used per record (all optional except pattern_hash):
    operation_name, step_sequence (list), text / description / task_text,
    metadata[*_operation | operation | text | description]
Identifiers are split on ``_ : - . /`` in addition to Stage 1's own tokens, so
``retry_backoff`` and ``factory:json_validate`` contribute ``retry``,
``backoff``, ``json``, ``validate``.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Dict, Iterable, List, Mapping, Optional, Sequence, Tuple

_SPLIT_RE = re.compile(r"[_:\-./\s]+")
_TEXT_KEYS = ("text", "description", "task_text")
_META_TEXT_KEYS = ("operation", "text", "description")


def _get(obj: Any, key: str, default: Any = None) -> Any:
    if isinstance(obj, Mapping):
        return obj.get(key, default)
    return getattr(obj, key, default)


# ============================================================================
# 1. RESULT
# ============================================================================


@dataclass(frozen=True)
class PatternThemeLinkResult:
    links: Mapping[str, Tuple[str, ...]]                    # node_id -> hashes
    auto_linked: Mapping[str, str] = field(default_factory=dict)   # hash -> node
    manual_linked: Mapping[str, str] = field(default_factory=dict)  # hash -> node
    ambiguous: Mapping[str, Tuple[str, ...]] = field(default_factory=dict)
    unmatched: Tuple[str, ...] = field(default_factory=tuple)
    warnings: Tuple[str, ...] = field(default_factory=tuple)

    def as_members(self) -> Dict[str, List[str]]:
        """The ``pattern_hashes_by_node`` shape cluster_map_writer expects."""
        return {node: list(hashes) for node, hashes in self.links.items()}


# ============================================================================
# 2. TEXT / TOKENS
# ============================================================================


def record_text(record: Any) -> str:
    parts: List[str] = []
    op = _get(record, "operation_name", None)
    if op:
        parts.append(str(op))
    steps = _get(record, "step_sequence", None)
    if isinstance(steps, (list, tuple)):
        parts.extend(str(s) for s in steps)
    for k in _TEXT_KEYS:
        v = _get(record, k, None)
        if isinstance(v, str) and v:
            parts.append(v)
    meta = _get(record, "metadata", None)
    if isinstance(meta, Mapping):
        for k, v in meta.items():
            if not isinstance(v, str) or not v:
                continue
            if k in _META_TEXT_KEYS or k.endswith("_operation"):
                parts.append(v)
    return " ".join(parts)


def record_tokens(
    record: Any, tokenize: Callable[[str], Sequence[str]]
) -> Tuple[str, ...]:
    """Stage 1 tokens of the record text, plus identifier sub-parts."""
    text = record_text(record)
    base = list(tokenize(text))
    extra = [p for t in base for p in _SPLIT_RE.split(t) if p and p != t]
    seen: Dict[str, None] = {}
    for t in base + extra:
        seen.setdefault(t, None)
    return tuple(seen)


def _default_stage1() -> Tuple[Sequence[Any], Callable[[str], Sequence[str]]]:
    # Lazy: read-only use of the frozen Stage 1 definitions.
    from no_stall.promotion.evidence_convergence_v01 import DEFAULT_THEMES, tokenize

    return DEFAULT_THEMES, tokenize


# ============================================================================
# 3. LINK
# ============================================================================


def link_patterns_to_themes(
    records: Iterable[Any],
    *,
    node_ids: Optional[Iterable[str]] = None,
    themes: Optional[Sequence[Any]] = None,
    tokenize: Optional[Callable[[str], Sequence[str]]] = None,
    overrides: Optional[Mapping[str, Iterable[str]]] = None,
) -> PatternThemeLinkResult:
    """Link each record's pattern_hash to exactly one theme node, or none.

    ``node_ids`` restricts candidates to the nodes of the current network
    (themes not in the network cannot claim a pattern). ``overrides`` is a
    manual ``{node_id: [pattern_hash]}`` that wins over automatic matching.
    """
    if themes is None or tokenize is None:
        d_themes, d_tok = _default_stage1()
        themes = d_themes if themes is None else themes
        tokenize = d_tok if tokenize is None else tokenize

    allowed = set(node_ids) if node_ids is not None else None
    candidates = [
        t for t in themes if allowed is None or _get(t, "name", None) in allowed
    ]

    warnings: List[str] = []
    manual: Dict[str, str] = {}
    for node, hashes in (overrides or {}).items():
        for h in hashes or ():
            if not h:
                continue
            if h in manual and manual[h] != node:
                warnings.append(
                    f"manual link for {h!r} given to both {manual[h]!r} and {node!r}; "
                    f"keeping {manual[h]!r}"
                )
                continue
            manual[h] = node

    auto: Dict[str, str] = {}
    ambiguous: Dict[str, Tuple[str, ...]] = {}
    unmatched: List[str] = []
    seen_hashes: set[str] = set()
    for rec in records:
        h = _get(rec, "pattern_hash", None)
        if not h or h in seen_hashes:
            continue
        seen_hashes.add(h)
        if h in manual:
            continue
        tokens = record_tokens(rec, tokenize)
        hits = sorted(
            _get(t, "name") for t in candidates if t.match(tokens)[0]
        )
        if len(hits) == 1:
            auto[h] = hits[0]
        elif len(hits) > 1:
            ambiguous[h] = tuple(hits)
            warnings.append(f"pattern_hash {h!r} matches themes {hits}; left unlinked")
        else:
            unmatched.append(h)

    if unmatched:
        warnings.append(f"{len(unmatched)} pattern(s) matched no theme; left unlinked")

    links: Dict[str, List[str]] = {}
    for h, node in list(auto.items()) + list(manual.items()):
        links.setdefault(node, []).append(h)

    return PatternThemeLinkResult(
        links={n: tuple(sorted(hs)) for n, hs in sorted(links.items())},
        auto_linked=dict(sorted(auto.items())),
        manual_linked=dict(sorted(manual.items())),
        ambiguous=dict(sorted(ambiguous.items())),
        unmatched=tuple(sorted(unmatched)),
        warnings=tuple(warnings),
    )


# ============================================================================
# 4. LOADING phase7c snapshot / pattern_registry.json
# ============================================================================


def records_from_document(doc: Any) -> List[Dict[str, Any]]:
    """Accept the shapes found in this repo:

    - phase7c ``save_snapshot``: {"patterns": {hash: {...}}}
    - ``pattern_registry.json``: {"patterns": [{"pattern_hash": ...}, ...], ...}
    - a bare list of records, or a bare {hash: record} mapping
    """
    body = doc.get("patterns", doc) if isinstance(doc, Mapping) else doc
    out: List[Dict[str, Any]] = []
    if isinstance(body, Mapping):
        for h, rec in body.items():
            if isinstance(rec, Mapping):
                out.append({"pattern_hash": rec.get("pattern_hash", h), **rec})
    elif isinstance(body, list):
        out.extend(r for r in body if isinstance(r, Mapping) and r.get("pattern_hash"))
    return out


def load_records(path: str | Path) -> List[Dict[str, Any]]:
    with open(path, encoding="utf-8") as fh:
        return records_from_document(json.load(fh))
