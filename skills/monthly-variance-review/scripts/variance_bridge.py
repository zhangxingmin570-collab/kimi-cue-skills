#!/usr/bin/env python3
"""Exact, dependency-free quantity/price amount bridges; reads JSON, writes stdout."""
import argparse
import json
import sys
from decimal import Decimal, InvalidOperation
from fractions import Fraction


def number(value, label):
    if isinstance(value, bool) or not isinstance(value, (str, int, Decimal)):
        raise ValueError(f"{label}: use a finite decimal number or decimal string")
    try:
        result = Decimal(value)
    except InvalidOperation as exc:
        raise ValueError(f"{label}: invalid decimal") from exc
    if not result.is_finite():
        raise ValueError(f"{label}: must be finite")
    return Fraction(result)


def period(rows, label):
    if not isinstance(rows, list) or not rows:
        raise ValueError(f"{label}: provide a nonempty item list, including zero quantities")
    result = {}
    for row in rows:
        if not isinstance(row, dict):
            raise ValueError(f"{label}: each item must be an object")
        item = row.get("id")
        if not isinstance(item, str) or not item.strip() or item in result:
            raise ValueError(f"{label}: item IDs must be nonempty and unique")
        quantity = number(row.get("quantity"), f"{label}.{item}.quantity")
        price = None if row.get("price") is None else number(row["price"], f"{label}.{item}.price")
        if quantity < 0 or (price is not None and price < 0):
            raise ValueError(f"{label}.{item}: negative quantities/credits need a separate amount bridge")
        if quantity and price is None:
            raise ValueError(f"{label}.{item}: positive quantity requires a price")
        result[item] = (quantity, price)
    return result


def amount(rows):
    return sum((q * p for q, p in rows.values() if p is not None), Fraction())


def cents(value):
    """Round an exact fraction to integer cents, halves away from zero."""
    scaled = abs(value) * 100
    whole, remainder = divmod(scaled.numerator, scaled.denominator)
    rounded = whole + (2 * remainder >= scaled.denominator)
    return -rounded if value < 0 else rounded


def display(value):
    rounded = cents(value)
    return ("-" if rounded < 0 else "") + f"{abs(rounded) // 100}.{abs(rounded) % 100:02d}"


def packed(value):
    return {"exact": str(value), "display": display(value)}


def favorability(value, kind):
    if not value:
        return "unchanged"
    if kind == "neutral":
        return "not_assessed"
    return "favorable" if (value > 0) == (kind == "revenue") else "unfavorable"


def calculate(data):
    if not isinstance(data, dict):
        raise ValueError("input must be a JSON object")
    kind = data.get("metric_kind")
    if kind not in ("revenue", "expense", "neutral"):
        raise ValueError("metric_kind must be revenue, expense or neutral")
    context = data.get("context")
    required = ("period", "comparison", "currency", "amount_unit", "quantity_unit", "basis", "source")
    if not isinstance(context, dict) or any(
        not isinstance(context.get(key), str) or not context[key].strip() for key in required
    ):
        raise ValueError("context requires nonempty strings: " + ", ".join(required))
    baseline = period(data.get("baseline"), "baseline")
    actual = period(data.get("actual"), "actual")
    b, a = amount(baseline), amount(actual)
    delta = a - b
    checked = "reported_totals" in data
    if checked:
        reported = data["reported_totals"]
        if not isinstance(reported, dict):
            raise ValueError("reported_totals must contain baseline and actual")
        for label, computed in (("baseline", b), ("actual", a)):
            supplied = number(reported.get(label), f"reported_totals.{label}")
            if supplied != computed:
                raise ValueError(f"{label}: reported total {supplied} != computed {computed}; reconcile source data first")

    q0 = sum((q for q, _ in baseline.values()), Fraction())
    q1 = sum((q for q, _ in actual.values()), Fraction())
    reasons = []
    if not q0 or not q1:
        reasons.append("zero_total_quantity")
    if baseline.keys() != actual.keys():
        reasons.append("changed_item_scope")
    if any(p is None for rows in (baseline, actual) for _, p in rows.values()):
        reasons.append("missing_price_at_zero_quantity")

    if reasons:
        mode, order = "item_amount_bridge", None
        drivers = {}
        for item in sorted(baseline.keys() | actual.keys()):
            q_b, p_b = baseline.get(item, (Fraction(), Fraction()))
            q_a, p_a = actual.get(item, (Fraction(), Fraction()))
            drivers[item] = q_a * (p_a or 0) - q_b * (p_b or 0)
        states = None
    else:
        mode, order = "volume_mix_price", ["volume", "mix", "price"]
        # Consecutive counterfactual states allocate every interaction once.
        after_volume = q1 * b / q0
        after_mix = sum((actual[item][0] * baseline[item][1] for item in baseline), Fraction())
        drivers = {"volume": after_volume - b, "mix": after_mix - after_volume, "price": a - after_mix}
        states = {"after_volume": packed(after_volume), "after_mix": packed(after_mix)}

    unexplained = delta - sum(drivers.values(), Fraction())
    if unexplained:
        raise ArithmeticError(f"internal reconciliation failure: {unexplained}")
    # Pure presentation difference: rounded endpoint minus rounded start and bars.
    rounding = Fraction(cents(a) - cents(b) - sum(cents(v) for v in drivers.values()), 100)
    return {
        "mode": mode, "order": order, "fallback_reasons": reasons,
        "metric_kind": kind, "context": context,
        "baseline": packed(b), "actual": packed(a), "total_variance": packed(delta),
        "variance_percent": packed(delta / abs(b) * 100) if b else None,
        "percent_convention": "(actual - baseline) / abs(baseline) * 100; null if baseline is zero",
        "favorability": favorability(delta, kind),
        "drivers": {key: {**packed(value), "favorability": favorability(value, kind),
                           "share_of_total_percent": packed(value / delta * 100) if delta else None}
                    for key, value in drivers.items()},
        "intermediate_states": states,
        "reconciliation": {"exact": not unexplained, "unexplained": packed(unexplained),
                           "reported_totals_checked": checked,
                           "display_rounding_only_difference": packed(rounding)},
        "limits": "Arithmetic attribution is not proof of business causes; context comparability is user-supplied.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="normalized JSON input file")
    args = parser.parse_args()
    try:
        with open(args.input, encoding="utf-8") as stream:
            data = json.load(stream, parse_float=Decimal)
        result = calculate(data)
    except (ValueError, OSError, ArithmeticError) as exc:
        print(json.dumps({"error": str(exc)}, ensure_ascii=False), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
