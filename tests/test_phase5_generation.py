"""Phase 5 tests verifying Groq config, grounded generation, and zero-match handling."""

from __future__ import annotations

import json
from types import SimpleNamespace

from src.generator import GroqConfig, MovieBuddyGenerator


class _MockCompletions:
    def create(self, **kwargs):
        assert kwargs["model"] == "openai/gpt-oss-20b"
        assert kwargs["temperature"] == 0.2
        assert kwargs["max_tokens"] == 500
        payload = json.dumps(
            {
                "reasons": {
                    "m_1726": "Action-packed sci-fi adventure matching your request."
                }
            }
        )
        return SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=payload))]
        )


class _MockGroqClient:
    def __init__(self) -> None:
        self.chat = SimpleNamespace(completions=_MockCompletions())


def test_groq_config_from_env() -> None:
    cfg = GroqConfig.from_env()
    assert cfg.model == "openai/gpt-oss-20b"
    assert cfg.temperature == 0.2
    assert cfg.max_tokens == 500
    assert cfg.top_k_results == 5
    assert cfg.session_max_turns == 5


def test_generator_grounded_hydration_with_mock_groq() -> None:
    cfg = GroqConfig(api_key="dummy", model="openai/gpt-oss-20b", temperature=0.2, max_tokens=500)
    gen = MovieBuddyGenerator(config=cfg, client=_MockGroqClient())
    retrieval = {
        "status": "ok",
        "results": [
            {
                "title_id": "m_1726",
                "title": "Iron Man",
                "type": "Movie",
                "release_year": 2008,
                "language": "English",
                "runtime_min": 126,
                "seasons": None,
                "rating": 7.7,
                "hook": "Heroes aren't born. They're built.",
                "where_to_watch": [
                    {
                        "platform_group": "JioHotstar",
                        "access_type": "Subscription",
                        "region": "IN",
                        "as_of": "2026-11-21",
                    }
                ],
                "tmdb_url": "https://www.themoviedb.org/movie/1726",
            }
        ],
    }
    out = gen.generate("superhero action", retrieval)
    assert out["status"] == "ok"
    assert out["mode"] == "groq (openai/gpt-oss-20b)"
    assert len(out["picks"]) == 1
    assert out["picks"][0]["why_it_matches"] == "Action-packed sci-fi adventure matching your request."
    assert out["picks"][0]["tmdb_url"] == "https://www.themoviedb.org/movie/1726"


def test_generator_zero_match_returns_no_picks() -> None:
    cfg = GroqConfig(api_key="")
    gen = MovieBuddyGenerator(config=cfg)
    out = gen.generate(
        "Kannada movie from 1980s free on Netflix",
        {
            "status": "no_match",
            "message": "Nothing in the dataset matches all of those filters.",
            "results": [],
            "relax_suggestions": ["platform (Netflix)"],
        },
    )
    assert out["status"] == "no_match"
    assert out["picks"] == []
    assert "platform (Netflix)" in out["message"]
