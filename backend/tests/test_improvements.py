import pytest
from fastapi import HTTPException
from app import main
from app.rules_engine import analyze_listings, check_missing, merge_flags
from app.schemas import Listing
from app.scoring import score


def L(src, **kw):
    base = dict(source=src, brand="Acme", category="electronics", specs={"battery": 5000}, certifications=["BIS R-1"],
                warranty="1 year", seller=None, return_policy="7 days", country_of_origin="India", mrp=1000, price=900)
    base.update(kw)
    return Listing(**base)


def test_same_issue_on_two_listings_is_one_flag_and_scores_once():
    one = analyze_listings([L("a")])
    two = analyze_listings([L("a"), L("b")])
    assert len(one) == len(two) == 1 and two[0].sources == ["a", "b"]
    assert score(one).completeness == score(two).completeness


def test_merge_keeps_distinct_evidence_separate():
    flags = check_missing(L("a")) + check_missing(L("b", seller="X Pvt Ltd"))
    assert len(merge_flags(flags)) == 1


def test_to_listing_cleans_llm_output():
    l = main.to_listing("https://www.example.in/p/1", {"category": "weird", "price": "₹1,299", "mrp": 1999,
                        "claims": None, "specs": {"battery": 4000}, "seller": ""})
    assert l.source == "www.example.in" and l.category == "household" and l.price == 1299.0
    assert l.claims == [] and l.seller is None


def test_analyze_url_uses_olostep_and_compares_sources(monkeypatch):
    pages = {"https://a.in/p": {"category": "electronics", "price": 900, "mrp": 1000, "specs": {"battery": 4500}},
             "https://b.in/p": {"category": "electronics", "price": 950, "mrp": 1000, "specs": {"battery": 5000}}}
    monkeypatch.setattr(main, "olostep_extract", lambda u: pages[u])
    r = main.analyze_url(main.UrlRequest(urls=list(pages)))
    assert {f["rule_id"] for f in r["analysis"]["flags"]} >= {"INC-001"} and r["errors"] == []


def test_analyze_url_validates_input_and_key(monkeypatch):
    with pytest.raises(HTTPException) as e:
        main.analyze_url(main.UrlRequest(urls=["ftp://x"]))
    assert e.value.status_code == 400
    monkeypatch.delenv("OLOSTEP_API_KEY", raising=False)
    with pytest.raises(HTTPException) as e:
        main.analyze_url(main.UrlRequest(urls=["https://a.in/p"]))
    assert e.value.status_code == 503
