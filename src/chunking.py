"""Phase 2: Entity-level atomic chunking (1 title = 1 chunk) with vibe enrichment."""

from __future__ import annotations

import json
import statistics
from pathlib import Path
from typing import Any

from src.data_cleaning import resolve_processed_dir

SCALAR_METADATA_KEYS = (
    "title_id",
    "type",
    "language",
    "industry",
    "release_year",
    "era",
    "runtime_min",
    "length_bucket",
    "seasons",
    "episodes",
    "binge_hours",
    "status",
    "intensity",
    "certification_in",
    "free_to_watch",
    "rating",
    "vote_count",
    "popularity",
)


def build_chunk_text(title_row: dict[str, Any]) -> str:
    """Combine search_text with structured vibe/entity tags, excluding guardrails/platforms."""
    parts: list[str] = []
    base = (title_row.get("search_text") or "").strip()
    if base:
        parts.append(base if base.endswith(".") else f"{base}.")

    title = title_row.get("title") or ""
    original_title = title_row.get("original_title") or ""
    if original_title and original_title != title:
        parts.append(f"Original title: {original_title}.")

    if title_row.get("mood"):
        parts.append(f"Mood: {', '.join(title_row['mood'])}.")
    if title_row.get("themes"):
        parts.append(f"Themes: {', '.join(title_row['themes'])}.")
    if title_row.get("intensity"):
        parts.append(f"Intensity: {title_row['intensity']}.")
    if title_row.get("watch_with"):
        parts.append(f"Watch with: {', '.join(title_row['watch_with'])}.")
    if title_row.get("director_or_creator"):
        parts.append(f"Director/Creator: {', '.join(title_row['director_or_creator'])}.")
    if title_row.get("top_cast"):
        parts.append(f"Cast: {', '.join(title_row['top_cast'])}.")

    return " ".join(parts).strip()


def build_scalar_metadata(title_row: dict[str, Any]) -> dict[str, str | int | float | bool]:
    """Extract non-null ChromaDB-compatible scalar metadata."""
    metadata: dict[str, str | int | float | bool] = {}
    for key in SCALAR_METADATA_KEYS:
        value = title_row.get(key)
        if value is None:
            continue
        if isinstance(value, (bool, str, int, float)):
            metadata[key] = value
        else:
            raise TypeError(
                f"Expected scalar for metadata key {key!r}, got {type(value).__name__}"
            )
    return metadata


def build_catalog_record(
    title_row: dict[str, Any],
    watch_entries: list[dict[str, Any]],
) -> dict[str, Any]:
    """Build full catalog record for exact multi-value filtering and card hydration."""
    platform_groups = sorted(
        {entry["platform_group"] for entry in watch_entries if entry.get("platform_group")}
    )
    access_types = sorted(
        {entry["access_type"] for entry in watch_entries if entry.get("access_type")}
    )
    return {
        **title_row,
        "platform_groups": platform_groups,
        "access_types": access_types,
        "where_to_watch": watch_entries,
    }


def build_all_chunks(processed_dir: Path | None = None) -> dict[str, Any]:
    """Create 3,000 atomic chunks and the title_id-keyed catalog store."""
    target_dir = processed_dir or resolve_processed_dir()
    titles: list[dict[str, Any]] = json.loads(
        (target_dir / "titles_clean.json").read_text(encoding="utf-8")
    )
    watch_by_title: dict[str, list[dict[str, Any]]] = json.loads(
        (target_dir / "where_to_watch_by_title.json").read_text(encoding="utf-8")
    )

    chunks: list[dict[str, Any]] = []
    catalog_store: dict[str, dict[str, Any]] = {}

    for row in titles:
        title_id = row["title_id"]
        watch_entries = watch_by_title.get(title_id, [])
        chunk_text = build_chunk_text(row)
        if not chunk_text:
            raise ValueError(f"Empty chunk_text for title_id={title_id}")

        scalar_metadata = build_scalar_metadata(row)
        chunks.append(
            {
                "title_id": title_id,
                "chunk_text": chunk_text,
                "scalar_metadata": scalar_metadata,
            }
        )
        catalog_store[title_id] = build_catalog_record(row, watch_entries)

    char_lens = sorted(len(c["chunk_text"]) for c in chunks)
    word_lens = sorted(len(c["chunk_text"].split()) for c in chunks)
    n = len(chunks)

    summary = {
        "strategy": "Entity-Level Atomic Chunking (1 Title = 1 Chunk) with Vibe-Enriched Text",
        "total_chunks": n,
        "total_catalog_records": len(catalog_store),
        "char_length_stats": {
            "min": char_lens[0],
            "median": statistics.median(char_lens),
            "p95": char_lens[int(n * 0.95)],
            "max": char_lens[-1],
        },
        "word_length_stats": {
            "min": word_lens[0],
            "median": statistics.median(word_lens),
            "p95": word_lens[int(n * 0.95)],
            "max": word_lens[-1],
            "chunks_over_350_words": sum(1 for w in word_lens if w > 350),
        },
    }

    return {
        "chunks": chunks,
        "catalog_store": catalog_store,
        "summary": summary,
    }


def save_chunks(
    chunked: dict[str, Any],
    processed_dir: Path | None = None,
) -> Path:
    """Save chunks.json, catalog_store.json, and chunking_summary.json to data/processed."""
    target_dir = processed_dir or resolve_processed_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    outputs = {
        "chunks.json": chunked["chunks"],
        "catalog_store.json": chunked["catalog_store"],
        "chunking_summary.json": chunked["summary"],
    }
    for filename, payload in outputs.items():
        (target_dir / filename).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    return target_dir
