#!/usr/bin/env python3
"""Deterministic business finance and procurement calculator for Homobonus.

Uses Python standard library only with exact decimal.Decimal arithmetic.
Supports human-readable output and --json.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from decimal import Decimal, InvalidOperation, ROUND_CEILING, ROUND_HALF_UP
from typing import Any

NumericInput = Decimal | int | float | str

ZERO = Decimal("0")
ONE = Decimal("1")
HUNDRED = Decimal("100")


def _to_decimal(value: NumericInput, name: str) -> Decimal:
    if isinstance(value, bool):
        raise ValueError(f"{name} must be a finite number (got {value!r})")
    if isinstance(value, Decimal):
        dec = value
    elif isinstance(value, int):
        dec = Decimal(value)
    elif isinstance(value, str):
        try:
            dec = Decimal(value.strip())
        except InvalidOperation as exc:
            raise ValueError(f"{name} must be a valid decimal number (got {value!r})") from exc
    elif isinstance(value, float):
        if not math.isfinite(value):
            raise ValueError(f"{name} must be a finite number (got {value})")
        dec = Decimal(str(value))
    else:
        raise ValueError(f"{name} must be a finite number (got {value!r})")
    if not dec.is_finite():
        raise ValueError(f"{name} must be a finite number (got {value})")
    return dec


def _cli_decimal(raw: str) -> Decimal:
    try:
        dec = Decimal(raw.strip())
    except InvalidOperation as exc:
        raise argparse.ArgumentTypeError(f"invalid decimal value: {raw!r}") from exc
    if not dec.is_finite():
        raise argparse.ArgumentTypeError(f"value must be finite: {raw!r}")
    return dec


def _quantize(value: Decimal, places: int) -> Decimal:
    exp = Decimal(10) ** -places
    rounded = value.quantize(exp, rounding=ROUND_HALF_UP)
    return ZERO.quantize(exp) if rounded == ZERO else rounded


def _out_float(value: Decimal, places: int) -> float:
    return float(_quantize(value, places))


def _ceil_int(value: Decimal) -> int:
    return int(value.to_integral_value(rounding=ROUND_CEILING))


def _require_positive(value: NumericInput, name: str) -> Decimal:
    dec = _to_decimal(value, name)
    if dec <= ZERO:
        raise ValueError(f"{name} must be a finite number greater than 0 (got {value})")
    return dec


def _require_non_negative(value: NumericInput, name: str) -> Decimal:
    dec = _to_decimal(value, name)
    if dec < ZERO:
        raise ValueError(f"{name} must be a finite number >= 0 (got {value})")
    return dec


def _require_ratio(
    value: NumericInput,
    name: str,
    *,
    allow_zero: bool = True,
    allow_one: bool = True,
) -> Decimal:
    dec = _to_decimal(value, name)
    low_ok = dec >= ZERO if allow_zero else dec > ZERO
    high_ok = dec <= ONE if allow_one else dec < ONE
    if not (low_ok and high_ok):
        bounds = f"{'[' if allow_zero else '('}0, 1{']' if allow_one else ')'}"
        raise ValueError(f"{name} must be in {bounds} as a decimal ratio (got {value})")
    return dec


def calc_margin(price: NumericInput, cost: NumericInput) -> dict[str, Any]:
    price_d = _require_positive(price, "price")
    cost_d = _require_non_negative(cost, "cost")
    gross_profit = price_d - cost_d
    gross_margin_pct = (gross_profit / price_d) * HUNDRED
    markup_pct = (gross_profit / cost_d) * HUNDRED if cost_d > ZERO else None
    return {
        "command": "margin",
        "inputs": {"price": float(price_d), "cost": float(cost_d)},
        "gross_profit": _out_float(gross_profit, 4),
        "gross_margin_pct": _out_float(gross_margin_pct, 2),
        "markup_pct": _out_float(markup_pct, 2) if markup_pct is not None else None,
        "profitable": gross_profit > ZERO,
    }


def calc_breakeven(
    fixed_costs: NumericInput,
    price: NumericInput,
    variable_cost: NumericInput,
) -> dict[str, Any]:
    fixed_d = _require_non_negative(fixed_costs, "fixed_costs")
    price_d = _require_positive(price, "price")
    var_d = _require_non_negative(variable_cost, "variable_cost")
    contribution_margin = price_d - var_d
    if contribution_margin <= ZERO:
        raise ValueError(
            "price must exceed variable_cost to achieve positive contribution margin "
            f"(price={price_d}, variable_cost={var_d})"
        )
    contribution_margin_ratio = contribution_margin / price_d
    breakeven_units_exact = fixed_d / contribution_margin
    breakeven_units_whole = _ceil_int(breakeven_units_exact)
    breakeven_revenue = breakeven_units_exact * price_d
    return {
        "command": "breakeven",
        "inputs": {
            "fixed_costs": float(fixed_d),
            "price": float(price_d),
            "variable_cost": float(var_d),
        },
        "contribution_margin_per_unit": _out_float(contribution_margin, 4),
        "contribution_margin_pct": _out_float(contribution_margin_ratio * HUNDRED, 2),
        "breakeven_units_exact": _out_float(breakeven_units_exact, 4),
        "breakeven_units_whole": breakeven_units_whole,
        "breakeven_revenue": _out_float(breakeven_revenue, 2),
    }


def calc_runway(
    cash: NumericInput,
    monthly_revenue: NumericInput,
    monthly_expenses: NumericInput,
) -> dict[str, Any]:
    cash_d = _require_non_negative(cash, "cash")
    rev_d = _require_non_negative(monthly_revenue, "monthly_revenue")
    exp_d = _require_non_negative(monthly_expenses, "monthly_expenses")
    net_monthly_cash_flow = rev_d - exp_d
    if net_monthly_cash_flow >= ZERO:
        return {
            "command": "runway",
            "inputs": {
                "cash": float(cash_d),
                "monthly_revenue": float(rev_d),
                "monthly_expenses": float(exp_d),
            },
            "net_monthly_burn": 0.0,
            "net_monthly_surplus": _out_float(net_monthly_cash_flow, 2),
            "runway_months": None,
            "status": "cash_flow_positive_or_breakeven",
        }
    net_burn = -net_monthly_cash_flow
    runway_months = cash_d / net_burn
    return {
        "command": "runway",
        "inputs": {
            "cash": float(cash_d),
            "monthly_revenue": float(rev_d),
            "monthly_expenses": float(exp_d),
        },
        "net_monthly_burn": _out_float(net_burn, 2),
        "net_monthly_surplus": 0.0,
        "runway_months": _out_float(runway_months, 2),
        "status": "burning_cash",
    }


def calc_quote(
    hours: NumericInput,
    rate: NumericInput,
    mode: str = "fixed",
    buffer_multiplier: NumericInput = Decimal("1.2"),
    passthrough: NumericInput = ZERO,
    deposit_pct: NumericInput = Decimal("0.5"),
) -> dict[str, Any]:
    hours_d = _require_positive(hours, "hours")
    rate_d = _require_positive(rate, "rate")
    passthrough_d = _require_non_negative(passthrough, "passthrough")
    deposit_pct_d = _require_ratio(deposit_pct, "deposit_pct")
    if mode not in ("hourly", "fixed"):
        raise ValueError(f"mode must be 'hourly' or 'fixed' (got {mode!r})")
    if mode == "fixed":
        applied_buffer = _require_positive(buffer_multiplier, "buffer_multiplier")
        if applied_buffer < ONE:
            raise ValueError(f"buffer_multiplier for fixed mode should be >= 1.0 (got {applied_buffer})")
    else:
        applied_buffer = ONE

    base_labor_rounded = _quantize(hours_d * rate_d, 2)
    labor_total_rounded = _quantize(hours_d * rate_d * applied_buffer, 2)
    scope_buffer_amount = labor_total_rounded - base_labor_rounded
    passthrough_rounded = _quantize(passthrough_d, 2)
    total_quote_rounded = labor_total_rounded + passthrough_rounded
    deposit_due_rounded = _quantize(total_quote_rounded * deposit_pct_d, 2)
    remaining_milestones_total = total_quote_rounded - deposit_due_rounded
    return {
        "command": "quote",
        "inputs": {
            "hours": float(hours_d),
            "rate": float(rate_d),
            "mode": mode,
            "buffer_multiplier": float(applied_buffer),
            "passthrough": float(passthrough_d),
            "deposit_pct": float(deposit_pct_d),
        },
        "base_labor": float(base_labor_rounded),
        "scope_buffer_amount": float(scope_buffer_amount),
        "labor_total": float(labor_total_rounded),
        "passthrough": float(passthrough_rounded),
        "total_quote": float(total_quote_rounded),
        "deposit_due": float(deposit_due_rounded),
        "remaining_milestones_total": float(remaining_milestones_total),
    }


def calc_unit_econ(
    arpa: NumericInput,
    gross_margin: NumericInput,
    monthly_churn: NumericInput,
    cac: NumericInput,
) -> dict[str, Any]:
    arpa_d = _require_positive(arpa, "arpa")
    gm_d = _require_ratio(gross_margin, "gross_margin", allow_zero=False, allow_one=True)
    churn_d = _require_ratio(monthly_churn, "monthly_churn", allow_zero=False, allow_one=True)
    cac_d = _require_positive(cac, "cac")

    monthly_gross_profit = arpa_d * gm_d
    avg_lifetime_months = ONE / churn_d
    ltv = monthly_gross_profit / churn_d
    ltv_to_cac = ltv / cac_d
    payback_months = cac_d / monthly_gross_profit
    return {
        "command": "unit-econ",
        "inputs": {
            "arpa": float(arpa_d),
            "gross_margin": float(gm_d),
            "monthly_churn": float(churn_d),
            "cac": float(cac_d),
        },
        "monthly_gross_profit_per_account": _out_float(monthly_gross_profit, 2),
        "avg_customer_lifetime_months": _out_float(avg_lifetime_months, 2),
        "ltv": _out_float(ltv, 2),
        "ltv_to_cac": _out_float(ltv_to_cac, 2),
        "cac_payback_months": _out_float(payback_months, 2),
    }


def calc_landed_cost(
    unit_price: NumericInput,
    quantity: int,
    freight: NumericInput = ZERO,
    tariff_rate: NumericInput = ZERO,
    customs_fees: NumericInput = ZERO,
    insurance: NumericInput = ZERO,
    packaging_per_unit: NumericInput = ZERO,
    tooling: NumericInput = ZERO,
    defect_rate: NumericInput = ZERO,
    target_price: NumericInput | None = None,
) -> dict[str, Any]:
    unit_price_d = _require_positive(unit_price, "unit_price")
    if isinstance(quantity, bool) or not isinstance(quantity, int) or quantity <= 0:
        raise ValueError(f"quantity must be an integer > 0 (got {quantity})")
    qty_d = Decimal(quantity)
    freight_d = _require_non_negative(freight, "freight")
    tariff_d = _require_non_negative(tariff_rate, "tariff_rate")
    if tariff_d > Decimal("5"):
        raise ValueError(f"tariff_rate must be a decimal ratio like 0.25 for 25% (got {tariff_rate})")
    customs_d = _require_non_negative(customs_fees, "customs_fees")
    insurance_d = _require_non_negative(insurance, "insurance")
    pkg_d = _require_non_negative(packaging_per_unit, "packaging_per_unit")
    tooling_d = _require_non_negative(tooling, "tooling")
    defect_d = _require_ratio(defect_rate, "defect_rate", allow_zero=True, allow_one=False)

    goods_subtotal = unit_price_d * qty_d
    packaging_total = pkg_d * qty_d
    duty_amount = goods_subtotal * tariff_d
    total_batch_cost = (
        goods_subtotal
        + packaging_total
        + freight_d
        + duty_amount
        + customs_d
        + insurance_d
        + tooling_d
    )
    sellable_units = qty_d * (ONE - defect_d)
    landed_per_ordered_unit = total_batch_cost / qty_d
    landed_per_sellable_unit = total_batch_cost / sellable_units

    result: dict[str, Any] = {
        "command": "landed-cost",
        "inputs": {
            "unit_price": float(unit_price_d),
            "quantity": quantity,
            "freight": float(freight_d),
            "tariff_rate": float(tariff_d),
            "customs_fees": float(customs_d),
            "insurance": float(insurance_d),
            "packaging_per_unit": float(pkg_d),
            "tooling": float(tooling_d),
            "defect_rate": float(defect_d),
        },
        "goods_subtotal": _out_float(goods_subtotal, 2),
        "packaging_total": _out_float(packaging_total, 2),
        "duty_amount": _out_float(duty_amount, 2),
        "total_batch_cost": _out_float(total_batch_cost, 2),
        "sellable_units": _out_float(sellable_units, 2),
        "landed_cost_per_ordered_unit": _out_float(landed_per_ordered_unit, 4),
        "landed_cost_per_sellable_unit": _out_float(landed_per_sellable_unit, 4),
    }
    if target_price is not None:
        target_d = _require_positive(target_price, "target_price")
        margin_info = calc_margin(target_d, landed_per_sellable_unit)
        result["target_price"] = float(target_d)
        result["gross_profit_per_sellable_unit"] = margin_info["gross_profit"]
        result["gross_margin_pct"] = margin_info["gross_margin_pct"]
        result["markup_pct"] = margin_info["markup_pct"]
    return result


def calc_reorder(
    daily_sales: NumericInput,
    lead_time_days: NumericInput,
    safety_stock: NumericInput | None = None,
    max_daily_sales: NumericInput | None = None,
    max_lead_time_days: NumericInput | None = None,
    on_hand: NumericInput | None = None,
) -> dict[str, Any]:
    if safety_stock is not None and (max_daily_sales is not None or max_lead_time_days is not None):
        raise ValueError("cannot combine safety_stock with max_daily_sales or max_lead_time_days")

    daily_d = _require_positive(daily_sales, "daily_sales")
    lead_d = _require_positive(lead_time_days, "lead_time_days")

    lead_time_demand = daily_d * lead_d
    if safety_stock is not None:
        safety_stock_val = _require_non_negative(safety_stock, "safety_stock")
        safety_method = "explicit"
    elif max_daily_sales is not None or max_lead_time_days is not None:
        max_sales = _require_positive(
            max_daily_sales if max_daily_sales is not None else daily_d,
            "max_daily_sales",
        )
        max_lead = _require_positive(
            max_lead_time_days if max_lead_time_days is not None else lead_d,
            "max_lead_time_days",
        )
        if max_sales < daily_d:
            raise ValueError("max_daily_sales must be >= daily_sales")
        if max_lead < lead_d:
            raise ValueError("max_lead_time_days must be >= lead_time_days")
        safety_stock_val = (max_sales * max_lead) - lead_time_demand
        safety_method = "max_minus_average"
    else:
        safety_stock_val = ZERO
        safety_method = "none"

    reorder_point = lead_time_demand + safety_stock_val
    result: dict[str, Any] = {
        "command": "reorder",
        "inputs": {
            "daily_sales": float(daily_d),
            "lead_time_days": float(lead_d),
            "safety_method": safety_method,
        },
        "lead_time_demand": _out_float(lead_time_demand, 2),
        "safety_stock": _out_float(safety_stock_val, 2),
        "reorder_point_units": _ceil_int(reorder_point),
        "reorder_point_exact": _out_float(reorder_point, 2),
    }
    if on_hand is not None:
        on_hand_d = _require_non_negative(on_hand, "on_hand")
        days_of_supply = on_hand_d / daily_d
        result["on_hand"] = float(on_hand_d)
        result["days_of_supply"] = _out_float(days_of_supply, 2)
        result["reorder_now"] = on_hand_d <= reorder_point
    return result


def _format_human(data: dict[str, Any]) -> str:
    lines = [f"[{data['command']}]"]
    for key, val in data.items():
        if key in ("command", "inputs"):
            continue
        lines.append(f"  {key}: {val}")
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--json", action="store_true", dest="as_json", help="Emit JSON output")

    parser = argparse.ArgumentParser(
        prog="biz_calc.py",
        description="Deterministic business finance and procurement calculator.",
    )
    parser.add_argument("--json", action="store_true", dest="global_json", help="Emit JSON output")
    sub = parser.add_subparsers(dest="subcommand", required=True)

    p_margin = sub.add_parser("margin", parents=[common], help="Calculate gross profit, margin, and markup")
    p_margin.add_argument("--price", type=_cli_decimal, required=True, help="Selling price per unit")
    p_margin.add_argument("--cost", type=_cli_decimal, required=True, help="Cost per unit")

    p_be = sub.add_parser("breakeven", parents=[common], help="Calculate break-even units and revenue")
    p_be.add_argument("--fixed-costs", type=_cli_decimal, required=True, help="Fixed costs for the period")
    p_be.add_argument("--price", type=_cli_decimal, required=True, help="Selling price per unit")
    p_be.add_argument("--variable-cost", type=_cli_decimal, required=True, help="Variable cost per unit")

    p_run = sub.add_parser("runway", parents=[common], help="Calculate monthly burn and cash runway")
    p_run.add_argument("--cash", type=_cli_decimal, required=True, help="Current unrestricted cash balance")
    p_run.add_argument("--monthly-revenue", type=_cli_decimal, required=True, help="Average monthly cash revenue")
    p_run.add_argument("--monthly-expenses", type=_cli_decimal, required=True, help="Average monthly cash expenses")

    p_quote = sub.add_parser("quote", parents=[common], help="Calculate hourly or fixed-fee service quote")
    p_quote.add_argument("--hours", type=_cli_decimal, required=True, help="Estimated hours")
    p_quote.add_argument("--rate", type=_cli_decimal, required=True, help="Hourly rate")
    p_quote.add_argument("--mode", choices=["hourly", "fixed"], default="fixed", help="Pricing mode")
    p_quote.add_argument("--buffer", type=_cli_decimal, default=Decimal("1.2"), help="Scope buffer multiplier for fixed quotes")
    p_quote.add_argument("--passthrough", type=_cli_decimal, default=ZERO, help="At-cost pass-through expenses")
    p_quote.add_argument("--deposit-pct", type=_cli_decimal, default=Decimal("0.5"), help="Upfront deposit share (0 to 1)")

    p_ue = sub.add_parser("unit-econ", parents=[common], help="Calculate LTV, LTV:CAC, and CAC payback")
    p_ue.add_argument("--arpa", type=_cli_decimal, required=True, help="Monthly average revenue per account")
    p_ue.add_argument("--gross-margin", type=_cli_decimal, required=True, help="Gross margin ratio (e.g., 0.80)")
    p_ue.add_argument("--monthly-churn", type=_cli_decimal, required=True, help="Monthly logo/revenue churn ratio (e.g., 0.03)")
    p_ue.add_argument("--cac", type=_cli_decimal, required=True, help="Customer acquisition cost")

    p_lc = sub.add_parser("landed-cost", parents=[common], help="Calculate total and per-unit landed cost")
    p_lc.add_argument("--unit-price", type=_cli_decimal, required=True, help="Factory unit price (EXW/FOB)")
    p_lc.add_argument("--quantity", type=int, required=True, help="Order quantity")
    p_lc.add_argument("--freight", type=_cli_decimal, default=ZERO, help="Total shipping/freight cost")
    p_lc.add_argument("--tariff-rate", type=_cli_decimal, default=ZERO, help="Import duty rate as decimal (e.g., 0.15)")
    p_lc.add_argument("--customs-fees", type=_cli_decimal, default=ZERO, help="Broker, MPF, HMF, and drayage fees")
    p_lc.add_argument("--insurance", type=_cli_decimal, default=ZERO, help="Marine/transit insurance cost")
    p_lc.add_argument("--packaging-per-unit", type=_cli_decimal, default=ZERO, help="Packaging/labeling cost per unit")
    p_lc.add_argument("--tooling", type=_cli_decimal, default=ZERO, help="Amortized tooling or NRE allocated to batch")
    p_lc.add_argument("--defect-rate", type=_cli_decimal, default=ZERO, help="Expected unsellable defect/shrinkage ratio (0 to <1)")
    p_lc.add_argument("--target-price", type=_cli_decimal, default=None, help="Optional target selling price to check margin")

    p_ro = sub.add_parser("reorder", parents=[common], help="Calculate safety stock and reorder point")
    p_ro.add_argument("--daily-sales", type=_cli_decimal, required=True, help="Average units sold per day")
    p_ro.add_argument("--lead-time-days", type=_cli_decimal, required=True, help="Average replenishment lead time in days")
    p_ro.add_argument("--safety-stock", type=_cli_decimal, default=None, help="Explicit safety stock units")
    p_ro.add_argument("--max-daily-sales", type=_cli_decimal, default=None, help="Peak daily sales for safety stock formula")
    p_ro.add_argument("--max-lead-time-days", type=_cli_decimal, default=None, help="Worst-case lead time in days")
    p_ro.add_argument("--on-hand", type=_cli_decimal, default=None, help="Current sellable units on hand")

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    as_json = bool(getattr(args, "global_json", False) or getattr(args, "as_json", False))

    try:
        if args.subcommand == "margin":
            result = calc_margin(args.price, args.cost)
        elif args.subcommand == "breakeven":
            result = calc_breakeven(args.fixed_costs, args.price, args.variable_cost)
        elif args.subcommand == "runway":
            result = calc_runway(args.cash, args.monthly_revenue, args.monthly_expenses)
        elif args.subcommand == "quote":
            result = calc_quote(
                hours=args.hours,
                rate=args.rate,
                mode=args.mode,
                buffer_multiplier=args.buffer,
                passthrough=args.passthrough,
                deposit_pct=args.deposit_pct,
            )
        elif args.subcommand == "unit-econ":
            result = calc_unit_econ(
                arpa=args.arpa,
                gross_margin=args.gross_margin,
                monthly_churn=args.monthly_churn,
                cac=args.cac,
            )
        elif args.subcommand == "landed-cost":
            result = calc_landed_cost(
                unit_price=args.unit_price,
                quantity=args.quantity,
                freight=args.freight,
                tariff_rate=args.tariff_rate,
                customs_fees=args.customs_fees,
                insurance=args.insurance,
                packaging_per_unit=args.packaging_per_unit,
                tooling=args.tooling,
                defect_rate=args.defect_rate,
                target_price=args.target_price,
            )
        elif args.subcommand == "reorder":
            result = calc_reorder(
                daily_sales=args.daily_sales,
                lead_time_days=args.lead_time_days,
                safety_stock=args.safety_stock,
                max_daily_sales=args.max_daily_sales,
                max_lead_time_days=args.max_lead_time_days,
                on_hand=args.on_hand,
            )
        else:
            parser.error(f"Unknown subcommand: {args.subcommand}")
            return 2
    except ValueError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2

    if as_json:
        print(json.dumps(result, indent=2, sort_keys=True))
    else:
        print(_format_human(result))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
