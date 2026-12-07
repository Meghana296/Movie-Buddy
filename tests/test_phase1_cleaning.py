"""Phase 1 tests verifying Excel loading, cleaning rules, and processed outputs."""

from __future__ import annotations

import json
from pathlib import Path

from src.data_cleaning import (
    load_and_clean_workbook,
    normalize_certification,
    resolve_processed_dir,
    save_processed_data,
)

PROJECT_ROOT = Path(__file__).resolve().parent.parent


def test_normalize_certification_rules() -> None:
    assert normalize_certification(None) == "Unknown"
    assert normalize_certification("") == "Unknown"
    assert normalize_certification("   ") == "Unknown"
    assert normalize_certification("UA ") == "UA"
    assert normalize_certification("U/A") == "UA"
    assert normalize_certification("U/A 13+") == "U/A 13+"
    assert normalize_certification("U") == "U"
    assert normalize_certification("A") == "A"


def test_phase1_load_clean_and_save(tmp_path: Path) -> None:
    cleaned = load_and_clean_workbook()
    summary = cleaned["summary"]

    assert summary["sheet_row_counts"] == {
        "Titles": 3000,
        "Where to watch": 8886,
        "Data dictionary": 46,
        "Sources and credits": 5,
    }
    assert summary["titles_breakdown"] == {
        "movies": 2477,
        "series": 523,
        "unknown_certification_count": 1226,
        "null_runtime_count": 285,
        "free_to_watch_count": 710,
        "has_plot_true_count": 3000,
    }
    assert summary["where_to_watch_breakdown"]["unique_title_ids"] == 3000
    assert summary["where_to_watch_breakdown"]["unique_platform_groups"] == 22

    # Verify integer types and null preservation
    for row in cleaned["titles"]:
        assert isinstance(row["title_id"], str) and row["title_id"]
        assert row["certification_in"] not in (None, "", "UA ", "U/A")
        assert isinstance(row["release_year"], int)
        assert row["runtime_min"] is None or (
            isinstance(row["runtime_min"], int) and row["runtime_min"] > 0
        )
        assert isinstance(row["genres"], list)
        assert isinstance(row["free_to_watch"], bool)

    for row in cleaned["where_to_watch"]:
        assert row["region"] == "IN"
        assert row["platform_group"]
        assert row["access_type"]
        assert row["as_of"]

    out_dir = save_processed_data(cleaned, output_dir=tmp_path)
    assert (out_dir / "titles_clean.json").is_file()
    assert (out_dir / "where_to_watch_clean.json").is_file()
    assert (out_dir / "where_to_watch_by_title.json").is_file()
    assert (out_dir / "data_dictionary_clean.json").is_file()
    assert (out_dir / "sources_and_credits_clean.json").is_file()


def test_saved_processed_files_in_workspace() -> None:
    processed_dir = resolve_processed_dir(PROJECT_ROOT)
    expected = (
        "titles_clean.json",
        "where_to_watch_clean.json",
        "where_to_watch_by_title.json",
        "data_dictionary_clean.json",
        "sources_and_credits_clean.json",
        "cleaning_summary.json",
    )
    for fname in expected:
        fpath = processed_dir / fname
        assert fpath.is_file(), f"Missing processed output: {fpath}"
    titles = json.loads((processed_dir / "titles_clean.json").read_text(encoding="utf-8"))
    assert len(titles) == 3000
