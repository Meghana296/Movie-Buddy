"""Phase 2 tests verifying atomic chunking, scalar metadata, and saved outputs."""

from __future__ import annotations

import json
from pathlib import Path

from src.chunking import build_all_chunks, save_chunks
from src.data_cleaning import resolve_processed_dir

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_build_and_save_chunks(tmp_path: Path) -> None:
    result = build_all_chunks()
    chunks = result["chunks"]
    catalog = result["catalog_store"]
    summary = result["summary"]

    assert summary["total_chunks"] == 3000
    assert summary["total_catalog_records"] == 3000
    assert summary["word_length_stats"]["chunks_over_350_words"] == 0

    seen_ids: set[str] = set()
    for chunk in chunks:
        tid = chunk["title_id"]
        assert tid not in seen_ids
        seen_ids.add(tid)
        assert isinstance(chunk["chunk_text"], str) and len(chunk["chunk_text"]) > 20
        for key, val in chunk["scalar_metadata"].items():
            assert isinstance(val, (str, int, float, bool)), (
                f"Non-scalar metadata {key}={val!r}"
            )
        record = catalog[tid]
        assert "where_to_watch" in record and len(record["where_to_watch"]) >= 1
        assert record["tmdb_url"]

    out_dir = save_chunks(result, processed_dir=tmp_path)
    assert (out_dir / "chunks.json").is_file()
    assert (out_dir / "catalog_store.json").is_file()
    assert (out_dir / "chunking_summary.json").is_file()


def test_saved_chunks_in_workspace() -> None:
    processed_dir = resolve_processed_dir(PROJECT_ROOT)
    for fname in ("chunks.json", "catalog_store.json", "chunking_summary.json"):
        assert (processed_dir / fname).is_file()

    chunks = json.loads((processed_dir / "chunks.json").read_text(encoding="utf-8"))
    catalog = json.loads((processed_dir / "catalog_store.json").read_text(encoding="utf-8"))
    assert len(chunks) == 3000
    assert len(catalog) == 3000
