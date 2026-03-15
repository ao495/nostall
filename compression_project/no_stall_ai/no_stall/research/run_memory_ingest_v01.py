from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Dict, List

from .memory_engine_v01 import DuckDBMemoryStore, build_memory_rows_from_top_chains
from .ollama_client_v01 import embed_texts_with_ollama


def _read_json(path: Path) -> Dict[str, Any]:
    if not path.exists():
        return {}
    try:
        obj = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return obj if isinstance(obj, dict) else {}


def run_memory_ingest_v01(
    *,
    top_chains_json: str = "no_stall/research/top_research_chains_v01.json",
    duckdb_path: str = "no_stall/research/no_stall_memory_v01.duckdb",
    with_embeddings: bool = False,
    embedding_model: str = "nomic-embed-text",
    ollama_base_url: str = "http://127.0.0.1:11434",
) -> Dict[str, Any]:
    payload = _read_json(Path(top_chains_json))
    rows = build_memory_rows_from_top_chains(payload)
    if with_embeddings and rows:
        texts = [str(r.get("memory_text", "")) for r in rows]
        vectors = embed_texts_with_ollama(
            texts,
            model=embedding_model,
            base_url=ollama_base_url,
        )
        for row, vec in zip(rows, vectors):
            row["embedding_json"] = json.dumps(vec, ensure_ascii=False)
    else:
        for row in rows:
            row["embedding_json"] = None

    store = DuckDBMemoryStore(duckdb_path)
    try:
        store.ensure_schema()
        upserted = store.upsert_rows(rows)
    finally:
        store.close()
    return {
        "ok": True,
        "top_chains_json": top_chains_json,
        "duckdb_path": duckdb_path,
        "row_count": len(rows),
        "upserted": upserted,
        "with_embeddings": bool(with_embeddings),
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Ingest top chains into DuckDB memory store.")
    p.add_argument("--top-chains-json", default="no_stall/research/top_research_chains_v01.json")
    p.add_argument("--duckdb-path", default="no_stall/research/no_stall_memory_v01.duckdb")
    p.add_argument("--with-embeddings", action="store_true")
    p.add_argument("--embedding-model", default="nomic-embed-text")
    p.add_argument("--ollama-base-url", default="http://127.0.0.1:11434")
    args = p.parse_args()
    result = run_memory_ingest_v01(
        top_chains_json=args.top_chains_json,
        duckdb_path=args.duckdb_path,
        with_embeddings=bool(args.with_embeddings),
        embedding_model=args.embedding_model,
        ollama_base_url=args.ollama_base_url,
    )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main()
