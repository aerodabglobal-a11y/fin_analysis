"""Unlevered free cash flow DCF. Usage: python dcf.py inputs.json [--json]"""
import argparse
import json
import math
import sys

REQUIRED = ("base_revenue", "revenue_growth", "ebit_margin", "tax_rate", "da_pct",
            "capex_pct", "nwc_pct", "wacc", "terminal_growth", "net_debt", "shares")
OPTIONAL = ("mid_year", "currency")
RATES = ("revenue_growth", "ebit_margin", "tax_rate", "da_pct", "capex_pct",
         "nwc_pct", "wacc", "terminal_growth")


def check(inputs):
    missing = [k for k in REQUIRED if k not in inputs]
    unknown = [k for k in inputs if k not in REQUIRED + OPTIONAL]
    if missing or unknown:
        raise ValueError(f"missing fields: {missing}; unknown fields: {unknown}")
    if not isinstance(inputs["revenue_growth"], list) or not inputs["revenue_growth"]:
        raise ValueError("revenue_growth must be a non-empty list, one rate per year")
    if not isinstance(inputs.get("mid_year", False), bool):
        raise ValueError("mid_year must be true or false")
    for key in REQUIRED:
        values = inputs[key] if isinstance(inputs[key], list) else [inputs[key]]
        for v in values:
            if isinstance(v, bool) or not isinstance(v, (int, float)) or not math.isfinite(v):
                raise ValueError(f"{key} must be numeric, got {v!r}")
            if key in RATES and abs(v) > 1.5:
                raise ValueError(f"{key}={v} looks like a percentage; use decimals (0.12 for 12%)")
    if inputs["base_revenue"] <= 0 or inputs["shares"] <= 0:
        raise ValueError("base_revenue and shares must be positive")


def per_year(inputs, key, years):
    value = inputs[key]
    if not isinstance(value, list):
        return [value] * years
    if len(value) != years:
        raise ValueError(f"{key} has {len(value)} values but the forecast has {years} years")
    return value


def value(inputs, wacc=None, terminal_growth=None):
    check(inputs)
    wacc = inputs["wacc"] if wacc is None else wacc
    g = inputs["terminal_growth"] if terminal_growth is None else terminal_growth
    if wacc <= g:
        raise ValueError(f"wacc ({wacc}) must be higher than terminal_growth ({g})")
    growth = inputs["revenue_growth"]
    n = len(growth)
    margin, tax, da, capex = (per_year(inputs, k, n)
                              for k in ("ebit_margin", "tax_rate", "da_pct", "capex_pct"))
    nwc = per_year(inputs, "nwc_pct", n)
    shift = 0.5 if inputs.get("mid_year", False) else 0.0

    def fcf(revenue, previous, i):
        ebit = revenue * margin[i]
        return (ebit - max(ebit, 0) * tax[i] + revenue * (da[i] - capex[i])
                - (revenue - previous) * nwc[i])

    rows, revenue = [], inputs["base_revenue"]
    for i in range(n):
        previous, revenue = revenue, revenue * (1 + growth[i])
        flow = fcf(revenue, previous, i)
        rows.append({"year": i + 1, "revenue": revenue, "ebit": revenue * margin[i],
                     "fcf": flow, "pv": flow / (1 + wacc) ** (i + 1 - shift)})
    # First terminal-year flow uses the terminal growth rate, so working capital
    # investment matches perpetual growth rather than the last forecast year's.
    terminal = fcf(revenue * (1 + g), revenue, n - 1) / (wacc - g)
    pv_terminal = terminal / (1 + wacc) ** (n - shift)
    ev = sum(r["pv"] for r in rows) + pv_terminal
    equity = ev - inputs["net_debt"]
    return {"years": rows, "terminal_value": terminal, "pv_terminal": pv_terminal,
            "enterprise_value": ev, "equity_value": equity,
            "value_per_share": equity / inputs["shares"]}


def sensitivity(inputs):
    """Value per share for WACC and terminal growth one and two steps either side."""
    waccs = [round(inputs["wacc"] + d, 6) for d in (-0.02, -0.01, 0, 0.01, 0.02)]
    growths = [round(inputs["terminal_growth"] + d, 6) for d in (-0.01, -0.005, 0, 0.005, 0.01)]
    return {"wacc": waccs, "terminal_growth": growths,
            "value_per_share": [[value(inputs, w, g)["value_per_share"] if w > g else None
                                 for g in growths] for w in waccs]}


def warnings(inputs, result):
    out = []
    ev = result["enterprise_value"]
    if result["terminal_value"] <= 0:
        out.append("Terminal cash flow is not positive, so the valuation is not meaningful.")
    elif ev > 0 and result["pv_terminal"] / ev > 0.75:
        out.append(f"Terminal value is {result['pv_terminal'] / ev:.0%} of enterprise value; "
                   "the result rests mostly on WACC and terminal growth.")
    if result["equity_value"] <= 0:
        out.append("Equity value is not positive.")
    if inputs["wacc"] - inputs["terminal_growth"] < 0.03:
        out.append("WACC is within 3 points of terminal growth; small changes move the value a lot.")
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Unlevered free cash flow DCF")
    parser.add_argument("inputs", help="JSON file of assumptions")
    parser.add_argument("--json", action="store_true", help="print JSON instead of tables")
    args = parser.parse_args()
    try:
        with open(args.inputs, encoding="utf-8-sig") as f:
            inputs = json.load(f)
        if not isinstance(inputs, dict):
            raise ValueError("the inputs file must hold a JSON object")
        result = value(inputs)
        table = sensitivity(inputs)
    except (OSError, ValueError) as e:
        sys.exit(f"error: {e}")
    notes = warnings(inputs, result)
    if args.json:
        print(json.dumps({**result, "sensitivity": table, "warnings": notes}, indent=2))
        return
    print(f"Currency/scale: {inputs.get('currency', 'not stated')}\n")
    print(f"{'Year':>4}{'Revenue':>14}{'EBIT':>14}{'FCF':>14}{'PV':>14}")
    for r in result["years"]:
        print(f"{r['year']:>4}{r['revenue']:>14,.2f}{r['ebit']:>14,.2f}{r['fcf']:>14,.2f}{r['pv']:>14,.2f}")
    print()
    for label, key in (("PV of terminal value", "pv_terminal"), ("Enterprise value", "enterprise_value"),
                       ("Equity value", "equity_value"), ("Value per share", "value_per_share")):
        print(f"{label:<22}{result[key]:>14,.2f}")
    print("\nValue per share, WACC (rows) by terminal growth (columns)")
    print(" " * 8 + "".join(f"{g:>11.2%}" for g in table["terminal_growth"]))
    for w, row in zip(table["wacc"], table["value_per_share"]):
        print(f"{w:>8.2%}" + "".join(f"{'n/a':>11}" if v is None else f"{v:>11,.2f}" for v in row))
    for note in notes:
        print(f"\nWARNING: {note}")


if __name__ == "__main__":
    main()
