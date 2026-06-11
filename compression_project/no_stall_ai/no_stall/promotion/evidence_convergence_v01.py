"""
evidence_convergence_v01.py
Phase 5 - Stage 1: Evidence Convergence Detection.

Reads NoStall experience records (experience_db.jsonl) and detects which
independent observations converge onto a shared Pattern. This is the entry
point of the Knowledge Promotion Layer: before any rule can be promoted we
must first show that multiple *independent* pieces of evidence point at the
same underlying pattern.

Core idea (from Phase 4 theory):
    Promotion Strength rises with
      - support       : how many evidence records back the pattern
      - independence  : how many *distinct* phrasings/observations agree
                        (10 identical log lines are weaker than 4 different
                         observations converging on the same conclusion)
      - consistency   : how reliably those records succeeded
      - specificity   : how strongly each record matches the pattern signature

A pattern is described by a PatternTheme: a name plus a keyword signature.
Themes are a *catalog* (data, not hardcoded control flow), so callers can
register domain themes without touching detection logic. The DEFAULT_THEMES
catalog is grounded in patterns actually observed in experience_db.jsonl.

Run as a script to produce a convergence report:
    python -m no_stall.promotion.evidence_convergence_v01 \
        --db memory/experience_db.jsonl --out reports/evidence_convergence_v01.json
"""

from __future__ import annotations

import argparse
import json
import re
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple


# ============================================================================
# 1. DATA MODEL
# ============================================================================


@dataclass(frozen=True)
class Evidence:
    """A single normalized observation extracted from an experience record."""

    text: str
    operation: str
    success: bool
    score: float
    timestamp: Optional[str] = None
    tokens: Tuple[str, ...] = field(default_factory=tuple)

    @property
    def norm_text(self) -> str:
        """Lowercased, whitespace-collapsed text used for independence counting."""
        return re.sub(r"\s+", " ", self.text.strip().lower())


@dataclass(frozen=True)
class PatternTheme:
    """A candidate Pattern described by a keyword signature.

    An evidence record *matches* the theme when at least ``min_hits`` of the
    theme keywords appear in its token set. ``specificity`` of a match is the
    fraction of theme keywords that were hit.
    """

    name: str
    keywords: Tuple[str, ...]
    min_hits: int = 2

    def match(self, tokens: Sequence[str]) -> Tuple[bool, float, Tuple[str, ...]]:
        """Return (matched, specificity, hit_keywords) for a token set."""
        token_set = set(tokens)
        hits = tuple(k for k in self.keywords if k in token_set)
        matched = len(hits) >= self.min_hits
        specificity = len(hits) / len(self.keywords) if self.keywords else 0.0
        return matched, specificity, hits


@dataclass
class ConvergenceResult:
    """Detection outcome for a single PatternTheme."""

    pattern_name: str
    support: int                      # number of matching evidence records
    independence: int                 # number of distinct phrasings agreeing
    consistency: float                # success rate among matching records
    coverage: float                   # fraction of theme keywords seen across matches
    convergence_strength: float       # 0.0 - 1.0 composite
    matched_keywords: List[str] = field(default_factory=list)
    sample_texts: List[str] = field(default_factory=list)

    @property
    def converged(self) -> bool:
        """Whether this counts as a genuine convergence (not a stray match)."""
        return self.independence >= 2 and self.convergence_strength >= 0.5

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        d["converged"] = self.converged
        return d


# ============================================================================
# 2. DEFAULT THEME CATALOG (grounded in observed experience_db.jsonl patterns)
# ============================================================================

DEFAULT_THEMES: Tuple[PatternTheme, ...] = (
    PatternTheme(
        name="JSON_Schema_Error_Handling",
        keywords=(
            "json", "schema", "parse", "parser", "parsing",
            "validate", "validator", "validation", "fallback", "mismatch",
        ),
        min_hits=2,
    ),
    PatternTheme(
        name="Retry_Backoff_Strategy",
        keywords=("retry", "backoff", "exponential", "network", "timeout", "loop"),
        min_hits=2,
    ),
    PatternTheme(
        name="Config_Recovery_Robustness",
        keywords=(
            "config", "recovery", "recover", "drift", "non-fatal",
            "repair", "schema", "warnings",
        ),
        min_hits=2,
    ),
    PatternTheme(
        name="Encoding_Robustness",
        keywords=("utf-8", "utf8", "cp932", "encoding", "logging", "console"),
        min_hits=2,
    ),
    PatternTheme(
        name="Outcome_Join_Stability",
        keywords=(
            "join", "outcome", "legacy", "task_id", "timestamp",
            "stabilize", "rows",
        ),
        min_hits=2,
    ),
)


# ============================================================================
# 3. TOKENIZATION & LOADING
# ============================================================================

# Keep hyphenated/underscored tech terms (utf-8, task_id, non-fatal) intact.
_TOKEN_RE = re.compile(r"[a-z0-9][a-z0-9_\-\.]*")


def tokenize(text: str) -> Tuple[str, ...]:
    """Lowercase and split text into comparison tokens.

    Non-ASCII text (e.g. Japanese task descriptions) yields no ASCII tokens
    and simply does not match the English keyword themes - that is intended:
    such records are real evidence but carry no signal for these themes.
    """
    return tuple(_TOKEN_RE.findall(text.lower()))


