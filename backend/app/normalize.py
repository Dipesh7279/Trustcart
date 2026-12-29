"""Unit + price normalization and a small jargon glossary."""
from __future__ import annotations
import re
from typing import Optional
from .schemas import Quantity

# unit -> (canonical unit, factor to canonical)
_UNITS: dict[str, tuple[str, float]] = {
    "mah": ("mAh", 1.0), "ah": ("mAh", 1000.0),
    "w": ("W", 1.0), "kw": ("W", 1000.0),
    "mg": ("g", 0.001), "g": ("g", 1.0), "gm": ("g", 1.0), "kg": ("g", 1000.0),
    "ml": ("ml", 1.0), "l": ("ml", 1000.0), "ltr": ("ml", 1000.0),
    "mb": ("GB", 1 / 1024), "gb": ("GB", 1.0), "tb": ("GB", 1024.0),
    "mp": ("MP", 1.0), "hz": ("Hz", 1.0),
}
_QTY = re.compile(r"(\d+(?:[.,]\d+)?)\s*([a-zA-Z]+)")
_PRICE = re.compile(r"(\d[\d,]*(?:\.\d+)?)")

GLOSSARY = {
    "mah": "Battery capacity. Higher means longer use between charges.",
    "spf": "Sun Protection Factor: how long skin is shielded from UVB burn.",
    "paraben": "A preservative family; some people prefer to avoid it.",
    "bis": "Bureau of Indian Standards mark for mandatory-certified goods.",
    "fssai": "Food Safety and Standards Authority of India licence number.",
    "mrp": "Maximum Retail Price printed on the pack; legal upper limit in India.",
    "sodium lauryl sulfate": "A foaming cleanser that can irritate sensitive skin.",
    "e330": "Citric acid, a common acidity regulator.",
}


def parse_quantity(text: str) -> Optional[Quantity]:
    """'5,000 mAh' -> Quantity(5000, 'mAh'); '1.5 kg' -> Quantity(1500, 'g')."""
    for num, unit in _QTY.findall(text or ""):
        key = unit.lower()
        if key in _UNITS:
            canon, factor = _UNITS[key]
            val = float(num.replace(",", "")) * factor
            return Quantity(value=round(val, 4), unit=canon, raw=text.strip())
    return None


def parse_price(text: str | float | int | None) -> Optional[float]:
    if text is None:
        return None
    if isinstance(text, (int, float)):
        return float(text)
    m = _PRICE.search(text)
    return float(m.group(1).replace(",", "")) if m else None


def explain_term(term: str) -> Optional[str]:
    return GLOSSARY.get(term.strip().lower())
