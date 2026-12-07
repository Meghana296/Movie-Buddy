"""Phase 4 tests verifying no-LLM hybrid retrieval, filters, and zero-match handling."""

from __future__ import annotations

from src.retriever import MovieBuddyRetriever, parse_query


def test_parse_query_extracts_facts_free_and_runtime() -> None:
    parsed = parse_query(
        "Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"
    )
    assert set(parsed.languages) == {"Kannada", "Hindi"}
    assert parsed.intensity == "Light"
    assert parsed.max_runtime_min == 120
    assert parsed.free_to_watch is True


def test_retriever_returns_up_to_5_sorted_results() -> None:
    retriever = MovieBuddyRetriever()
    out = retriever.search(
        "Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"
    )
    assert out["status"] == "ok"
    assert 1 <= len(out["results"]) <= 5
    scores = [r["score"] for r in out["results"]]
    assert scores == sorted(scores, reverse=True)
    for r in out["results"]:
        assert r["language"] in {"Kannada", "Hindi"}
        assert r["free_to_watch"] is True
        assert r["runtime_min"] is not None and r["runtime_min"] <= 120


def test_retriever_zero_match_and_more_like_out_of_dataset() -> None:
    retriever = MovieBuddyRetriever()
    no_match = retriever.search("Kannada movie from 1980s free to watch on Netflix")
    assert no_match["status"] == "no_match"
    assert no_match["results"] == []
    assert len(no_match["relax_suggestions"]) >= 1

    missing = retriever.search("more like Nonexistent Movie XYZ 9999")
    assert missing["status"] == "not_in_dataset"
    assert missing["results"] == []
