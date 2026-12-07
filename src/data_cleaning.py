"""Phase 1: Load and clean all sheets from movie_buddy_starter_3000.xlsx."""

from __future__ import annotations

import json
from collections import defaultdict
from datetime import date, datetime
from pathlib import Path
from typing import Any

import openpyxl

PROJECT_ROOT = Path(__file__).resolve().parent.parent

LIST_COLUMNS = (
    "origin_country",
    "genres",
    "keywords",
    "mood",
    "themes",
    "watch_with",
    "content_notes",
    "director_or_creator",
    "top_cast",
    "streaming_in",
)

INT_COLUMNS = ("release_year", "runtime_min", "seasons", "episodes", "vote_count")
FLOAT_COLUMNS = ("binge_hours", "rating", "popularity")
BOOL_COLUMNS = ("free_to_watch", "has_plot")


def resolve_excel_path(project_root: Path = PROJECT_ROOT) -> Path:
    """Resolve the starter Excel path safely across case-sensitive and insensitive filesystems."""
    candidates = (
        project_root / "Data" / "movie_buddy_starter_3000.xlsx",
        project_root / "data" / "movie_buddy_starter_3000.xlsx",
    )
    for path in candidates:
        if path.is_file():
            return path
    raise FileNotFoundError(
        f"Starter dataset not found in {[str(p) for p in candidates]}"
    )


def resolve_processed_dir(project_root: Path = PROJECT_ROOT) -> Path:
    """Return the processed output directory under the active data folder."""
    if (project_root / "data").is_dir():
        return project_root / "data" / "processed"
    return project_root / "Data" / "processed"


def normalize_text(value: Any) -> str | None:
    """Trim string values and convert empty/blank strings to None."""
    if value is None:
        return None
    if isinstance(value, (datetime, date)):
        return value.isoformat()[:10]
    text = str(value).strip()
    return text if text else None


def normalize_certification(value: Any) -> str:
    """Normalize India certification values; empty values become 'Unknown'."""
    text = normalize_text(value)
    if text is None:
        return "Unknown"
    collapsed = " ".join(text.split())
    if collapsed.upper() == "U/A":
        return "UA"
    if collapsed.upper() == "UA":
        return "UA"
    if collapsed.upper() == "U":
        return "U"
    if collapsed.upper() == "A":
        return "A"
    return collapsed


def parse_int(value: Any) -> int | None:
    """Convert numeric Excel cells (e.g., 2008.0) to int while preserving None."""
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None
    return int(round(float(value)))


def parse_float(value: Any) -> float | None:
    """Convert numeric Excel cells to float while preserving None."""
    if value is None:
        return None
    if isinstance(value, str):
        value = value.strip()
        if not value:
            return None
    return float(value)


def parse_bool(value: Any) -> bool:
    """Parse boolean or string TRUE/FALSE values strictly."""
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return bool(value)
    text = normalize_text(value)
    if text is None:
        return False
    lowered = text.lower()
    if lowered in {"true", "1", "yes"}:
        return True
    if lowered in {"false", "0", "no"}:
        return False
    raise ValueError(f"Cannot parse boolean value: {value!r}")


def parse_csv_list(value: Any) -> list[str]:
    """Split comma-separated text fields into a deduplicated list of trimmed strings."""
    text = normalize_text(value)
    if text is None:
        return []
    seen: set[str] = set()
    items: list[str] = []
    for part in text.split(","):
        cleaned = part.strip()
        if cleaned and cleaned not in seen:
            seen.add(cleaned)
            items.append(cleaned)
    return items


def _clean_titles_row(raw: dict[str, Any]) -> dict[str, Any]:
    cleaned: dict[str, Any] = {}
    for key, value in raw.items():
        if key == "certification_in":
            cleaned[key] = normalize_certification(value)
        elif key in INT_COLUMNS:
            cleaned[key] = parse_int(value)
        elif key in FLOAT_COLUMNS:
            cleaned[key] = parse_float(value)
        elif key in BOOL_COLUMNS:
            cleaned[key] = parse_bool(value)
        elif key in LIST_COLUMNS:
            cleaned[key] = parse_csv_list(value)
        else:
            cleaned[key] = normalize_text(value)

    # Keep series-only fields null for movies even if unexpected noise exists
    if cleaned.get("type") == "Movie":
        cleaned["seasons"] = None
        cleaned["episodes"] = None
        cleaned["binge_hours"] = None
        cleaned["status"] = None

    return cleaned


def _clean_where_to_watch_row(raw: dict[str, Any]) -> dict[str, Any]:
    return {
        "title_id": normalize_text(raw.get("title_id")),
        "title": normalize_text(raw.get("title")),
        "platform": normalize_text(raw.get("platform")),
        "platform_group": normalize_text(raw.get("platform_group")),
        "access_type": normalize_text(raw.get("access_type")),
        "region": (normalize_text(raw.get("region")) or "IN").upper(),
        "as_of": normalize_text(raw.get("as_of")),
    }


def _clean_generic_row(raw: dict[str, Any]) -> dict[str, str | None]:
    return {str(k).strip(): normalize_text(v) for k, v in raw.items()}


