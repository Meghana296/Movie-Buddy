"""CLI runner for Phase 1: Load, clean, save, and preview all sheets."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.data_cleaning import load_and_clean_workbook, save_processed_data


def main() -> None:
    cleaned = load_and_clean_workbook()
    output_dir = save_processed_data(cleaned)

    print(f"Saved cleaned datasets to: {output_dir}")
    print("\n=== ROW COUNTS & SUMMARY ===")
    print(json.dumps(cleaned["summary"], ensure_ascii=False, indent=2))

    print("\n=== SAMPLE TITLES (First 3) ===")
    for row in cleaned["titles"][:3]:
        preview = {
            "title_id": row["title_id"],
            "type": row["type"],
            "title": row["title"],
            "language": row["language"],
            "release_year": row["release_year"],
            "runtime_min": row["runtime_min"],
            "certification_in": row["certification_in"],
            "genres": row["genres"],
            "intensity": row["intensity"],
            "free_to_watch": row["free_to_watch"],
            "rating": row["rating"],
        }
        print(json.dumps(preview, ensure_ascii=False))

    print("\n=== SAMPLE WHERE TO WATCH (First 3) ===")
    for row in cleaned["where_to_watch"][:3]:
        print(json.dumps(row, ensure_ascii=False))

    print("\n=== SAMPLE DATA DICTIONARY (First 3) ===")
    for row in cleaned["data_dictionary"][:3]:
        print(json.dumps(row, ensure_ascii=False))

    print("\n=== SOURCES AND CREDITS (All 5) ===")
    for row in cleaned["sources_and_credits"]:
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
