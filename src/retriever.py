"""Phase 4: No-LLM two-stage hybrid retriever over ChromaDB + catalog_store.json."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from src.data_cleaning import PROJECT_ROOT, resolve_processed_dir
from src.vector_store import (
    COLLECTION_NAME,
    get_chroma_client,
    get_embedding_model,
    resolve_chroma_dir,
)

LANGUAGE_ALIASES = {
    "english": "English",
    "hollywood": "English",
    "hindi": "Hindi",
    "bollywood": "Hindi",
    "kannada": "Kannada",
    "sandalwood": "Kannada",
    "tamil": "Tamil",
    "kollywood": "Tamil",
    "telugu": "Telugu",
    "tollywood": "Telugu",
    "malayalam": "Malayalam",
    "mollywood": "Malayalam",
    "korean": "Korean",
    "japanese": "Japanese",
    "spanish": "Spanish",
    "french": "French",
}

PLATFORM_ALIASES = {
    "netflix": "Netflix",
    "amazon prime": "Amazon Prime Video",
    "prime video": "Amazon Prime Video",
    "prime": "Amazon Prime Video",
    "hotstar": "JioHotstar",
    "jiohotstar": "JioHotstar",
    "disney+ hotstar": "JioHotstar",
    "zee5": "ZEE5",
    "sonyliv": "SonyLIV",
    "sony liv": "SonyLIV",
    "youtube": "YouTube",
    "sun nxt": "Sun NXT",
    "aha": "aha",
    "mx player": "MX Player",
    "crunchyroll": "Crunchyroll",
    "mubi": "MUBI",
    "apple tv": "Apple TV",
}

CONTENT_EXCLUSION_PATTERNS = {
    "Violence": (r"\bno violence\b", r"\bwithout violence\b", r"\bavoid violence\b"),
    "Gore": (r"\bno gore\b", r"\bwithout gore\b", r"\bavoid gore\b"),
    "Drugs": (r"\bno drugs\b", r"\bwithout drugs\b"),
    "Sexual content": (r"\bno sexual\b", r"\bno nudity\b", r"\bwithout sexual\b"),
    "Suicide or self harm": (r"\bno suicide\b", r"\bno self[- ]harm\b"),
}


@dataclass
class ParsedQuery:
    raw_query: str
    vibe_text: str
    languages: list[str] = field(default_factory=list)
    media_type: str | None = None
    era: str | None = None
    free_to_watch: bool | None = None
    max_runtime_min: int | None = None
    intensity: str | None = None
    platform_group: str | None = None
    watch_with: str | None = None
    kids_safe: bool = False
    exclude_content_notes: list[str] = field(default_factory=list)
    more_like_title: str | None = None


def parse_query(query: str) -> ParsedQuery:
    """Deterministically extract structured filters and vibe text (no LLM)."""
    text = (query or "").strip()
    lowered = text.lower()

    more_like_title: str | None = None
    ml_match = re.search(r"(?:more like|similar to)\s+['\"]?([^,?.!]+)['\"]?", lowered)
    if ml_match:
        more_like_title = ml_match.group(1).strip()

    languages: list[str] = []
    for token, canonical in LANGUAGE_ALIASES.items():
        if re.search(rf"\b{re.escape(token)}\b", lowered) and canonical not in languages:
            languages.append(canonical)

    media_type: str | None = None
    if re.search(r"\b(series|tv show|shows|web series)\b", lowered):
        media_type = "Series"
    elif re.search(r"\b(movie|movies|film|films)\b", lowered):
        media_type = "Movie"

    era: str | None = None
    era_match = re.search(r"\b(19\d0|20\d0)s\b|\b(\d0)s\b", lowered)
    if era_match:
        if era_match.group(1):
            era = f"{era_match.group(1)}s"
        elif era_match.group(2):
            decade = int(era_match.group(2))
            era = f"19{decade}s" if decade >= 30 else f"20{decade:02d}s"

    free_to_watch: bool | None = None
    if re.search(r"\b(free to watch|free|without subscription)\b", lowered):
        free_to_watch = True

    max_runtime_min: int | None = None
    hr_match = re.search(r"(?:under|less than|below|<)\s*(\d+(?:\.\d+)?)\s*(?:hr|hrs|hour|hours)\b", lowered)
    min_match = re.search(r"(?:under|less than|below|<)\s*(\d+)\s*(?:min|mins|minute|minutes)\b", lowered)
    if hr_match:
        max_runtime_min = int(round(float(hr_match.group(1)) * 60))
    elif min_match:
        max_runtime_min = int(min_match.group(1))

    intensity: str | None = None
    if re.search(r"\b(light|lighthearted|feel[- ]good|cozy)\b", lowered):
        intensity = "Light"
    elif re.search(r"\b(heavy|dark|intense|gritty)\b", lowered):
        intensity = "Heavy"

    platform_group: str | None = None
    for alias, canonical in PLATFORM_ALIASES.items():
        if re.search(rf"\b{re.escape(alias)}\b", lowered):
            platform_group = canonical
            break

    watch_with: str | None = None
    for target in ("family", "friends", "date", "alone"):
        if re.search(rf"\b{target}\b", lowered):
            watch_with = target.capitalize()
            break

    kids_safe = bool(re.search(r"\b(kids|children|u rated|family[- ]friendly)\b", lowered))

    exclude_notes: list[str] = []
    for note, patterns in CONTENT_EXCLUSION_PATTERNS.items():
        if any(re.search(p, lowered) for p in patterns):
            exclude_notes.append(note)

    return ParsedQuery(
        raw_query=text,
        vibe_text=text,
        languages=languages,
        media_type=media_type,
        era=era,
        free_to_watch=free_to_watch,
        max_runtime_min=max_runtime_min,
        intensity=intensity,
        platform_group=platform_group,
        watch_with=watch_with,
        kids_safe=kids_safe,
        exclude_content_notes=exclude_notes,
        more_like_title=more_like_title,
    )


def build_chroma_where(parsed: ParsedQuery) -> dict[str, Any] | None:
    """Build ChromaDB scalar metadata filter from ParsedQuery."""
    clauses: list[dict[str, Any]] = []
    if parsed.media_type:
        clauses.append({"type": parsed.media_type})
    if len(parsed.languages) == 1:
        clauses.append({"language": parsed.languages[0]})
    elif len(parsed.languages) > 1:
        clauses.append({"language": {"$in": parsed.languages}})
    if parsed.era:
        clauses.append({"era": parsed.era})
    if parsed.free_to_watch is True:
        clauses.append({"free_to_watch": True})
    if parsed.max_runtime_min is not None:
        clauses.append({"runtime_min": {"$lte": parsed.max_runtime_min}})
    if parsed.intensity:
        clauses.append({"intensity": parsed.intensity})

    if not clauses:
        return None
    if len(clauses) == 1:
        return clauses[0]
    return {"$and": clauses}


class MovieBuddyRetriever:
    """Two-stage hybrid retriever using ChromaDB + catalog_store.json."""

    def __init__(
        self,
        processed_dir: Path | None = None,
        chroma_dir: Path | None = None,
    ) -> None:
        self.processed_dir = processed_dir or resolve_processed_dir(PROJECT_ROOT)
        self.chroma_dir = chroma_dir or resolve_chroma_dir(PROJECT_ROOT)
        self.catalog: dict[str, dict[str, Any]] = json.loads(
            (self.processed_dir / "catalog_store.json").read_text(encoding="utf-8")
        )
        self.client = get_chroma_client(self.chroma_dir)
        self.collection = self.client.get_collection(name=COLLECTION_NAME)
        self.embedder = get_embedding_model()

    def _find_seed_title_id(self, title_query: str) -> str | None:
        target = re.sub(r"[^a-z0-9 ]+", "", title_query.lower()).strip()
        best_id: str | None = None
        best_votes = -1
        for tid, rec in self.catalog.items():
            cand = re.sub(r"[^a-z0-9 ]+", "", (rec.get("title") or "").lower()).strip()
            if cand == target:
                votes = rec.get("vote_count") or 0
                if votes > best_votes:
                    best_votes = votes
                    best_id = tid
        return best_id

    def _passes_post_filters(self, rec: dict[str, Any], parsed: ParsedQuery) -> bool:
        if parsed.platform_group and parsed.platform_group not in rec.get("platform_groups", []):
            return False
        if parsed.watch_with and parsed.watch_with not in rec.get("watch_with", []):
            return False
        if parsed.exclude_content_notes:
            notes = set(rec.get("content_notes", []))
            if any(ex in notes for ex in parsed.exclude_content_notes):
                return False
        if parsed.kids_safe:
            cert = rec.get("certification_in", "Unknown")
            if cert in {"Unknown", "A", "U/A 16+"} or "Adults only (A)" in rec.get("content_notes", []):
                return False
        return True

    def _query_candidates(
        self,
        query_vec: list[float],
        parsed: ParsedQuery,
        exclude_id: str | None = None,
        n_results: int = 50,
    ) -> list[dict[str, Any]]:
        where = build_chroma_where(parsed)
        raw = self.collection.query(
            query_embeddings=[query_vec],
            n_results=n_results,
            where=where,
            include=["distances"],
        )
        picks: list[dict[str, Any]] = []
        for tid, dist in zip(raw["ids"][0], raw["distances"][0]):
            if exclude_id and tid == exclude_id:
                continue
            rec = self.catalog.get(tid)
            if not rec or not self._passes_post_filters(rec, parsed):
                continue
            similarity = max(0.0, 1.0 - float(dist))
            rating_norm = float(rec.get("rating") or 0.0) / 10.0
            score = round(0.75 * similarity + 0.25 * rating_norm, 4)
            picks.append(
                {
                    "title_id": tid,
                    "title": rec["title"],
                    "type": rec["type"],
                    "language": rec["language"],
                    "release_year": rec["release_year"],
                    "runtime_min": rec["runtime_min"],
                    "seasons": rec["seasons"],
                    "rating": rec["rating"],
                    "certification_in": rec["certification_in"],
                    "free_to_watch": rec["free_to_watch"],
                    "platform_groups": rec["platform_groups"],
                    "similarity": round(similarity, 4),
                    "score": score,
                    "hook": rec["hook"],
                    "where_to_watch": rec["where_to_watch"],
                    "tmdb_url": rec["tmdb_url"],
                }
            )
        picks.sort(key=lambda x: x["score"], reverse=True)
        return picks[:5]

    def _suggest_relaxations(
        self,
        query_vec: list[float],
        parsed: ParsedQuery,
        exclude_id: str | None = None,
    ) -> list[str]:
        relax_fields = [
            ("free_to_watch", None, "free to watch"),
            ("max_runtime_min", None, "runtime limit"),
            ("platform_group", None, f"platform ({parsed.platform_group})"),
            ("era", None, f"era ({parsed.era})"),
            ("intensity", None, f"intensity ({parsed.intensity})"),
            ("languages", [], "language"),
        ]
        suggestions: list[str] = []
        for attr, reset_val, label in relax_fields:
            current = getattr(parsed, attr)
            if not current:
                continue
            relaxed = ParsedQuery(**{**parsed.__dict__, attr: reset_val})
            if self._query_candidates(query_vec, relaxed, exclude_id=exclude_id, n_results=20):
                suggestions.append(label)
        return suggestions

    def search(self, query: str, top_k: int = 5) -> dict[str, Any]:
        """Run two-stage retrieval and return up to top_k picks or zero-match relaxation."""
        parsed = parse_query(query)
        if not parsed.raw_query:
            return {
                "query": query,
                "status": "empty_query",
                "message": "Please describe what mood, genre, or filters you are looking for.",
                "results": [],
                "relax_suggestions": [],
            }

        exclude_id: str | None = None
        if parsed.more_like_title:
            seed_id = self._find_seed_title_id(parsed.more_like_title)
            if not seed_id:
                return {
                    "query": query,
                    "status": "not_in_dataset",
                    "message": f"'{parsed.more_like_title}' is not in Movie Buddy's 3,000-title dataset.",
                    "results": [],
                    "relax_suggestions": [],
                }
            fetched = self.collection.get(ids=[seed_id], include=["embeddings"])
            query_vec = [float(x) for x in fetched["embeddings"][0]]
            exclude_id = seed_id
        else:
            query_vec = next(self.embedder.embed([parsed.vibe_text])).tolist()

        results = self._query_candidates(query_vec, parsed, exclude_id=exclude_id)[:top_k]
        if not results:
            relax = self._suggest_relaxations(query_vec, parsed, exclude_id=exclude_id)
            return {
                "query": query,
                "status": "no_match",
                "message": "Nothing in the dataset matches all of those filters.",
                "results": [],
                "relax_suggestions": relax,
            }

        return {
            "query": query,
            "status": "ok",
            "message": f"Found {len(results)} matching pick(s) from the dataset.",
            "results": results,
            "relax_suggestions": [],
        }
