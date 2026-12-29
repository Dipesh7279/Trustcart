# TrustCart
Evidence-based check of product listings: missing mandatory info, conflicting specs, unverifiable claims and fake discounts.
Every flag carries a rule ID, evidence and a question to ask the seller; the trust score formula is shown in the UI.

## Run it (Windows PowerShell)
```powershell
cd trustcart\backend
python -m venv ..\venv ; ..\venv\Scripts\activate     # first time only
pip install -r requirements.txt
copy .env.example .env      # then open .env and paste your Olostep key (optional, only for /check)
uvicorn app.main:app --reload
```
- http://127.0.0.1:8000        browse 40 sample products with scores
- http://127.0.0.1:8000/check  paste 1-3 live product URLs (Olostep extracts, rules engine scores)
- http://127.0.0.1:8000/docs   API docs

## Test / regenerate data
`cd backend && pytest` · `python data/seed/generate_seed.py` (writes data/seed/products.json)
`python Demo.py [id|all]` prints scores and flags in the terminal.

## Notes
- Scoring: see `backend/app/scoring.py`. The same issue on several listings counts once (`merge_flags`).
- Live URL checks have no price history, so discount checks report "cannot verify" rather than guessing.
- See docs/architecture.md for the plan.
