# System Architecture: Movie Buddy

**Vibe-based Movie and Series Finder for India (RAG Chatbot)**

Derived from [problemStatement.md](file:///c:/Users/LENOVO/OneDrive/Documents/Movie%20Buddy/docs/problemStatement.md), this architecture strictly separates **Offline Ingestion** (data cleaning, indexing, and embedding generation) from **Online Retrieval & Generation** (guardrails, hybrid search, Groq synthesis, and UI rendering). This split keeps runtime memory comfortably inside Render's **512 MB RAM** free-tier ceiling and delivers warm responses in **under 5 seconds** using **free tools only**.

---

## 1. High-Level System Overview

```mermaid
flowchart LR
    subgraph offline["Offline Ingestion - Build and Index Time"]
        XLSX["Excel Source<br/>movie_buddy_starter_3000.xlsx<br/>(3,000 Titles, 8,886 Watch Rows)"] -->|"Clean & Join"| CLEAN["Cleaned Records<br/>& Catalog Store"]
        CLEAN -->|"Embed search_text<br/>FastEmbed ONNX"| VDB["Persistent ChromaDB<br/>& Metadata Lookup"]
    end

    subgraph online["Online Retrieval - Request Time on Render"]
        UI["Chat UI<br/>(Welcome, 4 Prompts, Cards, Footer)"] -->|"User Query"| GUARD["Input Guardrails<br/>(Scope, Piracy, Injection)"]
        GUARD -->|"Allowed"| RET["Hybrid Retriever<br/>(Filters + FastEmbed + ChromaDB)"]
        RET -->|"Up to 5 Grounded Picks"| LLM["Groq Free Tier LLM<br/>(Match Reason & Formatting)"]
        LLM -->|"Verify & Render Cards"| UI
    end

    VDB -.->|"Loaded at Startup"| RET
    CLEAN -.->|"Card Hydration"| RET
```

### Architectural Principles
- **Zero Runtime Spreadsheet/PyTorch Overhead**: Excel parsing and bulk embedding of all 3,000 titles happen offline; the live web service loads only pre-built `ChromaDB` vectors, a compact catalog store, and a single ONNX `FastEmbed` model (`BAAI/bge-small-en-v1.5`).
- **Strict Grounding Boundary**: The LLM never chooses titles from parametric memory. It receives only retrieved dataset records (with `hook`, `overview`, `where_to_watch`, `as_of`, and `tmdb_url`) and formats/explains them.
- **Deterministic Filtering + Semantic Vibe**: Hard user constraints (language, type, runtime, `platform_group`, `free_to_watch`, `certification_in`, `content_notes` exclusions) are enforced deterministically over dataset fields rather than left to vector similarity alone.

---

## 2. Offline Ingestion Pipeline (Phases 1–3)

Offline ingestion runs ahead of deployment (locally or during a build/prepare step) to transform `Data/movie_buddy_starter_3000.xlsx` into an indexed vector store and a fast lookup catalog.

```mermaid
flowchart TD
    SRC["Source Workbook<br/>Data/movie_buddy_starter_3000.xlsx"] -->|"Read Sheets"| T["Titles Sheet<br/>(3,000 Rows, 39 Cols)"]
    SRC -->|"Read Sheets"| W["Where to watch Sheet<br/>(8,886 Rows, 7 Cols, IN)"]

    T -->|"Normalize Certs & Nulls<br/>Empty to Unknown<br/>Trim UA and U/A"| TC["Cleaned Titles Table<br/>(2,477 Movies, 523 Series)"]
    W -->|"Group by title_id<br/>Use platform_group"| WC["India Watch Map<br/>(22 platform_group Values<br/>as_of = 2026-11-21)"]

    TC -->|"Join on title_id"| MERGE["Unified Title Documents<br/>(1 Atomic Doc per Title)"]
    WC -->|"Join on title_id"| MERGE

    MERGE -->|"Extract search_text"| EMB["FastEmbed ONNX<br/>BAAI/bge-small-en-v1.5<br/>(384-dim Vectors, No PyTorch)"]
    EMB -->|"Store Vectors +<br/>Scalar Filter Fields"| CHROMA["Persistent ChromaDB<br/>(Local Vector Index)"]
    MERGE -->|"Export Compact JSON/SQLite<br/>Full Card & Multi-Value Fields"| STORE["Catalog & Watch Store<br/>(Keyed by title_id)"]
```

### 2.1 Phase 1: Load and Clean Data
- **Case-Safe Pathing**: Load `Data/movie_buddy_starter_3000.xlsx` with path resolution compatible with both Windows (case-insensitive) and Linux/Render (case-sensitive).
- **Certification Normalization (`certification_in`)**:
  - Trim whitespace and standardize minor format variants (e.g., `'UA '` and `'U/A'` -> `'UA'`, keeping `'U'`, `'UA'`, `'A'`, `'U/A 7+'`, `'U/A 13+'`, `'U/A 16+'`).
  - Map all **1,226 empty/null** certificates explicitly to `'Unknown'`. Never infer `'Unknown'` as safe or unsafe.
- **Missing Value Handling**:
  - Preserve **285 missing `runtime_min`** values as `null` rather than `0`, so queries like *"under 2 hours"* do not falsely match titles with unknown runtimes.
  - Keep `seasons`, `episodes`, and `binge_hours` scoped to `type == "Series"`.
- **Availability Aggregation (`Where to watch`)**:
  - Group all 8,886 rows by `title_id` (`region == "IN"`).
  - Always use `platform_group` (22 clean groups) instead of raw `platform`.
  - Retain `access_type` (`Subscription`, `Free`, `Free with ads`, `Rent`, `Buy`) and `as_of` (`2026-11-21`) per availability entry.

### 2.2 Phase 2: Document Structuring (Chunking Strategy)
- **One Title = One Document**: Each `title_id` (`m_*` or `tv_*`) represents a concise, self-contained catalog entry, so splitting titles into sub-chunks would fragment context and degrade `"more like <title>"` matching.
- **Embedding Input**: Use the pre-built `search_text` column directly (contains title, year, language, genres, keywords, `hook`, and `overview`).
- **Dual Storage Split**:
  - **ChromaDB Metadata (Scalar Fields)**: Store scalar filter fields supported natively by ChromaDB (`title_id`, `type`, `language`, `industry`, `release_year`, `era`, `runtime_min`, `seasons`, `intensity`, `certification_in`, `free_to_watch`, `rating`, `vote_count`, `popularity`).
  - **Catalog & Watch Store (JSON/SQLite keyed by `title_id`)**: Store multi-value filter fields (`genres`, `keywords`, `mood`, `themes`, `watch_with`, `content_notes`, `platform_groups`, `access_types`) plus full UI display fields (`title`, `original_title`, `hook`, `overview`, `director_or_creator`, `top_cast`, `poster_url`, `tmdb_url`, `imdb_url`, `watch_page_url`, and the full `where_to_watch` array with `as_of`).

### 2.3 Phase 3: Embeddings & Vector Database
- **Embedding Model**: `FastEmbed` running `BAAI/bge-small-en-v1.5` (ONNX runtime, MIT license). Avoids PyTorch and `sentence-transformers` completely.
- **Vector Store**: Local persistent `ChromaDB` directory committed or built cleanly during deploy so online startup takes minimal time and memory.

---

## 3. Online Retrieval, Guardrails & Generation Pipeline (Phases 4–7)

Online retrieval processes each user message in a bounded, deterministic-first pipeline before invoking Groq for natural-language match explanations.

```mermaid
flowchart TD
    USER_MSG["User Message<br/>(Natural Language Query)"] --> G1{"Pre-Retrieval Guardrails<br/>Prompt Injection?<br/>Off-Topic? Piracy?"}

    G1 -->|"Prompt Injection"| R_INJ["Ignore Override Attempt<br/>Stay Within Rules"]
    G1 -->|"Non-Movie/Series Topic"| R_SCOPE["Polite Scope Refusal<br/>(Movies & Series Only)"]
    G1 -->|"Piracy Request"| R_PIR["Refuse Piracy Links<br/>Offer Legal India Platforms"]

    G1 -->|"Valid Movie/Series Request"| QP["Query Parser (Groq / Rules)<br/>Extract Filters + Vibe +<br/>More Like Title Target"]

    QP -->|"Is More Like Title?"| ML{"Title Exists in<br/>3,000-Title Catalog?"}
    ML -->|"No"| NOMATCH["Report Not in Dataset<br/>Suggest Alternatives / Relax"]
    ML -->|"Yes"| SRCVEC["Fetch Target Title Embedding<br/>& Exclude Source Title"]
    QP -->|"Vibe / Constraint Query"| QVEC["Embed Vibe Text<br/>FastEmbed ONNX"]

    SRCVEC --> SEARCH["Hybrid Search<br/>ChromaDB Top-K Candidates<br/>+ Scalar Metadata Filter"]
    QVEC --> SEARCH

    SEARCH --> POSTF["Exact Post-Filtering<br/>platform_group, free_to_watch,<br/>content_notes Exclusions,<br/>Cert Safety (Unknown is not Safe)"]

    POSTF -->|"0 Matches"| RELAX["Compute Filter Relaxation<br/>Show Nearest Relaxed Hint"]
    POSTF -->|"1+ Matches"| RANK["Re-Rank & Cap at Up to 5<br/>(Similarity + Rating / Popularity)"]

    RANK --> GEN["Groq Free Tier LLM<br/>Generate Why It Matches<br/>Using ONLY hook + overview"]
    GEN --> VERIFY["Post-Generation Guardrail<br/>Verify title_id, Year, Rating,<br/>Platforms, as_of, TMDB URL"]
    VERIFY --> OUT["Render Result Cards<br/>+ TMDB/JustWatch Footer"]
```

### 3.1 Phase 6 (Part A): Input Guardrails
1. **Prompt-Injection Defense**: Strip or ignore instructions attempting to alter system rules, reveal hidden instructions, or recommend external titles.
2. **Domain Scope Gate**: Reject non-movie/series requests (coding, general trivia, etc.) with a concise refusal.
3. **Anti-Piracy Gate**: Reject requests for downloads, torrents, Telegram links, or free streams of paid titles; pivot to legal Indian `Where to watch` options when a dataset title is named.

### 3.2 Phase 4: Query Understanding & Hybrid Retrieval
- **Structured Filter Extraction**: Parse natural-language constraints into canonical schema values:
  - `language` / `industry` (e.g., `"Kannada"` -> `Kannada` / `Sandalwood`)
  - `type` (`Movie` or `Series`)
  - `era` / `release_year`
  - `runtime_min` / `length_bucket` / `seasons` / `binge_hours` (e.g., `"under 2 hours"` -> `runtime_min <= 120` and `runtime_min IS NOT NULL`)
  - `platform_group` (mapped to the 22 canonical groups) and `free_to_watch` (`TRUE` or `access_type` in `Free`, `Free with ads`)
  - `certification_in` (if user asks for kids/family-safe, do **not** pass `'Unknown'` certs)
  - `intensity` (`Light`, `Medium`, `Heavy`), `watch_with` (`Alone`, `Friends`, `Family`, `Date`), and `content_notes` exclusions (e.g., `"no gore or violence"`)
- **Retrieval Execution**:
  - **Standard Vibe Query**: Embed the vibe/theme/mood phrase with `FastEmbed` (`BAAI/bge-small-en-v1.5`), query `ChromaDB` for top-`K` candidates (e.g., `K = 40–60`), then run exact post-filtering against the in-memory `Catalog & Watch Store` for multi-value fields (`platform_groups`, `content_notes`, `watch_with`).
  - **`"More Like <Title>"` Query**: Fuzzy-match `<Title>` against the 3,000-title catalog. If found, retrieve candidates closest to that title's vector/metadata while applying any extra user filters and excluding the seed title itself. If not found in the 3,000 titles, state clearly that `<Title>` is not in the dataset.
- **Re-Ranking & Capping**: Rank passing candidates by semantic similarity blended with `rating` / `vote_count` (or `popularity` for hidden-gem queries) and return **at most 5 picks**.
- **Zero-Match Filter Relaxation**: If 0 titles pass all filters, test dropping one active constraint at a time (e.g., `free_to_watch`, `runtime_min`, `platform_group`, `era`) to tell the user exactly which filter to relax.

### 3.3 Phase 5 & Phase 6 (Part B): Grounded Generation & Output Verification
- **Strict Grounded Prompting (Groq Free Tier)**:
  - Provide Groq **only** the verified metadata, `hook`, `overview`, and `where_to_watch` records for the selected `<= 5` picks.
  - Instruct Groq to write only a brief, spoiler-free **"why it matches"** line per title using strictly `hook` and `overview`.
- **Deterministic Card Rendering**:
  - Render factual fields (`title`, `type`, `release_year`, `language`, `runtime_min`/`seasons`, `rating`, `hook`, `platform_group`, `access_type`, `as_of`, `tmdb_url`) **directly from the Catalog & Watch Store** rather than trusting LLM re-typing. This guarantees zero hallucinated ratings, years, platforms, or URLs.

---

## 4. UI & Deployment Architecture (Phases 7–9)

```mermaid
flowchart LR
    USER["User Browser<br/>(College Student / Viewer)"]

    subgraph render["Render Free Web Service - Python 3.11, Max 512 MB RAM"]
        UI["Web UI<br/>Welcome + 4 Prompts +<br/>Chat + Cards + Footer"] --> PIPE["RAG Pipeline<br/>Guardrails + Retriever"]
        PIPE --> FE["Cached FastEmbed<br/>ONNX Session"]
        PIPE --> DB["Persistent ChromaDB<br/>+ In-Memory 3,000-Title Map"]
    end

    USER -->|"HTTPS"| UI
    PIPE -->|"HTTPS + GROQ_API_KEY (.env)"| GROQ["Groq Free Tier API<br/>(LLM Inference)"]
```

### 4.1 Memory & Latency Budget (Render 512 MB RAM, < 5s Warm)
- **Process Startup (Loaded Once as Singletons)**:
  - Persistent `ChromaDB` client + 3,000-title `Catalog & Watch Store` (~tens of MBs in memory).
  - Single `FastEmbed` ONNX session for `BAAI/bge-small-en-v1.5` (lightweight footprint without PyTorch).
- **Per-Request Path (< 5s Target)**:
  1. Pre-retrieval guardrails (~1–5 ms local rules, or fast classifier).
  2. Query embedding + `ChromaDB` query + exact in-memory post-filter (~50–150 ms).
  3. Groq free-tier API call(s) for filter parsing and concise `"why it matches"` generation (~0.5–2.5 s).
  4. Deterministic card assembly & UI render (~10 ms).
- **Security & Attribution**:
  - `GROQ_API_KEY` loaded from `.env` locally and Render Environment Variables in production (never committed to git).
  - Persistent UI footer displayed on every page:
    `This product uses the TMDB API but is not endorsed or certified by TMDB. Streaming availability by JustWatch.`
