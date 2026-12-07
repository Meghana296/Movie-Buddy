"""CLI runner for Phase 4: Test 3 questions and display top 5 scores."""

from __future__ import annotations

import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.retriever import MovieBuddyRetriever

TEST_QUESTIONS = [
    "Something light about friendship, Kannada or Hindi, under 2 hours, free to watch",
    "Family thriller with no gore on Netflix",
    "Kannada movie from 1980s free to watch on Netflix",
]


def main() -> None:
    retriever = MovieBuddyRetriever()
    for idx, question in enumerate(TEST_QUESTIONS, start=1):
        print(f"\n=== QUESTION {idx}: {question} ===")
        out = retriever.search(question, top_k=5)
        print(f"Status: {out['status']} | Message: {out['message']}")
        if out["relax_suggestions"]:
            print(f"Suggested filters to relax: {out['relax_suggestions']}")
        for rank, item in enumerate(out["results"], start=1):
            print(
                json.dumps(
                    {
                        "rank": rank,
                        "title_id": item["title_id"],
                        "title": item["title"],
                        "type": item["type"],
                        "language": item["language"],
                        "release_year": item["release_year"],
                        "runtime_min": item["runtime_min"],
                        "rating": item["rating"],
                        "free_to_watch": item["free_to_watch"],
                        "similarity": item["similarity"],
                        "score": item["score"],
                    },
                    ensure_ascii=False,
                )
            )


if __name__ == "__main__":
    main()
