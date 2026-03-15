from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, Iterable, List


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except Exception:
        return default


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def chain_to_memory_text(chain: Dict[str, Any]) -> str:
    task_ids = [str(x) for x in chain.get("chain_task_ids", []) if str(x).strip()]
    law_id = str(chain.get("law_id", "")).strip()
    kinds = [str(x) for x in chain.get("task_kinds", []) if str(x).strip()]
    phases = [str(x) for x in chain.get("research_phases", []) if str(x).strip()]
    return (
        f"chain={' -> '.join(task_ids + ([law_id] if law_id else []))}; "
        f"kinds={' -> '.join(kinds)}; phases={' -> '.join(phases)}; "
        f"improvement={_safe_float(chain.get('total_metric_improvement', 0.0), 0.0):.6f}; "
        f"confidence={_safe_float(chain.get('final_confidence', 0.0), 0.0):.6f}; "
        f"score={_safe_float(chain.get('chain_score', 0.0), 0.0):.6f}"
    )


def build_memory_rows_from_top_chains(payload: Dict[str, Any]) -> List[Dict[str, Any]]:
    rows: List[Dict[str, Any]] = []
    chains = payload.get("chains", []) if isinstance(payload.get("chains"), list) else []
    for chain in chains:
        if not isinstance(chain, dict):
            continue
        root_task_id = str(chain.get("root_task_id", "")).strip()
        law_id = str(chain.get("law_id", "")).strip() or None
        kinds = [str(x) for x in chain.get("task_kinds", []) if str(x).strip()]
        phases = [str(x) for x in chain.get("research_phases", []) if str(x).strip()]
        summary_text = chain_to_memory_text(chain)
        memory_id = f"chain::{root_task_id or 'unknown'}::{law_id or 'no_law'}"
        rows.append(
            {
                "memory_id": memory_id,
                "created_utc": _now_iso(),
                "memory_type": "top_chain",
                "root_task_id": root_task_id,
                "law_id": law_id,
                "final_law_id": law_id,
                "phase": "|".join(phases),
                "kinds_text": "|".join(kinds),
                "phases_text": "|".join(phases),
                "summary_text": summary_text,
                "chain_score": _safe_float(chain.get("chain_score", 0.0), 0.0),
                "improvement": _safe_float(chain.get("total_metric_improvement", 0.0), 0.0),
                "confidence": _safe_float(chain.get("final_confidence", 0.0), 0.0),
                "memory_text": summary_text,
                "payload_json": json.dumps(chain, ensure_ascii=False),
            }
        )
    return rows


class DuckDBMemoryStore:
    def __init__(self, db_path: str | Path):
        self.db_path = str(db_path)
        try:
            import duckdb  # type: ignore
        except Exception as exc:
            raise RuntimeError("duckdb is required. install with `pip install duckdb`") from exc
        self._duckdb = duckdb
        self._conn = duckdb.connect(self.db_path)

    def ensure_schema(self) -> None:
        self._conn.execute(
            """
            create table if not exists memory_items_v01 (
              memory_id text primary key,
              created_utc text,
              memory_type text,
              root_task_id text,
              law_id text,
              final_law_id text,
              phase text,
              kinds_text text,
              phases_text text,
              summary_text text,
              chain_score double,
              improvement double,
              confidence double,
              memory_text text,
              payload_json text,
              embedding_json text
            )
            """
        )
        self._conn.execute("alter table memory_items_v01 add column if not exists final_law_id text")
        self._conn.execute("alter table memory_items_v01 add column if not exists kinds_text text")
        self._conn.execute("alter table memory_items_v01 add column if not exists phases_text text")
        self._conn.execute("alter table memory_items_v01 add column if not exists summary_text text")

    def upsert_rows(self, rows: Iterable[Dict[str, Any]]) -> int:
        n = 0
        for row in rows:
            self._conn.execute(
                """
                insert into memory_items_v01 (
                  memory_id, created_utc, memory_type, root_task_id, law_id, phase,
                  final_law_id, kinds_text, phases_text, summary_text,
                  chain_score, improvement, confidence, memory_text, payload_json, embedding_json
                ) values (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                on conflict(memory_id) do update set
                  created_utc=excluded.created_utc,
                  memory_type=excluded.memory_type,
                  root_task_id=excluded.root_task_id,
                  law_id=excluded.law_id,
                  phase=excluded.phase,
                  final_law_id=excluded.final_law_id,
                  kinds_text=excluded.kinds_text,
                  phases_text=excluded.phases_text,
                  summary_text=excluded.summary_text,
                  chain_score=excluded.chain_score,
                  improvement=excluded.improvement,
                  confidence=excluded.confidence,
                  memory_text=excluded.memory_text,
                  payload_json=excluded.payload_json,
                  embedding_json=excluded.embedding_json
                """,
                [
                    row.get("memory_id"),
                    row.get("created_utc"),
                    row.get("memory_type"),
                    row.get("root_task_id"),
                    row.get("law_id"),
                    row.get("phase"),
                    row.get("final_law_id"),
                    row.get("kinds_text"),
                    row.get("phases_text"),
                    row.get("summary_text"),
                    row.get("chain_score"),
                    row.get("improvement"),
                    row.get("confidence"),
                    row.get("memory_text"),
                    row.get("payload_json"),
                    row.get("embedding_json"),
                ],
            )
            n += 1
        return n

    def close(self) -> None:
        self._conn.close()
