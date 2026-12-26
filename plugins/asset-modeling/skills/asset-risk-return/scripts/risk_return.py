"""Risk and return statistics from a price CSV. Usage: python risk_return.py prices.csv --risk-free 0.065"""
import argparse
import csv
import json
import math
import statistics
import sys
from datetime import date


def load(path, date_col="date", price_col="close"):
    """Return {date: price} in date order."""
    prices = {}
    with open(path, newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        columns = {(c or "").strip().lower(): c for c in reader.fieldnames or []}
        for wanted in (date_col, price_col):
            if wanted.lower() not in columns:
                raise ValueError(f"{path}: no column '{wanted}'; found {reader.fieldnames}")
        for row in reader:
            raw_date, raw_price = (row[columns[c.lower()]] for c in (date_col, price_col))
            try:
                day = date.fromisoformat((raw_date or "").strip()[:10])
                price = float((raw_price or "").replace(",", ""))
            except ValueError:
                raise ValueError(f"{path} line {reader.line_num}: bad date or price "
                                 f"({raw_date!r}, {raw_price!r})") from None
            if not math.isfinite(price) or price <= 0:
                raise ValueError(f"{path} line {reader.line_num}: price must be positive")
            if day in prices:
                raise ValueError(f"{path} line {reader.line_num}: duplicate date {day}")
            prices[day] = price
    if len(prices) < 3:
        raise ValueError(f"{path}: need at least 3 prices")
    return dict(sorted(prices.items()))


def returns(prices):
    return [b / a - 1 for a, b in zip(prices, prices[1:])]


def quantile(values, q):
    ordered = sorted(values)
    pos = q * (len(ordered) - 1)
    low = math.floor(pos)
    high = min(low + 1, len(ordered) - 1)
    return ordered[low] + (ordered[high] - ordered[low]) * (pos - low)


def analyse(series, risk_free, periods=252, benchmark=None):
    days, prices = list(series), list(series.values())
    r = returns(prices)
    vol = statistics.stdev(r) * math.sqrt(periods)
    excess = statistics.mean(r) * periods - risk_free
    peak, drawdown = prices[0], 0.0
    for p in prices:
        peak = max(peak, p)
        drawdown = min(drawdown, p / peak - 1)
    out = {
        "start": str(days[0]), "end": str(days[-1]), "observations": len(prices),
        "total_return": prices[-1] / prices[0] - 1,
        "cagr": (prices[-1] / prices[0]) ** (365.25 / (days[-1] - days[0]).days) - 1,
        "volatility": vol,
        "sharpe": excess / vol if vol > 1e-12 else None,
        "max_drawdown": drawdown,
        "var_95": max(0.0, -quantile(r, 0.05)),
    }
    if benchmark:
        shared = [d for d in days if d in benchmark]
        if len(shared) < 3:
            raise ValueError("asset and benchmark share fewer than 3 dates")
        a = returns([series[d] for d in shared])
        b = returns([benchmark[d] for d in shared])
        if min(statistics.stdev(a), statistics.stdev(b)) < 1e-12:
            raise ValueError("asset or benchmark returns never vary, so beta is undefined")
        out["beta"] = statistics.covariance(a, b) / statistics.variance(b)
        out["correlation"] = statistics.correlation(a, b)
        out["shared_observations"] = len(shared)
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Risk and return statistics from a price CSV")
    parser.add_argument("prices")
    parser.add_argument("--risk-free", type=float, required=True, help="annual rate as a decimal")
    parser.add_argument("--periods", type=int, default=252, help="observations per year")
    parser.add_argument("--benchmark")
    parser.add_argument("--date-col", default="date")
    parser.add_argument("--price-col", default="close")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    if not abs(args.risk_free) < 1:
        parser.error("--risk-free must be a decimal, such as 0.065 for 6.5%")
    if args.periods <= 0:
        parser.error("--periods must be positive")
    try:
        bench = load(args.benchmark, args.date_col, args.price_col) if args.benchmark else None
        result = analyse(load(args.prices, args.date_col, args.price_col),
                         args.risk_free, args.periods, bench)
    except (OSError, ValueError) as e:
        sys.exit(f"error: {e}")
    if args.json:
        print(json.dumps(result, indent=2))
        return
    percent = {"total_return", "cagr", "volatility", "max_drawdown", "var_95"}
    for key, v in result.items():
        text = "n/a" if v is None else f"{v:.2%}" if key in percent else f"{v:.2f}" if isinstance(v, float) else v
        print(f"{key:<22}{text}")


if __name__ == "__main__":
    main()