def _read_sheet_dicts(ws: Any) -> list[dict[str, Any]]:
    rows = ws.iter_rows(values_only=True)
    headers = [str(h).strip() for h in next(rows)]
    records: list[dict[str, Any]] = []
    for row in rows:
        if not any(cell is not None and str(cell).strip() != "" for cell in row):
            continue
        records.append(dict(zip(headers, row)))
    return records


def aggregate_where_to_watch(
    watch_rows: list[dict[str, Any]],
) -> dict[str, list[dict[str, str | None]]]:
    """Group India availability by title_id using deduplicated platform_group + access_type."""
    grouped: dict[str, list[dict[str, str | None]]] = defaultdict(list)
    seen_keys: dict[str, set[tuple[str | None, str | None, str | None]]] = defaultdict(set)

    for row in watch_rows:
        title_id = row["title_id"]
        if not title_id:
            continue
        dedup_key = (row["platform_group"], row["access_type"], row["as_of"])
        if dedup_key in seen_keys[title_id]:
            continue
        seen_keys[title_id].add(dedup_key)
        grouped[title_id].append(
            {
                "platform_group": row["platform_group"],
                "access_type": row["access_type"],
                "region": row["region"],
                "as_of": row["as_of"],
            }
        )

    return dict(grouped)


def load_and_clean_workbook(
    excel_path: Path | None = None,
) -> dict[str, Any]:
    """Load all four sheets from the starter workbook and clean them per Data Dictionary."""
    source_path = excel_path or resolve_excel_path()
    wb = openpyxl.load_workbook(source_path, read_only=True, data_only=True)
    try:
        titles_raw = _read_sheet_dicts(wb["Titles"])
        watch_raw = _read_sheet_dicts(wb["Where to watch"])
        dict_raw = _read_sheet_dicts(wb["Data dictionary"])
        credits_raw = _read_sheet_dicts(wb["Sources and credits"])
    finally:
        wb.close()

    titles_clean = [_clean_titles_row(r) for r in titles_raw]
    watch_clean = [_clean_where_to_watch_row(r) for r in watch_raw]
    data_dictionary_clean = [_clean_generic_row(r) for r in dict_raw]
    sources_credits_clean = [_clean_generic_row(r) for r in credits_raw]

    title_ids = {row["title_id"] for row in titles_clean}
    orphan_watch_ids = sorted(
        {
            row["title_id"]
            for row in watch_clean
            if row["title_id"] not in title_ids
        }
    )
    if orphan_watch_ids:
        raise ValueError(f"Found orphan title_ids in Where to watch: {orphan_watch_ids[:5]}")

    watch_by_title = aggregate_where_to_watch(watch_clean)

    summary = {
        "source_file": str(source_path),
        "sheet_row_counts": {
            "Titles": len(titles_clean),
            "Where to watch": len(watch_clean),
            "Data dictionary": len(data_dictionary_clean),
            "Sources and credits": len(sources_credits_clean),
        },
        "titles_breakdown": {
            "movies": sum(1 for r in titles_clean if r["type"] == "Movie"),
            "series": sum(1 for r in titles_clean if r["type"] == "Series"),
            "unknown_certification_count": sum(
                1 for r in titles_clean if r["certification_in"] == "Unknown"
            ),
            "null_runtime_count": sum(1 for r in titles_clean if r["runtime_min"] is None),
            "free_to_watch_count": sum(1 for r in titles_clean if r["free_to_watch"]),
            "has_plot_true_count": sum(1 for r in titles_clean if r["has_plot"]),
        },
        "where_to_watch_breakdown": {
            "raw_clean_rows": len(watch_clean),
            "unique_title_ids": len(watch_by_title),
            "deduped_platform_group_rows": sum(len(v) for v in watch_by_title.values()),
            "unique_platform_groups": len(
                {r["platform_group"] for r in watch_clean if r["platform_group"]}
            ),
        },
    }

    return {
        "titles": titles_clean,
        "where_to_watch": watch_clean,
        "where_to_watch_by_title": watch_by_title,
        "data_dictionary": data_dictionary_clean,
        "sources_and_credits": sources_credits_clean,
        "summary": summary,
    }


def save_processed_data(
    cleaned: dict[str, Any],
    output_dir: Path | None = None,
) -> Path:
    """Persist cleaned sheets and summary JSON files into data/processed."""
    target_dir = output_dir or resolve_processed_dir()
    target_dir.mkdir(parents=True, exist_ok=True)

    outputs = {
        "titles_clean.json": cleaned["titles"],
        "where_to_watch_clean.json": cleaned["where_to_watch"],
        "where_to_watch_by_title.json": cleaned["where_to_watch_by_title"],
        "data_dictionary_clean.json": cleaned["data_dictionary"],
        "sources_and_credits_clean.json": cleaned["sources_and_credits"],
        "cleaning_summary.json": cleaned["summary"],
    }

    for filename, payload in outputs.items():
        out_path = target_dir / filename
        out_path.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )

    return target_dir
