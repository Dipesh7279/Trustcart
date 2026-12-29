from app.schemas import Listing, Status, FlagCategory
from app.rules_engine import check_missing, check_conflicts, check_claims, check_pricing, analyze_listings
from app.scoring import score

def phone(src, batt, **kw):
    base = dict(source=src, brand="Acme", category="electronics", specs={"battery": batt},
                certifications=["BIS R-123"], warranty="1 year", seller="X Pvt Ltd", return_policy="7 days",
                country_of_origin="India", mrp=10000, price=9000)
    base.update(kw)
    return Listing(**base)

def test_complete_listing_has_no_missing_flags():
    assert check_missing(phone("a", 5000)) == []

def test_missing_bis_and_warranty():
    ids = {f.rule_id for f in check_missing(phone("a", 5000, certifications=[], warranty=None))}
    assert {"BIS-001", "ELEC-001"} <= ids

def test_conflict_battery():
    flags = check_conflicts([phone("a", 5000), phone("b", 4500)])
    assert len(flags) == 1 and flags[0].rule_id == "INC-001" and "5000" in flags[0].evidence

def test_no_conflict_within_tolerance():
    assert check_conflicts([phone("a", 5000), phone("b", 4990)]) == []

def test_claims_cannot_verify_not_guess():
    l = Listing(source="a", category="cosmetics", claims=["100% organic", "Clinically proven results"])
    flags = check_claims(l)
    assert {f.rule_id for f in flags} == {"CLM-001", "CLM-002"}
    assert all(f.status == Status.cannot_verify and f.evidence for f in flags)

def test_pricing_fake_discount_with_history():
    l = phone("a", 5000, mrp=40000, price=9000, price_history=[9000, 9500, 10000])
    ids = {f.rule_id for f in check_pricing(l)}
    assert {"PRC-002", "PRC-003"} <= ids

def test_price_above_mrp():
    assert check_pricing(phone("a", 5000, price=11000))[0].rule_id == "PRC-001"

def test_every_flag_grounded_and_score_bounds():
    ls = [phone("a", 5000, certifications=[], claims=["No. 1 phone"]), phone("b", 4000)]
    flags = analyze_listings(ls)
    assert flags and all(f.evidence and f.seller_question for f in flags)
    s = score(flags)
    assert 0 <= s.total <= 100 and score([]).total == 100
