"""CLI runner for Phase 3: Embed all chunks with FastEmbed and persist to data/chroma."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.vector_store import (
    COLLECTION_NAME,
    build_vector_index,
    get_chroma_client,
    get_embedding_model,
    resolve_chroma_dir,
)


def main() -> None:
    summary = build_vector_index()
    print("=== VECTOR INDEX BUILD SUMMARY ===")
    print(json.dumps(summary, ensure_ascii=False, indent=2))

    # Cold-reload verification + sample filtered semantic query
    chroma_dir = resolve_chroma_dir()
    client = get_chroma_client(chroma_dir)
    collection = client.get_collection(name=COLLECTION_NAME)
    embedder = get_embedding_model()

    query_text = "lighthearted feel good story about friendship"
    query_vec = next(embedder.embed([query_text])).tolist()

    t0 = time.perf_counter()
    results = collection.query(
        query_embeddings=[query_vec],
        n_results=5,
        where={"free_to_watch": True},
        include=["metadatas", "distances"],
    )
    query_ms = round((time.perf_counter() - t0) * 1000, 2)

    print(f"\n=== SAMPLE CHROMADB QUERY ({query_ms} ms, free_to_watch=True) ===")
    print(f"Query: {query_text!r}")
    for tid, meta, dist in zip(
        results["ids"][0],
        results["metadatas"][0],
        results["distances"][0],
    ):
        print(
            json.dumps(
                {
                    "title_id": tid,
                    "type": meta.get("type"),
                    "language": meta.get("language"),
                    "release_year": meta.get("release_year"),
                    "free_to_watch": meta.get("free_to_watch"),
                    "distance": round(dist, 4),
                },
                ensure_ascii=False,
            )
        )


if __name__ == "__main__":
    main()
