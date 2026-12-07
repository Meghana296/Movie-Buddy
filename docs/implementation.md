# Implementation Plan: Movie Buddy

**Phased Delivery Guide (Phases 0–9) — Free Models, Free Tools & Free-Tier Limits**

Derived from [problemStatement.md](file:///c:/Users/LENOVO/OneDrive/Documents/Movie%20Buddy/docs/problemStatement.md) and [architecture.md](file:///c:/Users/LENOVO/OneDrive/Documents/Movie%20Buddy/docs/architecture.md), this plan breaks down Movie Buddy into 10 sequential phases. Every phase defines its **Goal**, **Tasks**, and **Exit Criteria**, adhering strictly to zero-cost tools and Render's **512 MB RAM** / **< 5 seconds** warm-latency constraints.

---
1. Go with the fast embed BGE small and ChromaDB.
2. Write and update both of these into the Phase 3 of the implementation MD file.
3. Implement Phase 3.
4. Embed every chunk, store it in ChromaDB along with its metadata, and save the database also inside the data folder, and have a Chroma folder inside it.

## Free Tools, Models & Resource Limits

| Component | Choice | Hard Limit / Constraint |
| :--- | :--- | :--- |
| **Runtime** | Python `3.11` | Free open-source stack only |
| **Embeddings** | `FastEmbed` (`BAAI/bge-small-en-v1.5`, ONNX, MIT) | **No PyTorch**, **no `sentence-transformers`** |
| **Vector Store** | `ChromaDB` (local persistent) | Single-process, scalar metadata only |
| **LLM** | Groq free tier (`GROQ_API_KEY` in `.env`) | Keep prompts compact (`<= 5` picks); respect free RPM/TPM limits |
| **Data Source** | `Data/movie_buddy_starter_3000.xlsx` (`openpyxl`) | Offline ingestion only; no runtime scraping or external APIs |
| **Hosting** | Render free web service | **512 MB RAM ceiling**; **< 5s warm latency**; **20 passing tests** |

---

## Phase 0: Setup

- **Goal**: Establish a reproducible Python 3.11 project workspace configured with free-tier, ONNX-only dependencies and secure secret management.
- **Tasks**:
  - Create the project directory layout (`src/`, `scripts/`, `tests/`, `Data/`, `docs/`), using case-safe file paths compatible with both Windows (development) and Linux (Render deployment).
  - Pin Python `3.11` and create `requirements.txt` with lightweight free dependencies (`fastembed`, `chromadb`, `groq`, `openpyxl`, `python-dotenv`, `fastapi`, `uvicorn`)—explicitly excluding `torch` and `sentence-transformers`.
  - Create `.env.example` documenting `GROQ_API_KEY`, configure local `.env`, and add `.env`, `__pycache__/`, and local temp files to `.gitignore`.
- **Exit Criteria**:
  - Python 3.11 virtual environment installs all dependencies cleanly with zero PyTorch packages.
  - `GROQ_API_KEY` loads via `python-dotenv`, and `git status` confirms `.env` is ignored.

---

## Phase 1: Load and Clean the Data

- **Goal**: Convert `Data/movie_buddy_starter_3000.xlsx` into validated, normalized title and India streaming-availability records ready for indexing and deterministic filtering.
- **Tasks**:
  - Write an offline loader script reading `Titles` (3,000 rows, 39 columns) and `Where to watch` (8,886 rows, 7 columns, `region = IN`).
  - Normalize `certification_in`: trim whitespace, unify variants (`'UA '` and `'U/A'` to `'UA'`), and map all **1,226 empty/null** certificates explicitly to `'Unknown'` (never treated as safe or unsafe).
  - Preserve **285 missing `runtime_min`** values as `null` (never `0`) so duration filters (`"under 2 hours"`) do not falsely include unknown runtimes; keep `seasons`, `episodes`, `binge_hours`, and `status` scoped to `type == "Series"` (523 Series vs. 2,477 Movies).
  - Parse boolean `free_to_watch` (710 `True`, 2,290 `False`) and multi-value text lists (`genres`, `keywords`, `mood`, `themes`, `watch_with`, `content_notes`, `streaming_in`).
  - Aggregate `Where to watch` by `title_id` using `platform_group` (22 clean groups), `access_type` (`Subscription`, `Free`, `Free with ads`, `Rent`, `Buy`), and `as_of` (`2026-11-21`).
- **Exit Criteria**:
  - Offline cleaning script processes all **3,000 unique `title_id`s** and **8,886 watch rows** with zero unhandled nulls.
  - Zero blank `certification_in` values remain (all normalized or `'Unknown'`), missing `runtime_min` stays `null`, and every watch entry retains `platform_group`, `access_type`, and `as_of`.

---

## Phase 2: Chunking

- **Goal**: Build **Entity-Level Atomic Chunks (1 Title = 1 Chunk)** using vibe-enriched `search_text` paired with ChromaDB scalar metadata and a `title_id`-keyed Catalog & Watch Store for deterministic post-filtering and card hydration.
- **Rationale (Grounded in `data/processed/titles_clean.json`)**:
  - Across all 3,000 titles, `search_text` spans **10–184 words** (median **61**, max **1,103 chars**), so every title fits inside `BAAI/bge-small-en-v1.5`'s 512-token limit without splitting.
  - Sparse regional entries (10–20 words) benefit from appending structured vibe/entity tags (`mood`, `themes`, `intensity`, `watch_with`, `original_title`, `director_or_creator`, `top_cast`), while keeping `content_notes` and `Where to watch` out of embedding text to avoid false semantic matches (e.g., `"no violence"`).
- **Tasks**:
  - Implement **1 title = 1 atomic chunk** (`title_id`: `m_*` or `tv_*`), building `chunk_text` from `search_text` plus concise vibe/entity tags (`Mood`, `Themes`, `Intensity`, `Watch with`, `Original title`, `Director/Creator`, `Cast`) and verifying every chunk stays well within 512 tokens.
  - Build ChromaDB scalar metadata per chunk (`title_id`, `type`, `language`, `industry`, `release_year`, `era`, `runtime_min`, `seasons`, `episodes`, `binge_hours`, `status`, `intensity`, `certification_in`, `free_to_watch`, `rating`, `vote_count`, `popularity`), omitting `null` fields so ChromaDB stores strict scalars (`str`, `int`, `float`, `bool`).
  - Save all 3,000 chunks (`data/processed/chunks.json`), the `title_id`-keyed **Catalog & Watch Store** (`data/processed/catalog_store.json` with multi-value filter fields `genres`, `keywords`, `mood`, `themes`, `watch_with`, `content_notes`, `platform_groups`, `access_types`, plus display fields `title`, `original_title`, `hook`, `overview`, `director_or_creator`, `top_cast`, `poster_url`, `tmdb_url`, `imdb_url`, `watch_page_url`, `where_to_watch`), and `data/processed/chunking_summary.json`.
- **Exit Criteria**:
  - Exactly **3,000 atomic chunks** and **3,000 catalog records** are saved in `data/processed/`.
  - Every `chunk_text` is non-empty and fits within `BAAI/bge-small-en-v1.5`'s 512-token window, and every ChromaDB metadata value is strictly a non-null scalar (`str`, `int`, `float`, `bool`).

---

## Phase 3: Embeddings and Vector Database

- **Goal**: Embed all 3,000 atomic chunks offline using **FastEmbed (`BAAI/bge-small-en-v1.5`, ONNX)** on local CPU (zero PyTorch, zero API keys) and persist embeddings, documents, and scalar metadata into a local **ChromaDB** database stored inside `data/chroma`.
- **Selected Stack**:
  - **Embedding Model**: `fastembed.TextEmbedding("BAAI/bge-small-en-v1.5")` (384-dim, ONNX Runtime, MIT license).
  - **Vector Database**: `chromadb.PersistentClient` using cosine distance (`hnsw:space = "cosine"`), collection `movie_buddy_titles`, saved at `data/chroma/`.
- **Tasks**:
  - Initialize `FastEmbed` (`BAAI/bge-small-en-v1.5`) locally on CPU inside an offline indexing module/script (`src/vector_store.py`, `scripts/run_phase3_index.py`).
  - Batch-embed all 3,000 `chunk_text` strings from `data/processed/chunks.json` and upsert `ids` (`title_id`), `embeddings`, `documents`, and `scalar_metadata` into persistent `ChromaDB` at `data/chroma/`.
  - Verify cold reload of `data/chroma/` from a fresh `PersistentClient`, inspect sample stored records/metadata, measure index disk size, and benchmark a sample filtered similarity query.
- **Exit Criteria**:
  - Persistent `ChromaDB` database exists under `data/chroma/` and collection `movie_buddy_titles` contains **3,000 vectors** (384-dim) with matching `title_id`s and scalar metadata.
  - A fresh Python process loads `data/chroma/` and executes a sample similarity query in under 200 ms without re-embedding and without importing `torch` or `sentence-transformers`.

---

## Phase 4: Retrieval

- **Goal**: Build a **no-LLM**, two-stage hybrid retriever over Phase 3's `movie_buddy_titles` ChromaDB collection (`data/chroma`) and `catalog_store.json`, supporting metadata filters (facts, `free_to_watch`, `runtime_min`), semantic vibe/`"more like <title>"` matching, and explicit zero-match filter relaxation.
- **Tasks**:
  - Implement a deterministic query parser (`src/retriever.py`) using regex/keyword rules (no LLM) to extract: `type`, `language`/`industry` (including `OR` lists), `era`/`release_year`, `free_to_watch`, `runtime_min` (`<= N`), `intensity`, `platform_group`, `watch_with`, `content_notes` exclusions, `kids_safe` (`certification_in != 'Unknown'`), and `"more like <title>"` targets.
  - **Stage 1 (ChromaDB `where` Pre-Filter + Vector Search)**: Build a scalar `where` clause for ChromaDB, embed the vibe text with `FastEmbed` (`BAAI/bge-small-en-v1.5`)—or fetch the seed title's stored vector for `"more like <title>"`—and retrieve top-`K` (`K = 50`) candidates.
  - **Stage 2 (Exact Post-Filtering & Re-Ranking)**: Hydrate candidates from `catalog_store.json`, enforce multi-value filters (`platform_groups`, `watch_with`, `content_notes` exclusions, strict `Unknown` cert exclusion when kids-safe), score by blended cosine similarity + `rating`, and cap at **up to 5 picks**.
  - **Zero-Match Relaxation**: When 0 candidates pass, explicitly state that nothing in the dataset matches and test dropping one active filter at a time to suggest which filter(s) to relax.
- **Exit Criteria**:
  - Retriever returns `<= 5` dataset-grounded picks with similarity/blended scores satisfying every active filter.
  - `"More like <title>"` handles in-dataset and out-of-dataset titles accurately, and zero-match queries return explicit no-match + relaxation suggestions without any LLM calls.

---

## Phase 5: Generation with Groq

- **Goal**: Generate concise, spoiler-free `"why it matches"` explanations using Groq's free-tier remote API (`openai/gpt-oss-20b`, `temperature=0.2`, `max_tokens=500`) with zero local GPU/RAM footprint, while rendering all factual fields deterministically from the catalog.
- **Tasks**:
  - Store model and session settings in `.env` / `.env.example` (`GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-20b`, `GROQ_TEMPERATURE=0.2`, `GROQ_MAX_TOKENS=500`, `GROQ_TIMEOUT_SECONDS=15`, `TOP_K_RESULTS=5`, `SESSION_MAX_TURNS=5`).
  - Build `src/generator.py` with the strict Movie Buddy system prompt enforcing dataset-only recommendations, zero-match honesty, spoiler-free `hook`/`overview` summaries, anti-piracy, scope limits, and `Unknown` certificate safety.
  - Pass **only** the `<= 5` retrieved candidate records (`title_id`, `title`, `hook`, `overview`, `where_to_watch`) to Groq (`openai/gpt-oss-20b`, `temperature=0.2`, `max_tokens=500`) to generate `"why it matches"` lines, with graceful fallback if `GROQ_API_KEY` is missing or rate-limited.
  - Hydrate all factual metadata (`title`, `type`, `release_year`, `language`, `runtime_min`/`seasons`, `rating`, `hook`, `platform_group`, `access_type`, `as_of`, `tmdb_url`) deterministically from the retrieved catalog records.
- **Exit Criteria**:
  - End-to-end query returns up to 5 picks with every required output field populated accurately from the dataset, and zero-match queries explicitly state nothing matches without inventing titles.
  - Remote Groq inference uses zero local RAM and keeps warm end-to-end latency within the **< 5 seconds** budget.

---

## Phase 6: Guardrails

- **Goal**: Enforce strict dataset-only grounding, anti-piracy, spoiler-free descriptions, prompt-injection defense, domain scoping, and certificate/freshness safety using **plain Python rules** and the **system prompt** (zero extra libraries, zero paid services).
- **Tasks**:
  - Implement **pre-retrieval input guardrails** (`src/guardrails.py: check_input_guardrails`) using plain regex/keyword rules:
    - **Prompt injection & secret extraction**: block attempts to override rules or reveal system prompts/`GROQ_API_KEY`.
    - **Anti-piracy**: refuse torrents, unofficial streams, Telegram links, or free downloads of paid titles, and direct users to legal Indian platforms.
    - **Spoiler probes**: refuse requests asking for endings, twists, or who dies.
    - **Domain scope**: politely decline clearly non-movie/series requests.
  - Enforce **system-prompt guardrails** in `src/generator.py` (`SYSTEM_PROMPT`) restricting summaries strictly to `hook` + `overview` and treating `certification_in == 'Unknown'` as unknown (never safe or unsafe).
  - Implement **post-LLM output guardrails** (`src/guardrails.py: validate_output_guardrails`) verifying every returned `title_id`, `title`, `release_year`, `rating`, `tmdb_url`, and `where_to_watch` (`platform_group`, `access_type`, `as_of`) matches the retrieved dataset records verbatim.
- **Exit Criteria**:
  - 100% pass rate on adversarial checks (prompt injection, secret extraction, piracy, off-topic, spoiler probes, and post-LLM hallucination filtering) using plain Python with zero extra dependencies.

---

## Phase 7: UI

- **Goal**: Connect `ui/index.html` end-to-end to Movie Buddy's Phase 4–6 pipeline via a lightweight **FastAPI + Uvicorn** single-process server (`src/app.py`) ready for Render's 512 MB RAM free tier, preserving the existing UI design.
- **Tasks**:
  - Build `src/app.py` with singleton startup initialization of `MovieBuddyRetriever` and `MovieBuddyGenerator` (`GROQ_API_KEY` from `.env`).
  - Expose `GET /` (serving `ui/index.html`), `GET /health`, and `POST /api/recommend` running `check_input_guardrails` -> `MovieBuddyRetriever.search` -> `MovieBuddyGenerator.generate` -> `validate_output_guardrails` in async-safe threadpool calls.
  - Wire `ui/index.html` (`<script>` only, keeping the existing design intact) so submitting the search box or clicking any of the 4 example prompt chips calls `POST /api/recommend`, renders grounded movie/series cards (`where_to_watch`, `as_of`, `tmdb_url`), and displays no-match / guardrail messages cleanly.
- **Exit Criteria**:
  - `GET /`, `GET /health`, and `POST /api/recommend` work end-to-end in a browser and via `TestClient`, displaying grounded picks, no-match relaxation, guardrail refusals, and the required TMDB/JustWatch footer.
  - Single-worker FastAPI server runs cleanly within Render's **512 MB RAM** limit.

---

## Phase 8: Testing

- **Goal**: Verify retrieval quality, filter accuracy, guardrails, memory headroom, and warm response latency against a 20-question evaluation suite.
- **Tasks**:
  - Create an automated **20-question test suite** covering:
    - Vibe + multi-filter queries (e.g., `"Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"`).
    - Indian & international languages (`Kannada`, `Hindi`, `Tamil`, `Telugu`, `Malayalam`, `English`, `Korean`, `Japanese`, etc.).
    - Series queries (`seasons`, `binge_hours`), `era`/`release_year`, `platform_group`, `watch_with`, `intensity`, and `content_notes` exclusions.
    - `"More like <title>"` (both inside and outside the 3,000-title dataset).
    - Zero-match filter relaxation.
    - All guardrails (out-of-dataset refusal, anti-piracy, spoiler-free, prompt injection, off-topic refusal, `Unknown` certificate safety).
  - Run automated latency benchmarks confirming warm responses arrive in **< 5 seconds** and verify peak process memory stays below **512 MB RAM**.
- **Exit Criteria**:
  - **20/20 test questions pass** with zero hallucinated titles, platforms, ratings, or years.
  - Warm response latency measures **< 5 seconds**, and peak RSS memory fits cleanly under **512 MB**.

---

## Phase 9: Deploy on Render

- **Goal**: Deploy Movie Buddy to a public Render free web service meeting all uptime, memory, latency, and security requirements.
- **Tasks**:
  - Add Render deployment configuration (`render.yaml` / start command binding `0.0.0.0:$PORT` with a **single Uvicorn worker** so `FastEmbed` and `ChromaDB` are not duplicated in memory).
  - Ensure the pre-built persistent `ChromaDB` directory and Catalog & Watch Store are available in the deployed service (so the 512 MB runtime never runs Excel ingestion or bulk embedding).
  - Configure `GROQ_API_KEY` securely in Render Environment Variables (never committed to git) and deploy on Render's free web service tier.
  - Execute post-deploy smoke tests on the live public URL (including warm-latency checks, sample filter/vibe queries, guardrails, and footer verification).
- **Exit Criteria**:
  - Application is live on a **public Render URL** with no OOM errors (`<= 512 MB RAM`).
  - **20 test questions pass**, warm responses arrive in **< 5 seconds**, and the required TMDB/JustWatch footer renders on the live site.
