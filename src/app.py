"""Phase 7: Lightweight FastAPI server connecting ui/index.html to Phases 4–6."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from src.data_cleaning import PROJECT_ROOT
from src.generator import MovieBuddyGenerator
from src.guardrails import check_input_guardrails, validate_output_guardrails
from src.retriever import MovieBuddyRetriever

UI_INDEX_PATH = PROJECT_ROOT / "ui" / "index.html"

_state: dict[str, Any] = {}


def get_retriever() -> MovieBuddyRetriever:
    if "retriever" not in _state:
        _state["retriever"] = MovieBuddyRetriever()
    return _state["retriever"]


def get_generator() -> MovieBuddyGenerator:
    if "generator" not in _state:
        _state["generator"] = MovieBuddyGenerator()
    return _state["generator"]


@asynccontextmanager
async def lifespan(_app: FastAPI):
    get_retriever()
    get_generator()
    yield


app = FastAPI(title="Movie Buddy", lifespan=lifespan)


class RecommendRequest(BaseModel):
    query: str = Field(..., min_length=1, max_length=1000)


@app.get("/")
async def serve_index() -> FileResponse:
    return FileResponse(UI_INDEX_PATH)


@app.get("/health")
async def health_check() -> dict[str, Any]:
    retriever = get_retriever()
    return {"status": "ok", "titles": len(retriever.catalog)}


def _run_pipeline(query: str) -> dict[str, Any]:
    decision = check_input_guardrails(query)
    if not decision.allowed:
        return {
            "query": query,
            "status": "blocked",
            "reason": decision.reason,
            "message": decision.message,
            "picks": [],
            "relax_suggestions": [],
        }

    retriever = get_retriever()
    generator = get_generator()
    retrieval_result = retriever.search(query, top_k=generator.config.top_k_results)
    generated = generator.generate(query, retrieval_result)
    verified = validate_output_guardrails(
        generated,
        retrieval_result.get("results", []),
        retriever.catalog,
    )
    verified["relax_suggestions"] = retrieval_result.get("relax_suggestions", [])
    return verified


@app.post("/api/recommend")
async def recommend(req: RecommendRequest) -> dict[str, Any]:
    return await run_in_threadpool(_run_pipeline, req.query)
