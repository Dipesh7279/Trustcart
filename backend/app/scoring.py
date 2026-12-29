"""Transparent 0-100 trust score. Formula is shown to users; penalties list what moved it."""
from __future__ import annotations
from .schemas import Flag, FlagCategory, ScoreBreakdown, Severity, Status

WEIGHTS = {"completeness": 0.30, "consistency": 0.25, "claim_credibility": 0.25, "pricing_fairness": 0.20}
PENALTY = {Severity.low: 8, Severity.medium: 18, Severity.high: 30}   # points off a 100 sub-score
CAT_TO_DIM = {
    FlagCategory.missing: "completeness", FlagCategory.inconsistency: "consistency",
    FlagCategory.claim: "claim_credibility", FlagCategory.pricing: "pricing_fairness",
}
FORMULA = ("total = 0.30*completeness + 0.25*consistency + 0.25*claim_credibility + 0.20*pricing_fairness; "
           "each sub-score = max(0, 100 - sum(penalty)); penalty: low 8, medium 18, high 30; "
           "'cannot verify' flags count half.")


def score(flags: list[Flag]) -> ScoreBreakdown:
    dims = {d: 100.0 for d in WEIGHTS}
    penalties = []
    for f in flags:
        p = PENALTY[f.severity] * (0.5 if f.status == Status.cannot_verify else 1.0)
        dim = CAT_TO_DIM[f.category]
        dims[dim] = max(0.0, dims[dim] - p)
        penalties.append({"rule_id": f.rule_id, "dimension": dim, "points": p})
    total = sum(dims[d] * w for d, w in WEIGHTS.items())
    return ScoreBreakdown(**dims, total=round(total, 1), formula=FORMULA, penalties=penalties)
