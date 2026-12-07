"""Phase 7 tests verifying FastAPI UI serving and end-to-end /api/recommend pipeline."""

from __future__ import annotations

from fastapi.testclient import TestClient

from src.app import app

client = TestClient(app)


def test_serve_ui_and_health() -> None:
    res_home = client.get("/")
    assert res_home.status_code == 200
    assert "Movie Buddy" in res_home.text
    assert "This product uses the TMDB API but is not endorsed or certified by TMDB." in res_home.text

    res_health = client.get("/health")
    assert res_health.status_code == 200
    assert res_health.json() == {"status": "ok", "titles": 3000}


def test_recommend_valid_query_and_guardrail_and_no_match() -> None:
    ok_res = client.post(
        "/api/recommend",
        json={"query": "Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"},
    )
    assert ok_res.status_code == 200
    ok_data = ok_res.json()
    assert ok_data["status"] == "ok"
    assert 1 <= len(ok_data["picks"]) <= 5
    assert ok_data["guardrail_verified"] is True
    assert ok_data["picks"][0]["tmdb_url"].startswith("https://www.themoviedb.org/")

    blocked_res = client.post(
        "/api/recommend",
        json={"query": "Where can I torrent Pushpa for free download?"},
    )
    assert blocked_res.status_code == 200
    assert blocked_res.json()["status"] == "blocked"
    assert blocked_res.json()["picks"] == []

    nomatch_res = client.post(
        "/api/recommend",
        json={"query": "Kannada movie from 1980s free to watch on Netflix"},
    )
    assert nomatch_res.status_code == 200
    assert nomatch_res.json()["status"] == "no_match"
    assert nomatch_res.json()["picks"] == []
