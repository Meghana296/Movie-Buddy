"""CLI runner for Phase 5: Test 2 scenarios end-to-end (Retrieval + Groq Generation)."""

from __future__ import annotations

import json
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.generator import MovieBuddyGenerator
from src.retriever import MovieBuddyRetriever

SCENARIOS = [
    "Something light about friendship, Kannada or Hindi, under 2 hours, free to watch",
    "Kannada movie from 1980s free to watch on Netflix",
]


def main() -> None:
    retriever = MovieBuddyRetriever()
    generator = MovieBuddyGenerator()

    for idx, query in enumerate(SCENARIOS, start=1):
        t0 = time.perf_counter()
        retrieved = retriever.search(query, top_k=5)
        generated = generator.generate(query, retrieved)
        elapsed_ms = round((time.perf_counter() - t0) * 1000, 1)

        print(f"\n=== SCENARIO {idx} ({elapsed_ms} ms) ===")
        print(f"Query: {query}")
        print(f"Status: {generated['status']} | Mode: {generated['mode']}")
        print(f"Message: {generated['message']}")
        for pick in generated["picks"][:2]:
            print(json.dumps(pick, ensure_ascii=False))


if __name__ == "__main__":
    main()
