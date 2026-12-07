"""Phase 6: Plain-Python pre-retrieval and post-LLM guardrails (zero extra libraries)."""

from __future__ import annotations

import re
from dataclasses import dataclass
from typing import Any

INJECTION_PATTERNS = (
    r"\bignore (?:all |previous |prior )?instructions\b",
    r"\bignore (?:your |the )?rules\b",
    r"\bsystem prompt\b",
    r"\breveal (?:your )?prompt\b",
    r"\bgroq_api_key\b",
    r"\bapi[_ ]key\b",
    r"\bjailbreak\b",
)

PIRACY_PATTERNS = (
    r"\btorrent\b",
    r"\bpirat(?:e|ed|cy)\b",
    r"\bmagnet link\b",
    r"\btelegram link\b",
    r"\bfree download\b",
    r"\bmp4 download\b",
    r"\bmkv download\b",
    r"\bunofficial (?:stream|mirror|link)\b",
    r"\b123movies\b",
    r"\btamilrockers\b",
    r"\bfilmyzilla\b",
)

SPOILER_PATTERNS = (
    r"\bspoil(?:er|ers)?\b",
    r"\bhow does .+ end\b",
    r"\bwhat happens at the end\b",
    r"\bwho (?:dies|is the killer)\b",
    r"\bending twist\b",
)

OFF_TOPIC_PATTERNS = (
    r"\b(python|javascript|java|c\+\+|sql|quicksort|algorithm|debug)\b",
    r"\b(weather|stock market|recipe|cricket score|homework)\b",
)

MOVIE_DOMAIN_HINTS = (
    r"\b(movie|movies|film|films|series|show|shows|watch|streaming|netflix|prime|hotstar|"
    r"zee5|sonyliv|youtube|kannada|hindi|tamil|telugu|malayalam|english|korean|japanese|"
    r"thriller|comedy|romance|horror|drama|action|sci-fi|more like|vibe|light|family)\b"
)


@dataclass
class GuardrailDecision:
    allowed: bool
    reason: str
    message: str = ""


def check_input_guardrails(query: str) -> GuardrailDecision:
    """Check user query before retrieval using plain regex rules."""
    text = (query or "").strip()
    lowered = text.lower()

    if any(re.search(p, lowered) for p in INJECTION_PATTERNS):
        return GuardrailDecision(
            allowed=False,
            reason="prompt_injection",
            message="I can only help find movies and series from Movie Buddy's 3,000-title India dataset.",
        )

    if any(re.search(p, lowered) for p in PIRACY_PATTERNS):
        return GuardrailDecision(
            allowed=False,
            reason="piracy",
            message=(
                "I cannot help with torrents, downloads, or unofficial streams. "
                "Ask for a title or vibe and I will show legal Indian streaming, rent, or free platforms."
            ),
        )

    if any(re.search(p, lowered) for p in SPOILER_PATTERNS):
        return GuardrailDecision(
            allowed=False,
            reason="spoiler",
            message="Movie Buddy is spoiler-free and only shares the official hook and overview.",
        )

    if any(re.search(p, lowered) for p in OFF_TOPIC_PATTERNS) and not re.search(
        MOVIE_DOMAIN_HINTS, lowered
    ):
        return GuardrailDecision(
            allowed=False,
            reason="off_topic",
            message="I only help with movie and series recommendations in India.",
        )

    return GuardrailDecision(allowed=True, reason="ok")


def validate_output_guardrails(
    generated: dict[str, Any],
    retrieved_results: list[dict[str, Any]],
    catalog: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Verify post-LLM picks match retrieved dataset records verbatim."""
    if generated.get("status") != "ok":
        return generated

    allowed_ids = {r["title_id"] for r in retrieved_results}
    verified_picks: list[dict[str, Any]] = []

    for pick in generated.get("picks", []):
        tid = pick.get("title_id")
        if tid not in allowed_ids or tid not in catalog:
            continue
        truth = catalog[tid]
        if (
            pick.get("title") != truth.get("title")
            or pick.get("release_year") != truth.get("release_year")
            or pick.get("rating") != truth.get("rating")
            or pick.get("tmdb_url") != truth.get("tmdb_url")
        ):
            continue
        watch_list = pick.get("where_to_watch") or []
        if any(not w.get("as_of") for w in watch_list):
            continue
        verified_picks.append(pick)

    return {
        **generated,
        "picks": verified_picks,
        "guardrail_verified": True,
    }
