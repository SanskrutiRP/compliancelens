# ComplianceLens

A payments compliance Q&A service built over public Reserve Bank of India (RBI) Payment Aggregator (PA) directions, RBI e-Mandate frameworks, and NPCI UPI Autopay circulars.

Designed as an iterative fintech engineering capstone: starting with a validated, observable LLM baseline (`v0.1`) and evolving into a `pgvector`-backed Retrieval-Augmented Generation (RAG) pipeline, deterministic compliance lookup tools, and a multi-step verification agent.

---

## Key Features (v0.1 Baseline)

* **Structured JSON Responses:** Enforces strict schema validation via Pydantic (`answer`, `confidence`, `needs_more_info`) using Gemini's native structured output mode.
* **Resilience & Fault Tolerance:** Configured with explicit HTTP request timeouts (`30,000 ms`) and a single automatic retry via `tenacity` for transient API or network failures.
* **Observability:** Logs per-request status, end-to-end latency (`ms`), prompt tokens, and completion tokens.
* **Source-Backed Evaluation Suite:** Anchored to 10 domain-specific questions in `eval/questions.json` referencing sections of RBI PA, RBI e-Mandate, and NPCI UPI Autopay documents to benchmark accuracy before and after adding RAG.
* **Containerized Database Ready:** Ships with a `pgvector/pgvector:pg16` Docker Compose configuration ready for Phase 2 vector indexing.

---

## Project Structure

```text
compliancelens/
├── app/
│   └── main.py              # FastAPI application, Pydantic schemas, LLM client & /ask endpoint
├── data/                    # Source regulatory documents (RBI Master Directions & NPCI circulars)
├── eval/
│   └── questions.json       # 10 source-backed benchmark questions with expected answers & citations
├── docker-compose.yml       # PostgreSQL 16 + pgvector service
├── requirements.txt         # Pinned Python dependencies
├── .env                     # Local environment variables (gitignored)
└── README.md
```

---

## Architecture & Capstone Roadmap

### Current Architecture (`v0.1` — LLM Baseline)

```text
Client (curl / Swagger)
        │
        ▼  POST /ask {"question": "..."}
┌───────────────────────────────────────────────┐
│ FastAPI + Pydantic Request/Response Schemas   │
│  ├─ Tenacity Retry (1 retry, 1s wait)         │
│  ├─ Timeout Guard (30,000 ms)                 │
│  └─ Structured Latency & Token Logger         │
└───────────────────────┬───────────────────────┘
                        │
                        ▼
            Google Gemini API (Flash)
```

### Planned Evolution

1. **Phase 1 — Baseline & Eval Harness (Current):** Validated `POST /ask` endpoint + 10-question ground-truth evaluation dataset (`eval/questions.json`).
2. **Phase 2 — Regulatory RAG (`pgvector`):** Parse and chunk RBI/NPCI PDFs/HTMLs by section/circular clause, store embeddings in PostgreSQL (`pgvector`), and ground answers with mandatory section citations.
3. **Phase 3 — Compliance Tools & Caching (`Redis`):** Add deterministic tools (e.g., AFA threshold checker, mandate lifecycle state validator, circular lookup) and Redis caching/rate limiting.
4. **Phase 4 — Verification Agent:** Multi-step agent workflow that cross-checks answers against retrieved clauses and flags `needs_more_info=true` when merchant category or transaction amount affects applicability.

---

## Getting Started

### Prerequisites

* Python 3.11+
* Docker & Docker Compose
* A free Google Gemini API key from [Google AI Studio](https://aistudio.google.com/)

### 1. Clone & Activate Virtual Environment

```bash
git clone https://github.com/<your-username>/compliancelens.git
cd compliancelens

python -m venv .venv

# macOS / Linux / Git Bash:
source .venv/bin/activate

# Windows (Command Prompt):
.venv\Scripts\activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Create a `.env` file in the project root (already ignored by `.gitignore`):

```env
GEMINI_API_KEY=your_gemini_api_key_here
MODEL_NAME=gemini-2.5-flash
```

### 4. Start PostgreSQL (`pgvector`)

```bash
docker compose up -d
```

### 5. Run the API Server

```bash
python -m uvicorn app.main:app --reload
```

Interactive API documentation (Swagger UI) is available at: `http://127.0.0.1:8000/docs`

---

## Usage Example

### Request

```bash
curl -X 'POST' \
  'http://127.0.0.1:8000/ask' \
  -H 'accept: application/json' \
  -H 'Content-Type: application/json' \
  -d '{
    "question": "How often can a user perform a Port Mandate operation under NPCI UPI Autopay rules?"
  }'
```

### Response

```json
{
  "answer": "Under NPCI UPI Autopay enhancement guidelines (NPCI/UPI/OC-223/2025-26), a user can port an active mandate only once within a rolling 90-day period, initiated directly from the mandate details view.",
  "confidence": 0.92,
  "needs_more_info": false
}
```

### Server Logs

```text
2026-12-15 12:15:10,112 [INFO] status=success latency_ms=1142.38 prompt_tokens=64 completion_tokens=58
```

---

## Corpus & Evaluation Set

The `data/` directory holds public regulatory sources used to construct `eval/questions.json`:

* **RBI Master Direction on Regulation of Payment Aggregators (PA):** Licensing, net-worth computation, and escrow governance.
* **RBI Digital Payments – E-mandate Framework (2026):** Registration, modification/revocation AFA requirements, and pre-debit notifications.
* **NPCI UPI Autopay Circulars (`OC-223` & `OC-151`):** Mandate porting limits (rolling 90-day window), Merchant Identifier Codes (MIC), and lifecycle notifications (`pause`, `unpause`, `revoke`).

---

## Engineering Takeaways (Sprint Notes)

* **Configuration contracts matter early:** SDK timeout units (`ms` vs `s`), subprocess reloaders on Windows, and explicit retry exception tuples (`APIError` + `httpx.TimeoutException`) surface immediately when wiring production-style guardrails around an LLM.
* **Regulatory nuance exposes ungrounded LLM limits:** Mandate lifecycle rules (such as rolling 90-day port limits, purpose code `AZ` requirements, and AFA exemptions) contain exact thresholds and circular dates that require retrieval grounding rather than relying solely on model weights.
* **Eval-first builds discipline:** Writing 10 source-cited questions in `eval/questions.json` before adding `pgvector` creates a repeatable benchmark to measure whether chunking and retrieval actually improve accuracy.