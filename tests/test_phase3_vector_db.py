"""Phase 3 tests verifying FastEmbed ONNX embeddings and persistent ChromaDB."""

from __future__ import annotations

import sys
import time
from pathlib import Path

from src.data_cleaning import PROJECT_ROOT
from src.vector_store import (
    COLLECTION_NAME,
    EMBEDDING_DIMENSION,
    get_chroma_client,
    get_embedding_model,
    resolve_chroma_dir,
)


def test_chroma_dir_and_count() -> None:
    chroma_dir = resolve_chroma_dir(PROJECT_ROOT)
    assert chroma_dir.is_dir(), f"Missing ChromaDB directory: {chroma_dir}"

    client = get_chroma_client(chroma_dir)
    collection = client.get_collection(name=COLLECTION_NAME)
    assert collection.count() == 3000


def test_sample_records_and_embedding_dim() -> None:
    client = get_chroma_client(resolve_chroma_dir(PROJECT_ROOT))
    collection = client.get_collection(name=COLLECTION_NAME)

    fetched = collection.get(
        ids=["m_1726", "tv_1434"],
        include=["embeddings", "metadatas", "documents"],
    )
    assert fetched["ids"] == ["m_1726", "tv_1434"]
    for emb in fetched["embeddings"]:
        assert len(emb) == EMBEDDING_DIMENSION
    assert fetched["metadatas"][0]["language"] == "English"
    assert fetched["metadatas"][1]["type"] == "Series"


def test_chroma_query_latency_and_no_pytorch() -> None:
    embedder = get_embedding_model()
    query_vec = next(embedder.embed(["light comedy about college friendship"])).tolist()

    client = get_chroma_client(resolve_chroma_dir(PROJECT_ROOT))
    collection = client.get_collection(name=COLLECTION_NAME)

    t0 = time.perf_counter()
    results = collection.query(
        query_embeddings=[query_vec],
        n_results=5,
        where={"type": "Movie"},
        include=["metadatas", "distances"],
    )
    elapsed_ms = (time.perf_counter() - t0) * 1000

    assert len(results["ids"][0]) == 5
    assert all(m["type"] == "Movie" for m in results["metadatas"][0])
    assert elapsed_ms < 5000.0, f"Chroma query too slow: {elapsed_ms:.1f} ms"
    assert "torch" not in sys.modules
    assert "sentence_transformers" not in sys.modules
