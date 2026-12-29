"""Pydantic schemas shared by rules engine, API and evaluation."""
from __future__ import annotations
from enum import Enum
from typing import Any, Optional
from pydantic import BaseModel, Field


class Severity(str, Enum):
    low = "low"
    medium = "medium"
    high = "high"


class FlagCategory(str, Enum):
    missing = "missing_info"
    inconsistency = "inconsistency"
    claim = "misleading_claim"
    pricing = "pricing"


class Status(str, Enum):
    flagged = "flagged"
    cannot_verify = "cannot_verify"


class Quantity(BaseModel):
    value: float
    unit: str            # canonical unit, e.g. "mAh", "g", "ml", "GB", "W"
    raw: str = ""        # original text, kept for evidence


class Listing(BaseModel):
    source: str                      # e.g. "amazon.in", "manufacturer", "user_paste"
    brand: Optional[str] = None
    model: Optional[str] = None
    category: str                    # food|cosmetics|electronics|healthcare|household
    title: Optional[str] = None
    price: Optional[float] = None
    mrp: Optional[float] = None
    specs: dict[str, Any] = Field(default_factory=dict)
    ingredients: list[str] = Field(default_factory=list)
    certifications: list[str] = Field(default_factory=list)
    warranty: Optional[str] = None
    expiry_or_shelf_life: Optional[str] = None
    country_of_origin: Optional[str] = None
    return_policy: Optional[str] = None
    seller: Optional[str] = None
    claims: list[str] = Field(default_factory=list)
    price_history: list[float] = Field(default_factory=list)


class Flag(BaseModel):
    rule_id: str
    category: FlagCategory
    severity: Severity
    status: Status = Status.flagged
    field: Optional[str] = None
    explanation: str                 # plain-language
    evidence: str                    # snippet / rule source; never empty
    seller_question: str
    sources: list[str] = Field(default_factory=list)


class ScoreBreakdown(BaseModel):
    completeness: float
    consistency: float
    claim_credibility: float
    pricing_fairness: float
    total: float
    formula: str
    penalties: list[dict[str, Any]] = Field(default_factory=list)  # what moved the score


class Analysis(BaseModel):
    flags: list[Flag]
    score: ScoreBreakdown
