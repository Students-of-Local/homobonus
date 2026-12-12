"""Whole-dollar rounding the way IRS, PA DOR and DCED forms require.

i1040 "Rounding Off to Whole Dollars", PA-40 IN "Recording dollar amounts" and CLGS-32-1
instruction 7 all say the same: drop amounts under 50 cents, raise 50 to 99 cents.
"""

from decimal import ROUND_CEILING, ROUND_HALF_UP, Decimal


def D(x) -> Decimal:
    if isinstance(x, Decimal):
        return x
    if isinstance(x, float):
        return Decimal(repr(x))
    return Decimal(str(x))


def whole(x) -> int:
    """Round half up to whole dollars (negative amounts round away from zero at .50)."""
    d = D(x)
    sign = -1 if d < 0 else 1
    return sign * int(abs(d).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def ceil_to(x, step: int) -> int:
    """Raise to the next multiple of step (Schedule 8812 line 10, Schedule 1-A line 28)."""
    d = D(x) / step
    return int(d.to_integral_value(rounding=ROUND_CEILING)) * step


def ratio3(num, den) -> Decimal:
    """A phase-out ratio as a decimal rounded to at least three places (Form 8863 lines 6, 17)."""
    return (D(num) / D(den)).quantize(Decimal("0.001"), rounding=ROUND_HALF_UP)
