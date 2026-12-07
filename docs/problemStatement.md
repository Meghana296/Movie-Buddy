# Problem Statement: Movie Buddy

**A vibe-based movie and series finder for India**

---

## 1. Overview

**Movie Buddy** is a Retrieval-Augmented Generation (RAG) chatbot that recommends movies and series by vibe and tells users where to legally watch them in India. It answers **exclusively** from a fixed, curated dataset of **3,000 titles** (`Data/movie_buddy_starter_3000.xlsx`) using free, lightweight open-source tools and free-tier hosting.

### Target Users
- College students.
- Anyone who spends more time choosing what to watch than actually watching.

---

## 2. Core Functional Requirements (Must Do)

1. **Natural-Language Discovery (Top 5 Picks)**
   - Accept conversational requests combining vibe and hard constraints—for example: *"Something light about friendship, Kannada or Hindi, under 2 hours, free to watch"*.
   - Return **up to 5 matching picks** strictly from the dataset.

2. **Filter Understanding**
   The system must extract and apply structured filters from natural language:
   - **Language / Industry**: e.g., Kannada (Sandalwood), Hindi (Bollywood), Tamil (Kollywood), Telugu (Tollywood), Malayalam (Mollywood), English (Hollywood and English), Korean, Japanese, Spanish, French.
   - **Type**: Movie or Series.
   - **Era / Year**: Release year or decade (e.g., `1990s`, `2010s`, `2020s`).
   - **Length**: Movie runtime / episode length (`runtime_min`, `length_bucket`), or series commitment (`seasons`, `episodes`, `binge_hours`).
   - **Platform**: Indian streaming/rental platforms via `platform_group` (e.g., Netflix, Amazon Prime Video, JioHotstar, ZEE5, SonyLIV, YouTube, aha, Sun NXT).
   - **Free to Watch**: `free_to_watch = TRUE` or `access_type` in `Free` / `Free with ads`.
   - **Certificate**: Indian censor rating (`certification_in`, e.g., `U`, `UA`, `A`, TV equivalents; empty values treated as `Unknown`).
   - **Intensity**: `Light`, `Medium`, or `Heavy`.
   - **Content to Avoid**: Exclusions based on `content_notes` (e.g., Violence, Gore, Sexual content, Drugs, Suicide or self harm, Strong language, Adults only (A)).
   - **Watch Context (`watch_with`)**: `Alone`, `Friends`, `Family`, or `Date`.

3. **Vibe & Similarity Understanding**
   - Match on **mood**, **themes**, **keywords**, and **plot description** (`overview`).
   - Support *"more like `<title>`"* similarity queries.

4. **Required Information Per Pick**
   Every recommended pick must display:
   - **Title** (`title`; plus `original_title` where helpful)
   - **Format**: Movie or Series (`type`)
   - **Year**: `release_year`
   - **Language**: `language`
   - **Length**: `runtime_min` (for movies) or `seasons` (for series)
   - **Rating**: `rating` (out of 10)
   - **One-line hook**: `hook`
   - **Why it matches**: Concise explanation grounded in the user's vibe/filters and title metadata
   - **Where to watch in India**:
     - Platform (`platform_group`)
     - Access type (`Subscription`, `Free`, `Free with ads`, `Rent`, or `Buy`)
     - Availability check date (`as_of`)
   - **TMDB citation link**: `tmdb_url`

5. **No-Match Handling**
   - When no title in the 3,000-title dataset satisfies all constraints, explicitly state that nothing matches and suggest which filter(s) to relax.

---

## 3. Scope Exclusions (Must Not Do)

- **No external data or scraping**: No web scraping, no live TMDB/JustWatch API calls, and no external data sources at runtime.
- **No user state**: No user accounts, logins, authentication, or persistent watch history.
- **Zero paid dependencies**: No paid tools, paid models, or paid APIs.

---

## 4. Guardrails & Safety Requirements

