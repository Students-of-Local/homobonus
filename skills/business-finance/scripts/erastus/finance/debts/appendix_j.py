"""Closed-end APR by the actuarial method of Regulation Z Appendix J (12 CFR part 1026).

Paragraph references are to Appendix J unless they name 1026.22. The general equation (b)(8)
sets the present value of the advances equal to the present value of the payments, each
discounted by (1 + f i)(1 + i)^t, where t is whole unit-periods and f the fraction of a
unit-period from the zero point. The zero point is the earliest advance or payment (c)(7)(ii).
"""

from __future__ import annotations

import calendar
from datetime import date
from decimal import ROUND_HALF_UP, Decimal, localcontext
from fractions import Fraction

# Unit-period name: (months per unit, days per unit, unit-periods per year). One of the first
# two is None. (b)(5)(ii) to (iv).
UNITS = {
    "monthly": (1, None, Fraction(12)),
    "semimonthly": (Fraction(1, 2), None, Fraction(24)),
    "every_2_months": (2, None, Fraction(6)),
    "quarterly": (3, None, Fraction(4)),
    "every_6_months": (6, None, Fraction(2)),
    "yearly": (12, None, Fraction(1)),
    "weekly": (None, 7, Fraction(52)),
    "every_2_weeks": (None, 14, Fraction(26)),
    "every_4_weeks": (None, 28, Fraction(13)),
}

STEP = Decimal("0.1")  # (b)(9) step 2: I2 = I1 + .1


def _months_back(d: date, k: int) -> date:
    """The date k months before d on the same day of the month, or that month's last day
    when it is shorter (b)(3)(iv)."""
    y, m = divmod(d.year * 12 + d.month - 1 - k, 12)
    return date(y, m + 1, min(d.day, calendar.monthrange(y, m + 1)[1]))


def full_months(start: date, end: date) -> tuple[int, int]:
    """Full months measured back from the later date, then remaining days (b)(5)(ii)."""
    k = 0
    while _months_back(end, k + 1) >= start:
        k += 1
    return k, (_months_back(end, k) - start).days


def unit_periods(start: date, end: date, unit: str) -> tuple[int, Fraction]:
    """(t, f): whole unit-periods and fraction of one between two dates, (b)(5)."""
    months, days_per, _ = UNITS[unit]
    if end < start:
        raise ValueError("end date is before start date")
    if days_per is not None:  # (b)(5)(iv)
        total = (end - start).days
        return total // days_per, Fraction(total % days_per, days_per)
    if months == 1:  # (b)(5)(ii)
        k, rest = full_months(start, end)
        return k, Fraction(rest, 30)
    if months == 12:  # (b)(5)(v)
        k, rest = full_months(start, end)
        years, left_months = divmod(k, 12)
        if rest == 0:  # (b)(5)(v)(A): remaining interval is whole months
            return years, Fraction(left_months, 12)
        return years, Fraction((_months_back(end, years * 12) - start).days, 365)  # (b)(5)(v)(B)
    # (b)(5)(iii): semimonth or multiple of a month: 30 days per full month plus remaining days
    k, rest = full_months(start, end)
    total = 30 * k + rest
    per = int(30 * months)
    return total // per, Fraction(total % per, per)


def _pv(flows: list[tuple[Decimal, int, Fraction]], i: Decimal) -> Decimal:
    total = Decimal(0)
    for amount, t, f in flows:
        total += amount / ((1 + Decimal(f.numerator) / Decimal(f.denominator) * i) * (1 + i) ** t)
    return total


def present_value(flows, apr_percent, w) -> Decimal:
    """Present value of (amount, t, f) flows at an annual rate in percent; i = I / (100 w)."""
    with localcontext() as ctx:
        ctx.prec = 40
        i = Decimal(apr_percent) / (100 * Decimal(w.numerator) / Decimal(w.denominator))
        return _pv(flows, i)


def apr_actuarial(advances, payments, w: Fraction, estimate: Decimal = Decimal("12"), iterations: int = 200) -> Decimal:
    """Solve (b)(8) by the (b)(9) iteration. advances and payments are (amount, t, f) lists.

    Advances are moved to the payment side as negative payments, as (c)(7) does, so the
    iteration drives the net present value to 0. Returns the unrounded APR in percent; raises ValueError if it does not converge.
    """
    with localcontext() as ctx:
        ctx.prec = 40
        flows = list(payments) + [(-Decimal(a), t, f) for a, t, f in advances]
        I1 = Decimal(estimate)
        for _ in range(iterations):
            A1 = present_value(flows, I1, w)  # (b)(9) step 1, as payments minus advances
            A2 = present_value(flows, I1 + STEP, w)  # step 2
            if A2 == A1:
                break
            I = I1 + STEP * (0 - A1) / (A2 - A1)  # step 3: interpolate to a net value of 0
            if abs(I - I1) < Decimal("1e-12"):
                return I
            I1 = I
        raise ValueError("the APR iteration did not converge; check the amounts and dates")


def round2(apr: Decimal) -> Decimal:
    """(b)(9)(ii): the APR is correct when rounded to 2 decimals."""
    return apr.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def first_interpolation(flows, A, w, I1) -> Decimal:
    """One pass of (b)(9) steps 1 to 3, for checking against the worked example."""
    with localcontext() as ctx:
        ctx.prec = 40
        A1 = present_value(flows, I1, w)
        A2 = present_value(flows, Decimal(I1) + STEP, w)
        return Decimal(I1) + STEP * (Decimal(A) - A1) / (A2 - A1)


def series_flows(amounts: list[Decimal], t1: int, f1: Fraction, step: int = 1) -> list[tuple[Decimal, int, Fraction]]:
    """Consecutive payments one unit-period apart, the first at (t1, f1)."""
    return [(Decimal(a), t1 + k * step, f1) for k, a in enumerate(amounts)]


def single_payment(amount, payment, loan_date: date, pay_date: date) -> dict:
    """Single advance, single payment: unit-period per (b)(4)(ii), counts per (b)(5)(v) to (vii)."""
    k, rest = full_months(loan_date, pay_date)
    days = (pay_date - loan_date).days
    if k < 12:
        if rest == 0:  # (b)(5)(vi): whole months
            w, t, f = Fraction(12, k), 1, Fraction(0)
        else:  # (b)(5)(vii)
            w, t, f = Fraction(365, days), 1, Fraction(0)
    else:
        t, f = unit_periods(loan_date, pay_date, "yearly")
        w = Fraction(1)
    apr = apr_actuarial([(Decimal(amount), 0, Fraction(0))], [(Decimal(payment), t, f)], w)
    return {"apr": round2(apr), "exact": apr, "w": w, "t": t, "f": f, "days": days}


def tolerance_ok(disclosed, actual, irregular: bool) -> bool:
    """1026.22(a)(2) and (3): within 1/8 (regular) or 1/4 (irregular) of a percentage point."""
    tol = Decimal("0.25") if irregular else Decimal("0.125")
    return abs(Decimal(str(disclosed)) - Decimal(str(actual))) <= tol
