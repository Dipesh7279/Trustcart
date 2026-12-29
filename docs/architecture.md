# TrustCart architecture (plan)

```mermaid
flowchart LR
  U[User] --> FE[Next.js frontend]
  FE -->|REST| API[FastAPI]
  API --> ING[Ingest: URL fetch/SSRF guard, text, OCR]
  ING --> EXT[Extraction: LLM JSON-schema + rules + normalize]
  EXT --> DET[Detection: rules engine, claim classifier, RAG KB]
  DET --> SC[Scoring]
  SC --> DB[(PostgreSQL)]
  DET --> KB[(FAISS/Chroma)]
```

## Milestones
- (a) DONE: schemas, YAML rules (India), normalization, rules engine, scoring, 40 seed products, unit tests
- (b) extraction pipeline + OCR + LLM interface
- (c) claim classifier + RAG evidence, price-history checks
- (d) FastAPI endpoints + Next.js Report/Compare pages
- (e) auth, history, feedback
- (f) evaluation (50 labeled samples, baseline, ablation), docs, Docker, CI

Data schema: see `backend/app/schemas.py` (Listing, Flag, ScoreBreakdown).
