"""Demo: run seed products through the rules engine and scoring."""
import json
import sys
from pathlib import Path

from app.schemas import Listing
from app.rules_engine import analyze_listings
from app.scoring import score
from app.normalize import parse_price, parse_quantity, explain_term

SEED = Path(__file__).resolve().parent.parent / "data" / "seed" / "products.json"


def show(product):
    listings = [Listing(**l) for l in product["listings"]]
    flags = analyze_listings(listings)
    result = score(flags)

    print("=" * 70)
    print(f"[{product['id']}] {product['name']}  ({product['category']})  "
          f"- {len(listings)} listing(s)")
    print(f"TRUST SCORE: {result.total:.1f}/100")
    print(f"  completeness={result.completeness:.0f}  consistency={result.consistency:.0f}  "
          f"claims={result.claim_credibility:.0f}  pricing={result.pricing_fairness:.0f}")
    if not flags:
        print("  No flags.")
    for f in flags:
        print(f"  - {f.rule_id} [{f.severity.value}/{f.status.value}] {f.explanation}")
        print(f"      evidence: {f.evidence}")
        print(f"      ask seller: {f.seller_question}")


if __name__ == "__main__":
    products = json.loads(SEED.read_text(encoding="utf-8"))

    print("--- normalize examples ---")
    print(parse_price("Rs. 1,499"), parse_quantity("5,000 mAh"), parse_quantity("1.5 kg"))
    print("BIS:", explain_term("bis"))
    print()

    arg = sys.argv[1] if len(sys.argv) > 1 else None
    if arg == "all":
        chosen = products
    elif arg:
        chosen = [p for p in products if str(p["id"]) == arg]
    else:
        chosen = products[:5]
    for p in chosen:
        show(p)