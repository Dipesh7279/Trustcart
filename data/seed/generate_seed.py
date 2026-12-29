"""Deterministic seed generator: 40 demo products (8 per category), 2 marketplace listings each.
Each product gets a quality tier (good / mixed / bad) that drives how many fields are missing,
how risky the claims are and how inflated the MRP is, so scores spread from ~50 to ~95.
Claims, specs and certifications are category-appropriate.
Run from anywhere: python data/seed/generate_seed.py   (writes data/seed/products.json)"""
import json
import random
from pathlib import Path

random.seed(11)
OUT = Path(__file__).resolve().parent / "products.json"

# name, typical selling price (INR)
CATS = {
    "food": [("Masala Oats", 180), ("Peanut Butter", 350), ("Green Tea", 280), ("Protein Bar", 600),
             ("Basmati Rice", 750), ("Olive Oil", 900), ("Honey", 320), ("Muesli", 400)],
    "cosmetics": [("Sunscreen SPF50", 450), ("Face Wash", 220), ("Vitamin C Serum", 650), ("Shampoo", 380),
                  ("Lip Balm", 150), ("Moisturiser", 420), ("Hair Oil", 260), ("Body Lotion", 340)],
    "electronics": [("Phone X1", 14999), ("Earbuds Pro", 2499), ("Power Bank 20000", 1799), ("Smartwatch S2", 3999),
                    ("Bluetooth Speaker", 2999), ("Tablet T8", 9999), ("Tablet T10", 15999), ("Fitness Band", 1999)],
    "healthcare": [("Vitamin D3 Tablets", 450), ("Protein Powder", 2199), ("Omega-3 Capsules", 799),
                   ("Hand Sanitizer", 120), ("Multivitamin Tablets", 520), ("Ashwagandha Capsules", 480),
                   ("ORS Powder", 90), ("Cough Syrup", 140)],
    "household": [("Air Fryer 4L", 4999), ("Mixer Grinder", 3499), ("LED Bulb 9W", 129), ("Water Purifier", 12999),
                  ("Vacuum Cleaner", 6999), ("Iron Box", 1299), ("Room Heater", 2499), ("Floor Cleaner", 199)],
}
BATTERY = {"Phone X1": 5000, "Earbuds Pro": 500, "Power Bank 20000": 20000, "Smartwatch S2": 300,
           "Bluetooth Speaker": 3600, "Tablet T8": 7000, "Tablet T10": 8000, "Fitness Band": 250}
NET_QTY = {"food": [200, 250, 500, 1000], "cosmetics": [50, 100, 200, 250], "healthcare": [30, 60, 100, 200]}
RISKY = {  # claims the rules engine cannot verify without evidence
    "food": ["100% natural", "No. 1 in India", "Best-selling", "Chemical-free"],
    "cosmetics": ["Clinically proven", "100% organic", "Chemical-free", "No. 1 in India"],
    "electronics": ["No. 1 in India", "Best-selling", "World's best"],
    "healthcare": ["Clinically proven", "Best-selling", "100% safe", "Cures fatigue"],
    "household": ["No. 1 in India", "Best-selling", "Chemical-free"],
}
SAFE = ["Dermatologist tested", "Lab tested", "Made in India"]
INGREDIENTS = {"food": ["whole grain", "salt", "spices"], "cosmetics": ["aqua", "glycerin", "niacinamide"],
               "healthcare": ["active compound", "excipients"]}
EXPIRY = {"food": "9 months", "cosmetics": "24 months", "healthcare": "18 months"}
TIERS = {  # P(missing listing-level field), P(missing product-level field), MRP / price range
    "good": (0.12, 0.10, (1.10, 1.30)), "mixed": (0.30, 0.30, (1.30, 1.90)), "bad": (0.60, 0.70, (2.00, 3.20))}


def nice(x):  # 1499, 999 ... retail-style MRP
    return int(round(x / 100.0)) * 100 - 1 if x > 400 else int(round(x / 10.0)) * 10 - 1


out, pid = [], 1
for cat, items in CATS.items():
    for name, base_price in items:
        tier = random.choices(list(TIERS), weights=[25, 45, 30])[0]
        p_list, p_prod, (lo, hi) = TIERS[tier]
        miss = lambda p: random.random() < p
        price = int(base_price * random.uniform(0.95, 1.05))
        mrp = max(nice(price * random.uniform(lo, hi)), price + 10)
        risky = {"good": 0, "mixed": random.choice([0, 1]), "bad": random.choice([1, 2])}[tier]
        claims = random.sample(RISKY[cat], risky) + (random.sample(SAFE, 1) if random.random() < 0.5 else [])
        specs = {}
        if cat == "electronics":
            specs["battery"] = BATTERY[name]
        elif cat in NET_QTY and not miss(p_prod):
            specs["net_quantity"] = random.choice(NET_QTY[cat])
        certs = {"food": [f"FSSAI {random.randint(10000000, 99999999)}"],
                 "electronics": [f"BIS R-{random.randint(41000000, 49999999)}"],
                 "healthcare": [f"CDSCO licence {random.randint(100, 999)}/MFG"],
                 "household": ["ISI mark"], "cosmetics": []}[cat]
        base = {"category": cat, "brand": f"Brand{pid % 9 + 1}", "model": name, "title": name, "claims": claims,
                "country_of_origin": None if miss(p_prod) else "India",
                "certifications": [] if miss(p_prod) else certs,
                "ingredients": [] if (cat not in INGREDIENTS or miss(p_prod)) else INGREDIENTS[cat],
                "expiry_or_shelf_life": None if (cat not in EXPIRY or miss(p_prod)) else EXPIRY[cat],
                "warranty": "1 year" if cat in ("electronics", "household") and not miss(p_prod) else None}
        hist = lambda: [int(price * random.uniform(0.94, 1.06)) for _ in range(6)]
        listings = []
        for i, src in enumerate(("marketplace-1", "marketplace-2")):
            l = {**base, "source": src, "specs": dict(specs), "mrp": mrp,
                 "price": price if i == 0 else int(price * random.uniform(1.0, 1.06)),
                 "seller": None if miss(p_list) else ("Seller A Pvt Ltd", "Retail B LLP")[i],
                 "return_policy": None if miss(p_list) else "7 days",
                 "price_history": hist() if (i == 0 or random.random() < 0.5) else []}
            listings.append(l)
        # injected cross-source conflicts (electronics battery, packaged goods net quantity)
        if cat == "electronics" and random.random() < 0.35:
            listings[1]["specs"]["battery"] = int(BATTERY[name] * random.choice([0.9, 1.1]))
        if "net_quantity" in specs and random.random() < 0.2:
            listings[1]["specs"]["net_quantity"] = int(specs["net_quantity"] * 0.8)
        out.append({"id": pid, "name": name, "category": cat, "tier": tier, "listings": listings})
        pid += 1

OUT.write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8")
print(f"{len(out)} products -> {OUT}")