def _record_to_evidence(record: Dict[str, Any]) -> Optional[Evidence]:
    """Convert one experience_db.jsonl record into an Evidence, or None."""
    payload = record.get("task_payload") or {}
    text = payload.get("text")
    if not text:
        return None

    mini_results = record.get("mini_results") or []
    # A record "succeeded" if any winning mini reports success.
    success = any(bool(m.get("success")) for m in mini_results)
    scores = [
        m.get("final_score")
        for m in mini_results
        if isinstance(m.get("final_score"), (int, float))
    ]
    score = max(scores) if scores else 0.0

    return Evidence(
        text=text,
        operation=payload.get("operation", "unknown"),
        success=success,
        score=float(score),
        timestamp=record.get("timestamp"),
        tokens=tokenize(text),
    )


def load_evidence(db_path: str | Path) -> List[Evidence]:
    """Load and normalize all evidence from an experience_db.jsonl file."""
    path = Path(db_path)
    evidence: List[Evidence] = []
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                record = json.loads(line)
            except json.JSONDecodeError:
                continue
            ev = _record_to_evidence(record)
            if ev is not None:
                evidence.append(ev)
    return evidence


# ============================================================================
# 4. CONVERGENCE STRENGTH
# ============================================================================


def _strength(
    *,
    support: int,
    independence: int,
    consistency: float,
    coverage: float,
) -> float:
    """Composite convergence strength in [0.0, 1.0].

    Independence is the dominant factor: a pattern backed by many *distinct*
    observations is far stronger than one repeated log line. Support adds a
    smaller saturating bonus. The base is scaled by consistency (success rate)
    and a mild quality factor derived from aggregate keyword coverage.

    Coverage is measured at the *aggregate* level (how much of the theme
    signature the matched set collectively touches), not per record - a short
    text that cleanly matches a rich theme should not be penalized for failing
    to mention every keyword.
    """
    if support == 0 or independence == 0:
        return 0.0

    # Independence saturates: 1 distinct -> 0.0, 2 -> 0.5, 4 -> 0.75, many -> ~1.
    independence_factor = 1.0 - (1.0 / independence)
    # Support gives a gentle, saturating confirmation bonus on top.
    support_factor = 1.0 - (1.0 / (1 + support))

    base = 0.7 * independence_factor + 0.3 * support_factor
    # Coverage modulates within [0.5, 1.0] so broad themes are not crushed.
    quality_factor = 0.5 + 0.5 * coverage
    return round(base * consistency * quality_factor, 4)


def detect_convergence(
    evidence: Sequence[Evidence],
    themes: Sequence[PatternTheme] = DEFAULT_THEMES,
    *,
    max_samples: int = 5,
) -> List[ConvergenceResult]:
    """Detect convergence of evidence onto each theme.

    Returns one ConvergenceResult per theme, sorted by convergence_strength
    descending. Use ``ConvergenceResult.converged`` to filter genuine
    convergences from stray matches.
    """
    results: List[ConvergenceResult] = []

    for theme in themes:
        matched: List[Evidence] = []
        hit_keywords: set[str] = set()

        for ev in evidence:
            ok, _specificity, hits = theme.match(ev.tokens)
            if ok:
                matched.append(ev)
                hit_keywords.update(hits)

        support = len(matched)
        distinct_texts = {ev.norm_text for ev in matched}
        independence = len(distinct_texts)
        consistency = (
            sum(1 for ev in matched if ev.success) / support if support else 0.0
        )
        coverage = len(hit_keywords) / len(theme.keywords) if theme.keywords else 0.0

        strength = _strength(
            support=support,
            independence=independence,
            consistency=consistency,
            coverage=coverage,
        )

        results.append(
            ConvergenceResult(
                pattern_name=theme.name,
                support=support,
                independence=independence,
                consistency=round(consistency, 4),
                coverage=round(coverage, 4),
                convergence_strength=strength,
                matched_keywords=sorted(hit_keywords),
                sample_texts=sorted(distinct_texts)[:max_samples],
            )
        )

    results.sort(key=lambda r: r.convergence_strength, reverse=True)
    return results


# ============================================================================
# 5. REPORTING / CLI
# ============================================================================


def build_report(
    db_path: str | Path,
    themes: Sequence[PatternTheme] = DEFAULT_THEMES,
) -> Dict[str, Any]:
    """Load evidence and produce a serializable convergence report."""
    evidence = load_evidence(db_path)
    results = detect_convergence(evidence, themes)
    return {
        "version": "evidence_convergence_v01",
        "db_path": str(db_path),
        "total_evidence": len(evidence),
        "themes_evaluated": len(themes),
        "converged_patterns": [r.pattern_name for r in results if r.converged],
        "results": [r.to_dict() for r in results],
    }


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Phase 5 Stage 1: Evidence Convergence Detection"
    )
    parser.add_argument(
        "--db",
        default="memory/experience_db.jsonl",
        help="Path to experience_db.jsonl",
    )
    parser.add_argument(
        "--out",
        default=None,
        help="Optional path to write the JSON report",
    )
    args = parser.parse_args(argv)

    report = build_report(args.db)

    if args.out:
        out_path = Path(args.out)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(
            json.dumps(report, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )

    # Human-readable summary to stdout.
    print(
        f"Evidence: {report['total_evidence']} records, "
        f"{report['themes_evaluated']} themes evaluated"
    )
    print(f"Converged patterns: {report['converged_patterns'] or 'none'}")
    print("-" * 60)
    for r in report["results"]:
        flag = "CONVERGED" if r["converged"] else "          "
        print(
            f"[{flag}] {r['pattern_name']:<28} "
            f"strength={r['convergence_strength']:.3f} "
            f"support={r['support']:>3} indep={r['independence']:>2} "
            f"consist={r['consistency']:.2f} cover={r['coverage']:.2f}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
