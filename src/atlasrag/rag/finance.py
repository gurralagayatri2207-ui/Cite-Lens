"""Deterministic financial arithmetic. The LLM never does the math: it may only name operands."""
from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation


def parse_amount(s: str) -> Decimal:
    """'$(1,577)' -> Decimal('-1577'); '12.5%' -> Decimal('12.5')."""
    t = s.strip()
    neg = t.startswith("(") and t.endswith(")") or t.startswith("-") or "(" in t and ")" in t
    digits = re.sub(r"[^0-9.]", "", t)
    if not digits or digits == ".":
        raise ValueError(f"no number in {s!r}")
    try:
        v = Decimal(digits)
    except InvalidOperation as exc:
        raise ValueError(f"bad number {s!r}") from exc
    return -v if neg else v


def pct_change(old: Decimal, new: Decimal) -> Decimal:
    if old == 0:
        raise ZeroDivisionError("base is zero")
    return ((new - old) / abs(old) * 100).quantize(Decimal("0.01"))


def ratio(numerator: Decimal, denominator: Decimal, places: int = 2) -> Decimal:
    if denominator == 0:
        raise ZeroDivisionError("denominator is zero")
    return (numerator / denominator).quantize(Decimal(1).scaleb(-places))


def margin_pct(profit: Decimal, revenue: Decimal) -> Decimal:
    return (ratio(profit, revenue, 6) * 100).quantize(Decimal("0.01"))


def number_in_sources(value: Decimal, sources: list[str]) -> bool:
    """True if |value| appears (comma/paren-insensitive) in any source text."""
    targets = {f"{abs(value):,.0f}", f"{abs(value):,.1f}", f"{abs(value):,.2f}",
               f"{abs(value):.0f}", f"{abs(value)}"}
    flat = [s.replace(" ", "") for s in sources]
    return any(t in s for t in targets for s in flat)
