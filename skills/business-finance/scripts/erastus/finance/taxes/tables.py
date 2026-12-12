"""Tax Table, Tax Computation Worksheet and EIC Table, computed the way the IRS prints them.

tests/test_tables.py checks these functions against every row printed in the 2025 i1040 Tax
Table and the 2025 EIC Table, so a wrong bracket or a wrong band edge fails a test.
"""

from __future__ import annotations

from decimal import Decimal

from erastus.core.money import D, whole


def bracket_tax(income, brackets) -> Decimal:
    """Exact tax on income from [upper, rate] brackets (upper 0 means no limit)."""
    income = D(income)
    tax = Decimal(0)
    lower = Decimal(0)
    for upper, rate in brackets:
        top = income if upper == 0 else min(income, D(upper))
        if top > lower:
            tax += (top - lower) * D(rate)
        if upper == 0 or income <= upper:
            break
        lower = D(upper)
    return tax


def table_row(income: int) -> tuple[int, int]:
    """The Tax Table row [at least, less than] that holds a taxable income under $100,000."""
    if income < 5:
        return 0, 5
    if income < 15:
        return 5, 15
    if income < 25:
        return 15, 25
    if income < 3000:
        lo = (income // 25) * 25
        return lo, lo + 25
    lo = (income // 50) * 50
    return lo, lo + 50


def tax_on(taxable_income: int, status: str, fed: dict) -> int:
    """1040 line 16 for ordinary income: Tax Table under $100,000, else the Tax Computation Worksheet."""
    ti = int(taxable_income)
    if ti <= 0:
        return 0
    brackets = fed["brackets"][status]
    if ti < fed["tax_table"]["limit"]:
        lo, hi = table_row(ti)
        if lo == 0:
            return 0
        return whole(bracket_tax(D(lo + hi) / 2, brackets))
    return whole(bracket_tax(ti, brackets))


def eic_band(income: int) -> tuple[int, int]:
    """EIC Table bands: $1 to $50, then $50 wide."""
    if income < 50:
        return 1, 50
    lo = (income // 50) * 50
    return lo, lo + 50


def eic_formula(amount, kids: int, mfj: bool, eic: dict) -> Decimal:
    k = min(kids, 3)
    amount = D(amount)
    credit = min(amount * D(eic["rate_in"][k]), D(eic["max_credit"][k]))
    start = D((eic["phase_start_mfj"] if mfj else eic["phase_start"])[k])
    if amount > start:
        credit = min(credit, D(eic["max_credit"][k]) - (amount - start) * D(eic["rate_out"][k]))
    return max(credit, Decimal(0))


def eic_table(income: int, kids: int, mfj: bool, eic: dict) -> int:
    """The EIC Table amount for an earned income or AGI figure (Pub 596 / i1040 EIC Table)."""
    income = int(income)
    if income <= 0:
        return 0
    lo, hi = eic_band(income)
    k = min(kids, 3)
    start = (eic["phase_start_mfj"] if mfj else eic["phase_start"])[k]
    if lo <= eic["earned_cap"][k] < hi or lo < start < hi:
        # A band holding the end of the phase-in or the start of the phase-out prints the
        # maximum credit, not the midpoint value.
        return int(eic["max_credit"][k])
    return whole(eic_formula(D(lo + hi) / 2, kids, mfj, eic))
