from dataclasses import dataclass
from typing import List


@dataclass
class DictionaryOutput:
    hints: List[str]
    source: str


def dictionary_mini(spec: str, context: dict | None = None) -> DictionaryOutput:
    hints: list[str] = []
    text = spec.lower()

    if "sql" in text:
        hints.extend(
            [
                "Use parameterized queries to avoid SQL injection.",
                "Graph JOINs carefully; bring filters close to data.",
                "Index the columns used in WHERE/ORDER BY.",
            ]
        )

    if "api" in text:
        hints.extend(
            [
                "Validate request payloads at the boundary.",
                "Return consistent error schemas.",
                "Use semantic HTTP status codes.",
            ]
        )

    if "test" in text:
        hints.extend(
            [
                "Write targeted tests for edge cases.",
                "Keep tests deterministic (no network/time).",
                "Document failure modes alongside success ones.",
            ]
        )

    return DictionaryOutput(hints=hints, source="core_dictionary_v1")
