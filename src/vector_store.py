"""Phase 3: Offline ONNX embeddings (FastEmbed BGE-small) and persistent ChromaDB."""

from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

import chromadb
from fastembed import TextEmbedding

from src.data_cleaning import PROJECT_ROOT, resolve_processed_dir

EMBEDDING_MODEL_NAME = "BAAI/bge-small-en-v1.5"
EMBEDDING_DIMENSION = 384
COLLECTION_NAME = "movie_buddy_titles"


def resolve_chroma_dir(project_root: Path = PROJECT_ROOT) -> Path:
    """Return the persistent ChromaDB path inside the active data folder (data/chroma)."""
    if (project_root / "data").is_dir():
        return project_root / "data" / "chroma"
    return project_root / "Data" / "chroma"


def get_embedding_model(model_name: str = EMBEDDING_MODEL_NAME) -> TextEmbedding:
    """Load FastEmbed ONNX embedding model locally on CPU (no PyTorch, no API key)."""
    return TextEmbedding(model_name=model_name)


def get_chroma_client(chroma_dir: Path | None = None) -> chromadb.PersistentClient:
    """Open or create the persistent local ChromaDB client inside data/chroma."""
    target_dir = chroma_dir or resolve_chroma_dir()
    target_dir.mkdir(parents=True, exist_ok=True)
    return chromadb.PersistentClient(path=str(target_dir))


def _directory_size_mb(path: Path) -> float:
    total_bytes = sum(f.stat().st_size for f in path.rglob("*") if f.is_file())
    return round(total_bytes / (1024 * 1024), 2)


def build_vector_index(
    processed_dir: Path | None = None,
    chroma_dir: Path | None = None,
    batch_size: int = 128,
    reset_collection: bool = True,
) -> dict[str, Any]:
    """Embed all 3,000 chunks with FastEmbed BGE-small and persist into ChromaDB."""
    src_dir = processed_dir or resolve_processed_dir()
    db_dir = chroma_dir or resolve_chroma_dir()

    chunks: list[dict[str, Any]] = json.loads(
        (src_dir / "chunks.json").read_text(encoding="utf-8")
    )
    if not chunks:
        raise ValueError("chunks.json is empty; run Phase 2 chunking first.")

    t0 = time.perf_counter()
    embedder = get_embedding_model()
    client = get_chroma_client(db_dir)

    if reset_collection:
        existing = {col.name for col in client.list_collections()}
        if COLLECTION_NAME in existing:
            client.delete_collection(name=COLLECTION_NAME)

    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={
            "hnsw:space": "cosine",
            "embedding_model": EMBEDDING_MODEL_NAME,
        },
    )

    total = len(chunks)
    for start in range(0, total, batch_size):
        batch = chunks[start : start + batch_size]
        ids = [item["title_id"] for item in batch]
        documents = [item["chunk_text"] for item in batch]
        metadatas = [item["scalar_metadata"] for item in batch]
        embeddings = [vec.tolist() for vec in embedder.embed(documents, batch_size=batch_size)]

        if len(embeddings[0]) != EMBEDDING_DIMENSION:
            raise ValueError(
                f"Expected {EMBEDDING_DIMENSION}-dim embeddings, got {len(embeddings[0])}"
            )

        collection.upsert(
            ids=ids,
            embeddings=embeddings,
            documents=documents,
            metadatas=metadatas,
        )

    elapsed_sec = round(time.perf_counter() - t0, 2)
    count = collection.count()
    if count != total:
        raise RuntimeError(f"Expected {total} vectors in ChromaDB, found {count}")

    summary = {
        "embedding_model": EMBEDDING_MODEL_NAME,
        "embedding_dimension": EMBEDDING_DIMENSION,
        "collection_name": COLLECTION_NAME,
        "chroma_dir": str(db_dir),
        "vector_count": count,
        "disk_size_mb": _directory_size_mb(db_dir),
        "build_seconds": elapsed_sec,
    }
    (src_dir / "vector_index_summary.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return summary
