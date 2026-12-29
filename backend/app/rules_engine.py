"""Deterministic rules engine. Every flag carries evidence or a rule ID.
If evidence is insufficient the engine emits status=cannot_verify, never a guess."""
from __future__ import annotations
import re
import statistics
from functools import lru_cache
from pathlib import Path
from typing import Any
import yaml
from .schemas import Flag, FlagCategory, Listing, Severity, Status

RULES_PATH = Path(__file__).resolve().parents[2] / "data" / "rules" / "india_rules.yaml"


@lru_cache(maxsize=1)
def load_rules(path: str = str(RULES_PATH)) -> dict[str, Any]:
    return yaml.safe_load(Path(path).read_text(encoding="utf-8"))


def _get(listing: Listing, field: str) -> Any:
    obj: Any = listing
    for part in field.split("."):
        obj = obj.get(part) if isinstance(obj, dict) else getattr(obj, part, None)
        if obj is None:
            return None
    return obj


def _present(value: Any, match: str | None = None) -> bool:
    if value in (None, "", [], {}):
        return False
    if match:
        text = " ".join(value) if isinstance(value, list) else str(value)
        return re.search(match, text, re.I) is not None
    return True


def check_missing(listing: Listing, rules: dict | None = None) -> list[Flag]:
    rules = rules or load_rules()
    checklist = rules["common"] + rules["categories"].get(listing.category, [])
    flags = []
    for r in checklist:
        if not _present(_get(listing, r["field"]), r.get("match")):
            flags.append(Flag(
                rule_id=r["id"], category=FlagCategory.missing,
                severity=Severity(r["severity"]), field=r["field"],
                explanation=f"The listing from {listing.source} does not state '{r['field']}', which buyers normally need.",
                evidence=f"Rule {r['id']}: {r['source']}",
                seller_question=r["question"], sources=[listing.source]))
    return flags


def _num(listing: Listing, key: str) -> float | None:
    v = listing.specs.get(key)
    if isinstance(v, dict):
        v = v.get("value")
    return float(v) if isinstance(v, (int, float)) else None


def check_conflicts(listings: list[Listing], tol: float = 0.02) -> list[Flag]:
    """Same spec differing across sources beyond a relative tolerance."""
    flags: list[Flag] = []
    keys = {k for l in listings for k in l.specs}
    for k in sorted(keys):
        vals = [(l.source, _num(l, k)) for l in listings if _num(l, k) is not None]
        if len(vals) < 2:
            continue
        lo, hi = min(v for _, v in vals), max(v for _, v in vals)
        if hi and (hi - lo) / hi > tol:
            ev = "; ".join(f"{s}: {v:g}" for s, v in vals)
            sev = Severity.high if (hi - lo) / hi > 0.15 else Severity.medium
            flags.append(Flag(
                rule_id="INC-001", category=FlagCategory.inconsistency, severity=sev, field=f"specs.{k}",
                explanation=f"Sources disagree on '{k}'.", evidence=ev,
                seller_question=f"Which value for '{k}' is correct for the exact model I'm buying?",
                sources=[s for s, _ in vals]))
    brands = {(l.brand or "").lower() for l in listings if l.brand}
    if len(brands) > 1:
        flags.append(Flag(
            rule_id="INC-002", category=FlagCategory.inconsistency, severity=Severity.high, field="brand",
            explanation="Listings name different brands.", evidence=", ".join(sorted(brands)),
            seller_question="Are these listings for the same product?", sources=[l.source for l in listings]))
    return flags


def check_claims(listing: Listing, rules: dict | None = None) -> list[Flag]:
    """Keyword BASELINE. Without a retrieved KB citation, we say 'cannot verify'."""
    rules = rules or load_rules()
    flags = []
    for claim in listing.claims:
        for c in rules["claims"]:
            if re.search(c["pattern"], claim, re.I):
                if c["label"] == "verifiable":
                    break
                flags.append(Flag(
                    rule_id=c["rule"], category=FlagCategory.claim,
                    severity=Severity.medium if c["label"] == "unsubstantiated" else Severity.high,
                    status=Status.cannot_verify, field="claims",
                    explanation=f"'{claim}' is {c['label']}; no supporting evidence is provided in the listing.",
                    evidence=f"Claim text: \"{claim}\" (pattern rule {c['rule']}; no KB evidence retrieved)",
                    seller_question=c["question"], sources=[listing.source]))
                break
    return flags


def check_pricing(listing: Listing, rules: dict | None = None) -> list[Flag]:
    rules = rules or load_rules()
    p = rules["pricing"]
    flags: list[Flag] = []
    if listing.price is None or listing.mrp is None:
        return flags
    if listing.price > listing.mrp:
        flags.append(Flag(
            rule_id="PRC-001", category=FlagCategory.pricing, severity=Severity.high, field="price",
            explanation="Selling price is above the stated MRP, which is not allowed under Legal Metrology rules.",
            evidence=f"price={listing.price:g}, mrp={listing.mrp:g}",
            seller_question="Why is the selling price higher than the printed MRP?", sources=[listing.source]))
    disc = (listing.mrp - listing.price) / listing.mrp * 100
    if disc > p["max_plausible_discount_pct"]:
        flags.append(Flag(
            rule_id="PRC-002", category=FlagCategory.pricing, severity=Severity.medium, field="mrp",
            explanation=f"A {disc:.0f}% discount is unusually large; the MRP may be inflated.",
            evidence=f"price={listing.price:g}, mrp={listing.mrp:g}",
            seller_question="What was the price at which this was actually sold recently?", sources=[listing.source]))
    if listing.price_history:
        top = max(listing.price_history)
        if listing.mrp > top * p["mrp_vs_history_ratio"]:
            flags.append(Flag(
                rule_id="PRC-003", category=FlagCategory.pricing, severity=Severity.high, field="mrp",
                explanation="MRP is far above any price this product has actually sold at, so the 'discount' looks fake.",
                evidence=f"MRP {listing.mrp:g} vs highest observed {top:g}, median {statistics.median(listing.price_history):g}",
                seller_question="Can you show past selling prices for this product?", sources=[listing.source]))
    elif disc > 40:
        flags.append(Flag(
            rule_id="PRC-004", category=FlagCategory.pricing, severity=Severity.low, status=Status.cannot_verify,
            field="price", explanation="Large discount, but no price history was provided to verify it.",
            evidence="No price_history supplied", seller_question="Can you share this product's recent price history?",
            sources=[listing.source]))
    return flags


def merge_flags(flags: list[Flag]) -> list[Flag]:
    """One flag per (rule, field, evidence): the same issue on several listings is reported once,
    with every affected source listed. This also stops the score counting it twice."""
    merged: dict[tuple, Flag] = {}
    for f in flags:
        key = (f.rule_id, f.field, f.evidence)
        if key in merged:
            for src in f.sources:
                if src not in merged[key].sources:
                    merged[key].sources.append(src)
        else:
            merged[key] = f.model_copy(deep=True)
    out = list(merged.values())
    for f in out:
        if f.category == FlagCategory.missing:
            f.explanation = f"'{f.field}' is not stated in {', '.join(f.sources)}, but buyers normally need it."
    return out


def analyze_listings(listings: list[Listing]) -> list[Flag]:
    rules = load_rules()
    flags: list[Flag] = []
    for l in listings:
        flags += check_missing(l, rules) + check_claims(l, rules) + check_pricing(l, rules)
    flags += check_conflicts(listings)
    return merge_flags(flags)
