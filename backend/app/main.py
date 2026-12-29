"""FastAPI app: JSON API + web UI. Olostep reads live product pages; the rules engine scores them.
Set OLOSTEP_API_KEY in backend/.env (see .env.example)."""
import json
import os
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

from fastapi import FastAPI, HTTPException
from dotenv import load_dotenv
from pydantic import BaseModel
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .rules_engine import analyze_listings
from .schemas import Analysis, Listing
from .normalize import parse_price
from .scoring import score

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / "backend" / ".env")
SEED = ROOT / "data" / "seed" / "products.json"
FRONTEND = ROOT / "frontend"

app = FastAPI(title="TrustCart")
PRODUCTS = json.loads(SEED.read_text(encoding="utf-8"))


def run(listings: list[Listing]) -> Analysis:
    flags = analyze_listings(listings)
    return Analysis(flags=flags, score=score(flags))


@app.get("/api/products")
def products():
    out = []
    for p in PRODUCTS:
        a = run([Listing(**l) for l in p["listings"]])
        out.append({"id": p["id"], "name": p["name"], "category": p["category"],
                    "score": a.score.total, "flags": len(a.flags)})
    return out


@app.get("/api/products/{pid}")
def product(pid: int):
    p = next((x for x in PRODUCTS if x["id"] == pid), None)
    if not p:
        raise HTTPException(404, "Product not found")
    listings = [Listing(**l) for l in p["listings"]]
    return {"product": {"id": p["id"], "name": p["name"], "category": p["category"]},
            "listings": [l.model_dump() for l in listings],
            "analysis": run(listings).model_dump(mode="json")}


@app.post("/api/analyze")
def analyze(listings: list[Listing]):
    return run(listings).model_dump(mode="json")


# ---------- Olostep integration: analyze live product URLs ----------
OLOSTEP_URL = "https://api.olostep.com/v1/scrapes"
CATEGORIES = ["food", "cosmetics", "electronics", "healthcare", "household"]
SCHEMA = {"type": "object", "properties": {
    "category": {"type": "string", "enum": CATEGORIES},
    "brand": {"type": "string"}, "model": {"type": "string"}, "title": {"type": "string"},
    "price": {"type": "number", "description": "Current selling price in INR, number only"},
    "mrp": {"type": "number", "description": "Crossed-out list price / MRP in INR, number only"},
    "seller": {"type": "string"}, "warranty": {"type": "string"},
    "return_policy": {"type": "string"}, "country_of_origin": {"type": "string"},
    "expiry_or_shelf_life": {"type": "string"},
    "ingredients": {"type": "array", "items": {"type": "string"}},
    "certifications": {"type": "array", "items": {"type": "string"},
                       "description": "Licence/cert marks shown, e.g. FSSAI number, BIS/ISI, CDSCO"},
    "claims": {"type": "array", "items": {"type": "string"},
               "description": "Marketing claims, e.g. 'clinically proven', '100% organic', 'No. 1'"},
    "specs": {"type": "object", "description": "Key technical specs; lowercase single-word keys, "
              "e.g. battery, ram, storage, weight, net_quantity"}}}
PROMPT = ("Extract this product listing exactly as shown on the page. "
          "Use null for anything the page does not state. Never guess.")


class UrlRequest(BaseModel):
    urls: list[str]


def olostep_extract(url: str) -> dict:
    key = os.environ.get("OLOSTEP_API_KEY")
    if not key:
        raise HTTPException(503, "OLOSTEP_API_KEY is not set. Put it in backend/.env (copy .env.example) and restart the server.")
    body = json.dumps({"url_to_scrape": url, "formats": ["json"],
                       "llm_extract": {"schema": SCHEMA, "prompt": PROMPT}}).encode()
    req = urllib.request.Request(OLOSTEP_URL, data=body, method="POST", headers={
        "Authorization": f"Bearer {key}", "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            resp = json.loads(r.read())
    except urllib.error.HTTPError as e:
        raise HTTPException(502, f"Olostep returned {e.code}: {e.read()[:200].decode(errors='replace')}")
    except Exception as e:
        raise HTTPException(502, f"Could not reach Olostep: {e}")
    data = (resp.get("result") or resp).get("json_content")
    if isinstance(data, str):
        data = json.loads(data)
    if not isinstance(data, dict):
        raise HTTPException(502, f"Unexpected Olostep response: {str(resp)[:200]}")
    return data


def to_listing(url: str, d: dict) -> Listing:
    def s(k):
        v = d.get(k)
        return str(v) if v not in (None, "", []) else None

    def lst(k):
        v = d.get(k) or []
        return [str(x) for x in v] if isinstance(v, list) else [str(v)]

    cat = d.get("category") if d.get("category") in CATEGORIES else "household"
    return Listing(source=urlparse(url).netloc or url, category=cat, brand=s("brand"),
                   model=s("model"), title=s("title"), price=parse_price(d.get("price")),
                   mrp=parse_price(d.get("mrp")), specs=d.get("specs") or {},
                   ingredients=lst("ingredients"), certifications=lst("certifications"),
                   warranty=s("warranty"), expiry_or_shelf_life=s("expiry_or_shelf_life"),
                   country_of_origin=s("country_of_origin"), return_policy=s("return_policy"),
                   seller=s("seller"), claims=lst("claims"))


@app.post("/api/analyze-url")
def analyze_url(req: UrlRequest):
    urls = [u.strip() for u in req.urls if u.strip()][:3]
    if not urls or any(urlparse(u).scheme not in ("http", "https") for u in urls):
        raise HTTPException(400, "Provide 1-3 full http(s) product URLs.")
    listings, errors = [], []
    for u in urls:
        try:
            listings.append(to_listing(u, olostep_extract(u)))
        except HTTPException as e:
            if e.status_code == 503:
                raise
            errors.append({"url": u, "error": e.detail})
    if not listings:
        raise HTTPException(502, errors[0]["error"] if errors else "No data extracted.")
    return {"listings": [l.model_dump() for l in listings],
            "analysis": run(listings).model_dump(mode="json"), "errors": errors}


@app.get("/check")
def check_page():
    return FileResponse(FRONTEND / "check.html")


@app.get("/")
def index():
    return FileResponse(FRONTEND / "index.html")


app.mount("/static", StaticFiles(directory=FRONTEND), name="static")
