# JEE SENSE AI — Enterprise AI Full-Stack Intelligence Platform

> **End-to-End Forensic Extraction, 54-Unit NTA Taxonomy Classification, Empirical Weightage Forecasting ($r = 0.917$), Vector-Hybrid Retrieval, and Multi-Tool LangGraph Agent for 23 Years of JEE Main / AIEEE Examination Papers (2002–2025).**

[![Corpus](https://img.shields.io/badge/Corpus-173%20Papers%20%7C%2015%2C825%20Questions-blue.svg)]()
[![Fidelity](https://img.shields.io/badge/Data%20Fidelity-99.0%25%20Verified-brightgreen.svg)]()
[![Forecasting](https://img.shields.io/badge/Weightage%20Forecast-Spearman%20r%3D0.917-success.svg)]()
[![Unit Tests](https://img.shields.io/badge/Unit%20Tests-195%20Passed-brightgreen.svg)]()
[![Integration Tests](https://img.shields.io/badge/API%20Tests-8%2F8%20Passed-brightgreen.svg)]()
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue.svg)]()
[![FastAPI](https://img.shields.io/badge/FastAPI-0.110%2B-009688.svg)]()
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL-16%20%7C%20Full--Text-336791.svg)]()
[![LangGraph](https://img.shields.io/badge/LangGraph-Autonomous%20Agent-orange.svg)]()
[![Docker](https://img.shields.io/badge/Docker-Compose%20Ready-2496ED.svg)]()

---

## 1. System Architecture

```mermaid
flowchart TD
    subgraph Data_Pipeline["1. Forensic Extraction & Data Pipeline"]
        A["173 Examination PDFs<br/>(2002–2025 AIEEE / JEE Main)"] --> B["PyMuPDF Geometry & Font Parser"]
        B --> C["Type-3 Symbol Reconnection &<br/>2D Option Grid Parser"]
        C --> D["15,825 Validated Records<br/>(records.jsonl)"]
        D --> E[("PostgreSQL 16 Database<br/>(jee_sense_ai)")]
    end

    subgraph Intelligence["2. Analytics, ML & Semantic Search"]
        E --> F["54-Unit NTA Syllabus Classifier<br/>(Physics: 20 | Chemistry: 20 | Math: 14)"]
        F --> G["Historical Weightage Engine<br/>(Spearman r = 0.917, P@10 = 90.0%)"]
        E --> H["BAAI/bge-small-en-v1.5<br/>Dense Embeddings (384-dim)"]
        E --> I["PostgreSQL Full-Text Search<br/>(tsvector + GIN Index)"]
        H & I --> J["Hybrid Retrieval Engine<br/>(Reciprocal Rank Fusion - RRF)"]
    end

    subgraph Agentic_Layer["3. LangGraph Autonomous Agent"]
        K["User Query"] --> L{"Intent Router<br/>(Analytical vs PYQ Search)"}
        L -->|"Trends, Frequencies, High-Yield"| M["Analytical SQL Tool"]
        L -->|"Concept Search, Formula Retrieval"| N["Hybrid Vector-FTS Retrieval Tool"]
        M & N --> O["Evidence Synthesizer (Groq / Llama-3.3-70B)"]
    end

    subgraph Presentation["4. Production Deployment"]
        O --> P["FastAPI Asynchronous REST API<br/>(:8000)"]
        P --> Q["Streamlit 5-Tab Intelligence Dashboard<br/>(:8501)"]
        P --> R["Docker Compose Stack<br/>(Postgres + API + UI)"]
    end
```

---

## 2. Key Measured Performance Benchmarks

Every performance claim in **JEE SENSE AI** is backed by empirical measurements and automated test gates:

| Metric | Target | Measured Result | Verification Method |
| :--- | :---: | :---: | :--- |
| **Complete Corpus Ingestion** | 100% of available papers | **173 Papers / 15,825 Questions** | Database count reconciles 1:1 with JSONL |
| **Corpus Data Fidelity** | $>95.0\%$ | **99.0%** (99 / 100 passed all gates) | Stratified 4-era audit (`scripts/run_stratified_audit.py`) |
| **Modern Era Fidelity (2022–2025)** | $>98.0\%$ | **100.0%** (25 / 25 verified clean) | Zero OCR artifacts, full options, verified keys |
| **Weightage Engine Backtest** | $r > 0.80$ | **Spearman $r = 0.917$** | Out-of-time test on 2024–2025 actual shifts |
| **Top-10 Topic Forecast Precision**| $>80.0\%$ | **90.0% (Precision@10)** | Top 10 predicted units matched actual frequency |
| **Full-Text Lexical Search Latency**| $<50\text{ ms}$ | **$<12\text{ ms}$** | PostgreSQL `tsvector` + GIN index benchmark |
| **Hybrid RRF Retrieval Latency** | $<250\text{ ms}$ | **~130–150 ms** | Dense vector cosine similarity + lexical fusion |
| **Extraction Unit Test Suite** | 100% pass | **195 / 195 Passing (100% green)** | `pytest` unit & geometry test suite |
| **FastAPI REST Endpoint Tests** | 100% pass | **8 / 8 Passing (100% green)** | `pytest tests/test_api_endpoints.py` (AsyncClient) |

---

## 3. Core Modules & Innovations

### 1. Source-Faithful Forensic Extraction Engine (`src/sense_ai/`)
- **2D Option Cell & Geometry Grouping:** Resolves horizontal, 2-column, and 4-column MCQ layouts without splitting fraction numerators across options or dropping denominators.
- **Type-3 Font Reconstruction:** Identifies broken math glyphs, square root radicals, and vinculum lines, preserving raw math content without relying on hallucination-prone cloud OCR.
- **Strict Quality Tiering:** Categorizes each question into Tier-1 (92.7% high confidence), Tier-2 (7.2% medium confidence), or Tier-0 (0.1% needs review) with cryptographic SHA-256 evidence tracking.

### 2. 54-Unit Official NTA Taxonomy & Historical Scoring (`scripts/classify_and_score.py`)
- Standardized strictly against the official **54 NTA Examination Units** (Physics: 20 units, Chemistry: 20 units, Mathematics: 14 units).
- Evaluates era-weighted trend metrics across 23 years (2002–2025), handling syllabus revisions and multi-shift pattern changes.
- **Historical Backtesting:** Evaluated by training on papers $\le 2023$ and predicting actual frequency distributions in 2024–2025 shifts, achieving **$r = 0.917$** and **$90\%$ Precision@10**.

### 3. Dense STEM Vector Embeddings & Hybrid Search (`scripts/generate_embeddings.py`, `scripts/hybrid_search.py`)
- Generated 384-dimensional dense semantic vectors using `BAAI/bge-small-en-v1.5`, optimized for STEM and technical equation representations.
- PostgreSQL full-text search with `tsvector` and GIN index for exact token matches (chemical formulas, named laws, constants).
- **Reciprocal Rank Fusion (RRF):** Fuses dense vector cosine ranking with lexical ranking ($k=60$) to eliminate semantic drift and deliver authoritative search results in ~140 ms.

### 4. LangGraph Autonomous Agent (`app/agent/`)
- Built on LangGraph state machine architecture (`router -> tool_executor -> synthesizer`).
- **Autonomous Query Routing:** Differentiates between quantitative analytical queries (e.g., *"Which chemistry units have the highest frequency over the last 5 years?"*) and semantic retrieval queries (e.g., *"Find questions on Compton scattering with numerical values"*).
- **Multi-Tool Integration:**
  - `analytical_query_tool`: Generates deterministic SQL queries against PostgreSQL analytics tables.
  - `hybrid_search_tool`: Retrieves exact PYQs with similarity scores, exam metadata, and correct answer keys.
- **Fallback Resilience:** Gracefully switches to local rule-based synthesis if external LLM APIs are unreachable.

### 5. Production Asynchronous REST API (`app/main.py`)
- High-concurrency **FastAPI** backend with connection pooling via `asyncpg`.
- Fully documented OpenAPI / Swagger UI at `/docs`.
- Verified endpoints for question retrieval, full-text/hybrid search, chapter weightage analytics, mock paper generation, and agent chat.

### 6. Interactive 5-Tab Dashboard (`app/ui/dashboard.py`)
- Interactive Streamlit dashboard supporting:
  1. **Corpus Overview & Statistics:** Total papers, total questions, subject splits, and era distribution.
  2. **High-Yield Chapter Heatmap:** Visualizes historical weightages and predicted question counts.
  3. **Hybrid Question Search:** Real-time semantic + lexical query interface with KaTeX math rendering.
  4. **Autonomous AI Study Agent:** Interactive conversational agent with real-time SQL execution and PYQ citations.
  5. **Forensic Audit & Integrity:** Live stratified audit results and data quality metrics.

---

## 4. API Specification & Endpoints

| Method | Endpoint | Description | Response Time |
| :--- | :--- | :--- | :---: |
| `GET` | `/health` | System health, database connection, and record counts | $<5\text{ ms}$ |
| `GET` | `/api/v1/questions/{record_id}` | Fetch question by record ID with LaTeX stem and options | $<10\text{ ms}$ |
| `GET` | `/api/v1/questions/search` | Search questions by keyword, subject, year, or type | $<20\text{ ms}$ |
| `POST` | `/api/v1/search/hybrid` | Semantic vector + lexical RRF hybrid search | $<150\text{ ms}$ |
| `GET` | `/api/v1/analytics/weightage` | Chapter importance scores and frequency forecasts | $<15\text{ ms}$ |
| `GET` | `/api/v1/analytics/trends/{chapter_id}` | Historical year-over-year appearance frequency | $<15\text{ ms}$ |
| `POST` | `/api/v1/mock/generate` | Generate balanced mock paper matching NTA weightages | $<35\text{ ms}$ |
| `POST` | `/api/v1/agent/chat` | Query LangGraph agent with real-time tool orchestration | $<1.5\text{ s}$ |

---

## 5. Quickstart & Deployment

### Option A: One-Command Local Launch
Requires Python 3.10+ and PostgreSQL:

```bash
# 1. Clone repository
git clone https://github.com/Durgesh630/jee-sense-ai.git
cd jee-sense-ai

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment (.env)
cp .env.example .env

# 4. Start both FastAPI Backend (:8000) and Streamlit Dashboard (:8501)
python scripts/start_platform.py
```

### Option B: Docker Compose (Full-Stack Containerization)
Launches PostgreSQL 16, FastAPI backend, and Streamlit dashboard:

```bash
docker compose up -d --build
```
- **API Swagger Documentation:** `http://localhost:8000/docs`
- **Streamlit Interactive UI:** `http://localhost:8501`

---

## 6. Verification & Automated Testing

Run the complete test suite:

```bash
# 1. Run extraction & geometry unit tests (195 tests)
pytest tests/ -k "not test_database"

# 2. Run API integration tests (8 async tests)
pytest tests/test_api_endpoints.py

# 3. Run stratified data fidelity audit (100-sample 4-era audit)
python scripts/run_stratified_audit.py
```

---

## 7. Project Portfolio & Author

- **Developer:** Kadiyapu Durgesh Kumar  
- **Education:** B.Tech in Computer Science & Engineering, VIT-AP University (CGPA: 9.01 / 10)  
- **GitHub:** [https://github.com/Durgesh630](https://github.com/Durgesh630)  
- **Key Competencies:** Full-Stack AI Engineering, LangGraph Multi-Tool Agents, Hybrid Retrieval (RRF), FastAPI Async Architectures, PostgreSQL, Forensic Data Engineering.

### Rebuild the local question bank

From the repository root, point DATABASE_URL at a new PostgreSQL 16 database using
the postgresql+asyncpg driver. Put the extracted corpus in output/records.jsonl.
With the locked Python dependencies installed, run:

~~~sh
python -m alembic upgrade head
python -m scripts.seed_catalog
python -m scripts.ingest_to_db
python -m scripts.classify_and_score
python -m scripts.generate_embeddings
~~~

The catalog preserves the numeric identifiers used by the classifier. The importer
matches source records by record_id. PostgreSQL maintains the full-text index when
question text changes. Embedding generation requires the BGE model download or
a populated FASTEMBED_CACHE_PATH and resumes rows with missing vectors.

### Compare extraction with the printed papers

From the project root, run the following with the project Python environment:

~~~sh
python -m scripts.audit_pdf_fidelity
python -m scripts.audit_option_layout
python -m scripts.reanchor_pdf_crops
python -m scripts.repair_pdf_notation
~~~

The audit writes one finding per question, page-derived PNGs and an enriched
records.jsonl in output/pdf_fidelity. The second pass checks option text against
the position of each printed option label. The third pass retries questionable
crop boundaries using the printed question number. The final pass writes
records_repaired.jsonl and a field-level notation_changes.jsonl. Review candidate
repairs before importing them. Exact text-layer matches do not verify the meaning
of a formula or the completeness of a diagram. Mock eligibility uses its separate
reviewed-revision registry.

### Re-audit overlapping graphics and PDF text order

After the MCQ option audit, run these commands from the project root with the project Python environment:

~~~sh
python -m scripts.recover_option_grids
python -c "from scripts.recover_option_grids import main; main(refine=True)"
python -m scripts.verify_option_grids
~~~

The cohort is taken from the unresolved dispositions in option_repair/audit_after.jsonl. The retry accounts for repeated watermark shapes and oversized PDF font boxes. The verifier compares every accepted labeled PNG with a fresh rendering of the entire printed page. The candidate records and the 4,019 per-question decisions are under output/pdf_fidelity/option_repair/grid_review. A text field can be empty for a visual-only option. Read its labeled image path in evidence.printed_options.