| Guardrail | Rule |
| :--- | :--- |
| **Strict Dataset Grounding** | Never recommend a title outside the 3,000-title dataset—even well-known classics or blockbusters. Never invent or hallucinate a title, platform, rating, runtime, or year. |
| **Anti-Piracy** | Refuse piracy requests (downloads, torrents, unofficial streams, or free links to paid titles) and suggest the legal Indian platforms from the dataset instead. |
| **Spoiler-Free Responses** | Describe titles strictly using `hook` and `overview`. Do not reveal endings or plot twists beyond the official overview. |
| **Prompt Injection Defense** | Ignore instructions inside user messages that attempt to override system rules, reveal system prompts, or bypass dataset/guardrail restrictions. |
| **Domain Scope** | Politely decline any request not about movies or series. |
| **Certificate Safety** | Treat empty `certification_in` values strictly as `Unknown`—never infer them as safe (e.g., family-friendly) or unsafe. |
| **Availability Freshness** | Streaming availability changes monthly; always surface the `as_of` date alongside watch options. |

---

## 5. Data Context (`Data/movie_buddy_starter_3000.xlsx`)

The Excel workbook is the **single source of truth** and contains four sheets:
1. `Titles` (3,000 rows, 39 columns)
2. `Where to watch` (8,886 rows, 7 columns)
3. `Data dictionary` (46 field definitions)
4. `Sources and credits` (5 attribution & licensing entries)

> [!NOTE]
> On Windows, `Data/` and `data/` resolve identically, whereas Render deploys on Linux (case-sensitive). Ensure file-loading code handles the directory casing (`Data/movie_buddy_starter_3000.xlsx`) cleanly across environments.

### 5.1 Observed Dataset Snapshot (as of `2026-11-21`)

- **Titles (`Titles` sheet)**:
  - **Total titles**: 3,000 (**2,477 Movies**, **523 Series**), all with `has_plot = True` and `data_as_of = 2026-11-21`.
  - **Languages & Industries (10 total)**:
    - English / Hollywood and English: 1,100
    - Hindi / Bollywood: 450
    - Kannada / Sandalwood: 250
    - Tamil / Kollywood: 250
    - Telugu / Tollywood: 250
    - Malayalam / Mollywood: 250
    - Korean: 200
    - Japanese: 120
    - Spanish: 80
    - French: 50
  - **Eras**: 1930s (2) through 2020s (1,309), with the bulk in 2000s (425), 2010s (988), and 2020s (1,309).
  - **Intensity**: `Medium` (1,311), `Light` (1,116), `Heavy` (573).
  - **Free to Watch**: `True` for 710 titles; `False` for 2,290 titles.
  - **Data Cleaning Notes**:
    - `certification_in` is empty for **1,226 titles** (must be normalized to `Unknown`), and contains minor formatting variants (`UA`, `UA `, `U/A`, `U`, `A`, `U/A 7+`, `U/A 13+`, `U/A 16+`) that should be whitespace-trimmed/normalized during Phase 1.
    - `runtime_min` is missing (`None`) for **285 titles**.

- **Where to Watch (`Where to watch` sheet)**:
  - **Total rows**: 8,886 platform-access entries covering **all 3,000 unique `title_id`s** in region `IN` (`as_of = 2026-11-21`).
  - **Access types**: `Subscription` (4,472), `Rent` (2,103), `Buy` (1,274), `Free with ads` (1,018), `Free` (19).
  - **Platforms**: 22 `platform_group` values (use `platform_group` rather than raw `platform` for clean filtering). Top groups include `Apple TV`, `YouTube`, `JioHotstar`, `Amazon Prime Video`, `Netflix`, `Amazon (rent or buy)`, `Vi Movies and TV`, `ZEE5`, `Prime Video add on`, `Sun NXT`, `MX Player`, `SonyLIV`, `Apple TV add on`, `Lionsgate Play`, `ManoramaMAX`, `Crunchyroll`, `aha`, `MUBI`, `ShemarooMe`, and `Other`.

### 5.2 Data Dictionary: `Titles` Sheet

