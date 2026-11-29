#!/usr/bin/env python3
"""Deterministic business finance and procurement calculator for Homobonus.

Uses Python standard library only. Supports human-readable output and --json.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from typing import Any


def _require_positive(value: float, name: str) -> float:
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be a finite number greater than 0 (got {value})")
    return value


def _require_non_negative(value: float, name: str) -> float:
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be a finite number >= 0 (got {value})")
    return value


def _require_ratio(value: float, name: str, *, allow_zero: bool = True, allow_one: bool = True) -> float:
    if not math.isfinite(value):
        raise ValueError(f"{name} must be finite (got {value})")
    low_ok = value >= 0 if allow_zero else value > 0
    high_ok = value <= 1 if allow_one else value < 1
    if not (low_ok and high_ok):
        bounds = f"{'[' if allow_zero else '('}0, 1{']' if allow_one else ')'}"
        raise ValueError(f"{name} must be in {bounds} as a decimal ratio (got {value})")
    return value


def calc_margin(price: float, cost: float) -> dict[str, Any]:
    price = _require_positive(price, "price")
    cost = _require_non_negative(cost, "cost")
    gross_profit = price - cost
    gross_margin_pct = (gross_profit / price) * 100.0
    markup_pct = (gross_profit / cost) * 100.0 if cost > 0 else None
    return {
        "command": "margin",
        "inputs": {"price": price, "cost": cost},
        "gross_profit": round(gross_profit, 4),
        "gross_margin_pct": round(gross_margin_pct, 2),
        "markup_pct": round(markup_pct, 2) if markup_pct is not None else None,
        "profitable": gross_profit > 0,
    }


def calc_breakeven(fixed_costs: float, price: float, variable_cost: float) -> dict[str, Any]:
    fixed_costs = _require_non_negative(fixed_costs, "fixed_costs")
    price = _require_positive(price, "price")
    variable_cost = _require_non_negative(variable_cost, "variable_cost")
    contribution_margin = price - variable_cost
    if contribution_margin <= 0:
        raise ValueError(
            "price must exceed variable_cost to achieve positive contribution margin "
            f"(price={price}, variable_cost={variable_cost})"
        )
    contribution_margin_ratio = contribution_margin / price
    breakeven_units_exact = fixed_costs / contribution_margin
    breakeven_units_whole = math.ceil(breakeven_units_exact)
    breakeven_revenue = breakeven_units_exact * price
    return {
        "command": "breakeven",
        "inputs": {
            "fixed_costs": fixed_costs,
            "price": price,
            "variable_cost": variable_cost,
        },
        "contribution_margin_per_unit": round(contribution_margin, 4),
        "contribution_margin_pct": round(contribution_margin_ratio * 100.0, 2),
        "breakeven_units_exact": round(breakeven_units_exact, 4),
        "breakeven_units_whole": breakeven_units_whole,
        "breakeven_revenue": round(breakeven_revenue, 2),
    }


def calc_runway(cash: float, monthly_revenue: float, monthly_expenses: float) -> dict[str, Any]:
    cash = _require_non_negative(cash, "cash")
    monthly_revenue = _require_non_negative(monthly_revenue, "monthly_revenue")
    monthly_expenses = _require_non_negative(monthly_expenses, "monthly_expenses")
    net_monthly_cash_flow = monthly_revenue - monthly_expenses
    if net_monthly_cash_flow >= 0:
        return {
            "command": "runway",
            "inputs": {
                "cash": cash,
                "monthly_revenue": monthly_revenue,
                "monthly_expenses": monthly_expenses,
            },
            "net_monthly_burn": 0.0,
            "net_monthly_surplus": round(net_monthly_cash_flow, 2),
            "runway_months": None,
            "status": "cash_flow_positive_or_breakeven",
        }
    net_burn = -net_monthly_cash_flow
    runway_months = cash / net_burn
    return {
        "command": "runway",
        "inputs": {
            "cash": cash,
            "monthly_revenue": monthly_revenue,
            "monthly_expenses": monthly_expenses,
        },
        "net_monthly_burn": round(net_burn, 2),
        "net_monthly_surplus": 0.0,
        "runway_months": round(runway_months, 2),
        "status": "burning_cash",
    }


def calc_quote(
    hours: float,
    rate: float,
    mode: str = "fixed",
    buffer_multiplier: float = 1.2,
    passthrough: float = 0.0,
    deposit_pct: float = 0.5,
) -> dict[str, Any]:
    hours = _require_positive(hours, "hours")
    rate = _require_positive(rate, "rate")
    passthrough = _require_non_negative(passthrough, "passthrough")
    deposit_pct = _require_ratio(deposit_pct, "deposit_pct")
    if mode not in ("hourly", "fixed"):
        raise ValueError(f"mode must be 'hourly' or 'fixed' (got {mode!r})")
    if mode == "fixed":
        buffer_multiplier = _require_positive(buffer_multiplier, "buffer_multiplier")
        if buffer_multiplier < 1.0:
            raise ValueError(f"buffer_multiplier for fixed mode should be >= 1.0 (got {buffer_multiplier})")
        applied_buffer = buffer_multiplier
    else:
        applied_buffer = 1.0

    base_labor = hours * rate
    buffered_labor = base_labor * applied_buffer
    buffer_amount = buffered_labor - base_labor
    total_quote = buffered_labor + passthrough
    deposit_due = total_quote * deposit_pct
    balance_due = total_quote - deposit_due
    return {
        "command": "quote",
        "inputs": {
            "hours": hours,
            "rate": rate,
            "mode": mode,
            "buffer_multiplier": applied_buffer,
            "passthrough": passthrough,
            "deposit_pct": deposit_pct,
        },
        "base_labor": round(base_labor, 2),
        "scope_buffer_amount": round(buffer_amount, 2),
        "labor_total": round(buffered_labor, 2),
        "passthrough": round(passthrough, 2),
        "total_quote": round(total_quote, 2),
        "deposit_due": round(deposit_due, 2),
        "remaining_milestones_total": round(balance_due, 2),
    }


def calc_unit_econ(
    arpa: float,
    gross_margin: float,
    monthly_churn: float,
    cac: float,
) -> dict[str, Any]:
    arpa = _require_positive(arpa, "arpa")
    gross_margin = _require_ratio(gross_margin, "gross_margin", allow_zero=False, allow_one=True)
    monthly_churn = _require_ratio(monthly_churn, "monthly_churn", allow_zero=False, allow_one=True)
    cac = _require_positive(cac, "cac")

    monthly_gross_profit = arpa * gross_margin
    avg_lifetime_months = 1.0 / monthly_churn
    ltv = monthly_gross_profit * avg_lifetime_months
    ltv_to_cac = ltv / cac
    payback_months = cac / monthly_gross_profit
    return {
        "command": "unit-econ",
        "inputs": {
            "arpa": arpa,
            "gross_margin": gross_margin,
            "monthly_churn": monthly_churn,
            "cac": cac,
        },
        "monthly_gross_profit_per_account": round(monthly_gross_profit, 2),
        "avg_customer_lifetime_months": round(avg_lifetime_months, 2),
        "ltv": round(ltv, 2),
        "ltv_to_cac": round(ltv_to_cac, 2),
        "cac_payback_months": round(payback_months, 2),
    }


def calc_landed_cost(
    unit_price: float,
    quantity: int,
    freight: float = 0.0,
    tariff_rate: float = 0.0,
    customs_fees: float = 0.0,
    insurance: float = 0.0,
    packaging_per_unit: float = 0.0,
    tooling: float = 0.0,
    defect_rate: float = 0.0,
    target_price: float | None = None,
) -> dict[str, Any]:
    unit_price = _require_positive(unit_price, "unit_price")
    if quantity <= 0:
        raise ValueError(f"quantity must be an integer > 0 (got {quantity})")
    freight = _require_non_negative(freight, "freight")
    tariff_rate = _require_non_negative(tariff_rate, "tariff_rate")
    if tariff_rate > 5.0:
        raise ValueError(f"tariff_rate must be a decimal ratio like 0.25 for 25% (got {tariff_rate})")
    customs_fees = _require_non_negative(customs_fees, "customs_fees")
    insurance = _require_non_negative(insurance, "insurance")
    packaging_per_unit = _require_non_negative(packaging_per_unit, "packaging_per_unit")
    tooling = _require_non_negative(tooling, "tooling")
    defect_rate = _require_ratio(defect_rate, "defect_rate", allow_zero=True, allow_one=False)

    goods_subtotal = unit_price * quantity
    packaging_total = packaging_per_unit * quantity
    duty_amount = goods_subtotal * tariff_rate
    total_batch_cost = (
        goods_subtotal
        + packaging_total
        + freight
        + duty_amount
        + customs_fees
        + insurance
        + tooling
    )
    sellable_units = quantity * (1.0 - defect_rate)
    landed_per_ordered_unit = total_batch_cost / quantity
    landed_per_sellable_unit = total_batch_cost / sellable_units

    result: dict[str, Any] = {
        "command": "landed-cost",
        "inputs": {
            "unit_price": unit_price,
            "quantity": quantity,
            "freight": freight,
            "tariff_rate": tariff_rate,
            "customs_fees": customs_fees,
            "insurance": insurance,
            "packaging_per_unit": packaging_per_unit,
            "tooling": tooling,
            "defect_rate": defect_rate,
        },
        "goods_subtotal": round(goods_subtotal, 2),
        "packaging_total": round(packaging_total, 2),
        "duty_amount": round(duty_amount, 2),
        "total_batch_cost": round(total_batch_cost, 2),
        "sellable_units": round(sellable_units, 2),
        "landed_cost_per_ordered_unit": round(landed_per_ordered_unit, 4),
        "landed_cost_per_sellable_unit": round(landed_per_sellable_unit, 4),
    }
    if target_price is not None:
        target_price = _require_positive(target_price, "target_price")
        margin_info = calc_margin(target_price, landed_per_sellable_unit)
        result["target_price"] = target_price
        result["gross_profit_per_sellable_unit"] = margin_info["gross_profit"]
        result["gross_margin_pct"] = margin_info["gross_margin_pct"]
        result["markup_pct"] = margin_info["markup_pct"]
    return result


def calc_reorder(
    daily_sales: float,
    lead_time_days: float,
    safety_stock: float | None = None,
    max_daily_sales: float | None = None,
    max_lead_time_days: float | None = None,
    on_hand: float | None = None,
) -> dict[str, Any]:
    daily_sales = _require_positive(daily_sales, "daily_sales")
    lead_time_days = _require_positive(lead_time_days, "lead_time_days")

    lead_time_demand = daily_sales * lead_time_days
    if safety_stock is not None:
        safety_stock_val = _require_non_negative(safety_stock, "safety_stock")
        safety_method = "explicit"
    elif max_daily_sales is not None or max_lead_time_days is not None:
        max_sales = _require_positive(
            max_daily_sales if max_daily_sales is not None else daily_sales,
            "max_daily_sales",
        )
        max_lead = _require_positive(
            max_lead_time_days if max_lead_time_days is not None else lead_time_days,
            "max_lead_time_days",
        )
        if max_sales < daily_sales:
            raise ValueError("max_daily_sales must be >= daily_sales")
        if max_lead < lead_time_days:
            raise ValueError("max_lead_time_days must be >= lead_time_days")
        safety_stock_val = (max_sales * max_lead) - lead_time_demand
        safety_method = "max_minus_average"
    else:
        safety_stock_val = 0.0
        safety_method = "none"

    reorder_point = lead_time_demand + safety_stock_val
    result: dict[str, Any] = {
        "command": "reorder",
        "inputs": {
            "daily_sales": daily_sales,
            "lead_time_days": lead_time_days,
            "safety_method": safety_method,
        },
        "lead_time_demand": round(lead_time_demand, 2),
        "safety_stock": round(safety_stock_val, 2),
        "reorder_point_units": math.ceil(reorder_point),
        "reorder_point_exact": round(reorder_point, 2),
    }
    if on_hand is not None:
        on_hand = _require_non_negative(on_hand, "on_hand")
        days_of_supply = on_hand / daily_sales
        result["on_hand"] = on_hand
        result["days_of_supply"] = round(days_of_supply, 2)
        result["reorder_now"] = on_hand <= reorder_point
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
    p_margin.add_argument("--price", type=float, required=True, help="Selling price per unit")
    p_margin.add_argument("--cost", type=float, required=True, help="Cost per unit")

    p_be = sub.add_parser("breakeven", parents=[common], help="Calculate break-even units and revenue")
    p_be.add_argument("--fixed-costs", type=float, required=True, help="Fixed costs for the period")
    p_be.add_argument("--price", type=float, required=True, help="Selling price per unit")
    p_be.add_argument("--variable-cost", type=float, required=True, help="Variable cost per unit")

    p_run = sub.add_parser("runway", parents=[common], help="Calculate monthly burn and cash runway")
    p_run.add_argument("--cash", type=float, required=True, help="Current unrestricted cash balance")
    p_run.add_argument("--monthly-revenue", type=float, required=True, help="Average monthly cash revenue")
    p_run.add_argument("--monthly-expenses", type=float, required=True, help="Average monthly cash expenses")

    p_quote = sub.add_parser("quote", parents=[common], help="Calculate hourly or fixed-fee service quote")
    p_quote.add_argument("--hours", type=float, required=True, help="Estimated hours")
    p_quote.add_argument("--rate", type=float, required=True, help="Hourly rate")
    p_quote.add_argument("--mode", choices=["hourly", "fixed"], default="fixed", help="Pricing mode")
    p_quote.add_argument("--buffer", type=float, default=1.2, help="Scope buffer multiplier for fixed quotes")
    p_quote.add_argument("--passthrough", type=float, default=0.0, help="At-cost pass-through expenses")
    p_quote.add_argument("--deposit-pct", type=float, default=0.5, help="Upfront deposit share (0 to 1)")

    p_ue = sub.add_parser("unit-econ", parents=[common], help="Calculate LTV, LTV:CAC, and CAC payback")
    p_ue.add_argument("--arpa", type=float, required=True, help="Monthly average revenue per account")
    p_ue.add_argument("--gross-margin", type=float, required=True, help="Gross margin ratio (e.g., 0.80)")
    p_ue.add_argument("--monthly-churn", type=float, required=True, help="Monthly logo/revenue churn ratio (e.g., 0.03)")
    p_ue.add_argument("--cac", type=float, required=True, help="Customer acquisition cost")

    p_lc = sub.add_parser("landed-cost", parents=[common], help="Calculate total and per-unit landed cost")
    p_lc.add_argument("--unit-price", type=float, required=True, help="Factory unit price (EXW/FOB)")
    p_lc.add_argument("--quantity", type=int, required=True, help="Order quantity")
    p_lc.add_argument("--freight", type=float, default=0.0, help="Total shipping/freight cost")
    p_lc.add_argument("--tariff-rate", type=float, default=0.0, help="Import duty rate as decimal (e.g., 0.15)")
    p_lc.add_argument("--customs-fees", type=float, default=0.0, help="Broker, MPF, HMF, and drayage fees")
    p_lc.add_argument("--insurance", type=float, default=0.0, help="Marine/transit insurance cost")
    p_lc.add_argument("--packaging-per-unit", type=float, default=0.0, help="Packaging/labeling cost per unit")
    p_lc.add_argument("--tooling", type=float, default=0.0, help="Amortized tooling or NRE allocated to batch")
    p_lc.add_argument("--defect-rate", type=float, default=0.0, help="Expected unsellable defect/shrinkage ratio (0 to <1)")
    p_lc.add_argument("--target-price", type=float, default=None, help="Optional target selling price to check margin")

    p_ro = sub.add_parser("reorder", parents=[common], help="Calculate safety stock and reorder point")
    p_ro.add_argument("--daily-sales", type=float, required=True, help="Average units sold per day")
    p_ro.add_argument("--lead-time-days", type=float, required=True, help="Average replenishment lead time in days")
    p_ro.add_argument("--safety-stock", type=float, default=None, help="Explicit safety stock units")
    p_ro.add_argument("--max-daily-sales", type=float, default=None, help="Peak daily sales for safety stock formula")
    p_ro.add_argument("--max-lead-time-days", type=float, default=None, help="Worst-case lead time in days")
    p_ro.add_argument("--on-hand", type=float, default=None, help="Current sellable units on hand")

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
