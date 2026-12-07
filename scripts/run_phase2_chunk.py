"""CLI runner for Phase 2: Build atomic chunks, save to data/processed, and preview samples."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.chunking import build_all_chunks, save_chunks


def main() -> None:
    result = build_all_chunks()
    out_dir = save_chunks(result)

    print(f"Saved chunked datasets to: {out_dir}")
    print("\n=== CHUNKING SUMMARY ===")
    print(json.dumps(result["summary"], ensure_ascii=False, indent=2))

    movie_chunk = next(
        c for c in result["chunks"] if c["scalar_metadata"].get("type") == "Movie"
    )
    series_chunk = next(
        c for c in result["chunks"] if c["scalar_metadata"].get("type") == "Series"
    )

    print("\n=== SAMPLE CHUNK 1 (Movie) ===")
    print(json.dumps(movie_chunk, ensure_ascii=False, indent=2))

    print("\n=== SAMPLE CHUNK 2 (Series) ===")
    print(json.dumps(series_chunk, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