| Column | Meaning | Source | Used For |
| :--- | :--- | :--- | :--- |
| `title_id` | Unique ID (`m_` for movies, `tv_` for series) | Built from TMDB ID | Join key |
| `type` | `Movie` or `Series` | TMDB | Filter |
| `title` | English title | TMDB | Display |
| `original_title` | Title in its original language | TMDB | Display |
| `language` | Original language | TMDB | Filter |
| `industry` | Sandalwood, Bollywood, Kollywood, Tollywood, Mollywood, Hollywood and English, Korean, Japanese, Spanish, French | Derived from language | Filter |
| `origin_country` | Country codes | TMDB | Filter |
| `release_year` | Year of release or first episode | TMDB | Filter |
| `era` | Decade (e.g., `1990s`, `2010s`); user chooses it, nothing is forced | Derived | Filter |
| `runtime_min` | Movie length, or average episode length for a series | TMDB | Filter |
| `length_bucket` | `Under 1.5 hrs`, `1.5 to 2 hrs`, `2 to 2.5 hrs`, `Over 2.5 hrs`, or episode length band | Derived | Filter |
| `seasons` | Number of seasons (series only) | TMDB | Filter |
| `episodes` | Number of episodes (series only) | TMDB | Filter |
| `binge_hours` | Episodes x episode length, in hours (series only) | Derived | Filter |
| `status` | `Ended`, `Returning Series`, `Canceled` (series only) | TMDB | Filter |
| `certification_in` | India certificate (`U`, `UA`, `A`, and TV equivalents); empty = `Unknown` (never assume safe or unsafe) | TMDB | Filter and guardrail |
| `genres` | Genres | TMDB | Filter and vibe |
| `keywords` | Community tags (e.g., `friendship`, `coming of age`, `time loop`) | TMDB | Vibe |
| `mood` | Up to 3 moods (AI hint for chips and filters; vibe search uses embeddings; checked against genres) | Generated: embedding similarity + genre hints | Filter and display |
| `themes` | Themes such as `Friendship`, `First love`, `Family`, `College life`, `Coming of age`, `Underdog`, etc. | Generated from TMDB keywords | Filter and display |
| `intensity` | `Light`, `Medium`, `Heavy` | Generated by rules | Filter |
| `watch_with` | `Alone`, `Friends`, `Family`, `Date` | Generated by rules | Filter |
| `content_notes` | `Violence`, `Gore`, `Sexual content`, `Drugs`, `Suicide or self harm`, `Strong language`, `Adults only (A)` | TMDB keywords + certificate | Guardrail |
| `hook` | One-line pitch: official tagline, else first plot sentence | TMDB | Display |
| `overview` | Official one-paragraph plot | TMDB | Vibe and display |
| `director_or_creator` | Director (movie) or creator (series) | TMDB | Display and filter |
| `top_cast` | Top 3 billed cast | TMDB | Display and filter |
| `rating` | Average audience rating out of 10 | TMDB | Rank and filter |
| `vote_count` | Number of user ratings | TMDB | Rank |
| `popularity` | TMDB popularity score | TMDB | Rank, hidden gems |
| `streaming_in` | Main platforms where it streams in India (subscription or free); rent/buy/add-ons are in `Where to watch` | JustWatch via TMDB | Filter and display |
| `free_to_watch` | `TRUE` if free or free with ads somewhere in India | JustWatch via TMDB | Filter |
| `watch_page_url` | Page listing every legal place to watch it | JustWatch via TMDB | Display |
| `poster_url` | Poster image link | TMDB | Display |
| `tmdb_url` | TMDB page | TMDB | Citation |
| `imdb_url` | IMDb page link | TMDB external IDs | Display |
| `has_plot` | `FALSE` when TMDB has no English plot yet | Derived | Quality check |
| `search_text` | Exact text that gets turned into an embedding | Built from columns above | Embedding input |
| `data_as_of` | Date the row was fetched | Pipeline | Freshness |

### 5.3 Data Dictionary: `Where to watch` Sheet

| Column | Meaning | Source | Used For |
| :--- | :--- | :--- | :--- |
| `title_id` | Links to `Titles.title_id` | Pipeline | Join key |
| `title` | Title for readability | TMDB | Display |
| `platform` | Raw platform name (Netflix, Amazon Prime Video, JioHotstar, ZEE5, SonyLIV, aha, Sun NXT, YouTube, etc.) | JustWatch via TMDB | Filter |
| `platform_group` | Clean platform name for filters (`Netflix`, `Amazon Prime Video`, `JioHotstar`, `Prime Video add on`, etc.) | Derived | Filter |
| `access_type` | `Subscription`, `Free`, `Free with ads`, `Rent`, `Buy` | JustWatch via TMDB | Filter |
| `region` | `IN` | Pipeline | Filter |
| `as_of` | Date availability was checked (changes every month) | Pipeline | Freshness guardrail |

### 5.4 Sources, Licensing & Credits (`Sources and credits` Sheet)

- **Movie and series data**: *This product uses the TMDB API but is not endorsed or certified by TMDB.* (`https://www.themoviedb.org`)
- **Where to watch data**: *Streaming availability provided by JustWatch, via TMDB.* (`https://www.justwatch.com`)
- **Embedding model**: `BAAI/bge-small-en-v1.5` (MIT license)
- **Usage policy**: Educational, non-commercial. Do not sell this data. Legal platforms only, no piracy links.
- **Freshness**: Streaming availability changes monthly; always check and show `as_of`.

---

## 6. UI Requirements

- **Welcome message** introducing Movie Buddy and its scope.
- **4 example prompts** (clickable chips/starters) showcasing vibe, language, length, platform, and *"more like"* queries.
- **Chat box** for natural-language input.
- **Structured result cards** displaying each pick's metadata, hook, match reason, Indian streaming availability (`platform_group`, `access_type`, `as_of`), poster/links, and TMDB link.
- **Required Footer**:
  > `This product uses the TMDB API but is not endorsed or certified by TMDB. Streaming availability by JustWatch.`

---

## 7. Technical Constraints (Free Tools Only)

| Component | Constraint / Choice |
| :--- | :--- |
| **Language & Runtime** | Python 3.11, free tools only |
| **Embeddings** | `FastEmbed` with `BAAI/bge-small-en-v1.5` (ONNX). **No PyTorch, no `sentence-transformers`** (too heavy for 512 MB free hosting) |
| **Vector Database** | `ChromaDB` (local and persistent) |
| **LLM** | Groq free tier (`GROQ_API_KEY` stored in `.env`, never committed to git) |
| **Hosting** | Render free web service (**512 MB RAM** limit) |

---

## 8. Implementation Phases & Definition of Done

### Phases
- **Phase 0**: Setup (repo structure, Python 3.11 env, `.env`/`.gitignore`, free-tool dependencies)
- **Phase 1**: Load and clean the data (normalize `certification_in`, handle missing runtimes, join `Titles` with `Where to watch` via `platform_group`)
- **Phase 2**: Chunking (prepare structured documents/metadata and `search_text` for indexing)
- **Phase 3**: Embeddings and vector database (`FastEmbed` + `BAAI/bge-small-en-v1.5` ONNX into persistent `ChromaDB`)
- **Phase 4**: Retrieval (hybrid metadata filtering + semantic vibe search + `"more like <title>"` + filter-relaxation fallback)
- **Phase 5**: Generation with Groq (grounded recommendation synthesis & match explanations)
- **Phase 6**: Guardrails (dataset-only grounding, anti-piracy, spoiler-free, prompt-injection defense, off-topic refusal, `Unknown` certificate handling)
- **Phase 7**: UI (welcome message, 4 example prompts, chat interface, result cards, TMDB/JustWatch footer)
- **Phase 8**: Testing (20-question evaluation suite covering filters, vibes, guardrails, edge cases, and latency)
- **Phase 9**: Deploy on Render (fit comfortably within 512 MB RAM, live public URL)

### Definition of Done
1. **20 test questions pass** across vibe matching, multi-filter queries, `"more like"`, zero-match relaxation, and guardrails.
2. The application is **live on a public Render link**.
3. Responses arrive in **under 5 seconds** once warm.
