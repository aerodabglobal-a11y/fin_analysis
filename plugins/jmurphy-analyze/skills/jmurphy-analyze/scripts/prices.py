"""Find a symbol and load its price history.

  python prices.py find "reliance industries"
  python prices.py get RELIANCE.NS --out prices.csv

Prices are adjusted for splits, not dividends, as on an ordinary chart. The price file holds up to three sections (daily, weekly, monthly). Each starts with a
"#key=value;..." line (interval is 1d, 1wk or 1mo; volume_unit multiplies the volumes) and is followed by date,open,high,low,close,volume rows. A plain CSV
with those column names is also accepted and is read as daily prices.
"""
import argparse
import csv
import io
import json
import math
import sys
import urllib.error
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

HOST = "https://query1.finance.yahoo.com"
NAMES = {"1d": "daily", "1wk": "weekly", "1mo": "monthly"}
FIELDS = ("open", "high", "low", "close", "volume")
# Commodities and indexes whose everyday names a symbol search handles badly.
ALIASES = {
    "gold": "GC=F", "silver": "SI=F", "copper": "HG=F", "platinum": "PL=F", "palladium": "PA=F",
    "crude": "CL=F", "crude oil": "CL=F", "wti": "CL=F", "oil": "CL=F", "brent": "BZ=F",
    "brent crude": "BZ=F", "natural gas": "NG=F", "corn": "ZC=F", "wheat": "ZW=F",
    "soybean": "ZS=F", "soybeans": "ZS=F", "coffee": "KC=F", "cotton": "CT=F", "sugar": "SB=F",
    "cocoa": "CC=F", "nifty": "^NSEI", "nifty 50": "^NSEI", "bank nifty": "^NSEBANK",
    "sensex": "^BSESN", "s&p 500": "^GSPC", "nasdaq 100": "^NDX", "dow": "^DJI",
    "bitcoin": "BTC-USD", "usdinr": "INR=X",
}


class Series:
    """One symbol at one bar size. partial is True when the last bar's period has not ended."""

    def __init__(self, interval, rows, meta=None, partial=False):
        self.interval, self.meta, self.partial = interval, dict(meta or {}), partial
        self.dates = [r[0] for r in rows]
        self.o, self.h, self.l, self.c, self.v = ([r[k] for r in rows] for k in range(1, 6))

    def __len__(self):
        return len(self.c)

    @property
    def has_volume(self):
        recent = self.v[-60:]
        return sum(1 for x in recent if x > 0) >= 0.8 * len(recent)


def fetch(path):
    request = urllib.request.Request(HOST + path, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        return json.load(reply)


def find(name):
    """Return [(symbol, name, exchange, type)] for a name or symbol."""
    key = name.strip().lower()
    if key in ALIASES:
        return [(ALIASES[key], name.strip(), "", "alias")]
    data = fetch("/v1/finance/search?" + urllib.parse.urlencode({"q": name, "quotesCount": 10, "newsCount": 0}))
    return [(q["symbol"], q.get("longname") or q.get("shortname") or "", q.get("exchDisp", ""),
             q.get("typeDisp", "")) for q in data.get("quotes", []) if q.get("symbol")]


def chart_text(data, interval):
    """Turn one Yahoo chart reply into a section of the price file."""
    if data["chart"].get("error"):
        raise ValueError(data["chart"]["error"].get("description", "no data"))
    result = data["chart"]["result"][0]
    meta, quote = result["meta"], result["indicators"]["quote"][0]
    offset = meta.get("gmtoffset", 0)
    session = (meta.get("currentTradingPeriod") or {}).get("regular") or {}
    head = {"symbol": meta["symbol"], "name": meta.get("longName") or meta.get("shortName") or "",
            "currency": meta.get("currency") or "", "type": meta.get("instrumentType") or "",
            "interval": interval, "gmtoffset": offset, "last_trade": meta.get("regularMarketTime") or "",
            "session_end": session.get("end") or ""}
    lines = ["#" + ";".join(f"{k}={str(v).replace(';', ' ')}" for k, v in head.items())]
    for i, stamp in enumerate(result.get("timestamp") or []):
        bar = [quote[f][i] for f in FIELDS]
        if None in bar[:4]:
            continue
        # The offset is today's. An hour more keeps futures bars, stamped at local midnight, on the
        # right date in the other half of the year, when the clocks differ.
        day = datetime.fromtimestamp(stamp + offset + 3600, timezone.utc).date()
        lines.append(",".join([str(day)] + [f"{x:.6g}" if abs(x) < 1000 else f"{x:.2f}" for x in bar[:4]]
                              + [str(int(bar[4] or 0))]))
    return "\n".join(lines)


def get(symbol):
    """Twenty years of daily bars. Weekly and monthly bars are built from these, because the source's
    own monthly bars leave out some months for futures."""
    quoted = urllib.parse.quote(symbol)
    return chart_text(fetch(f"/v8/finance/chart/{quoted}?range=20y&interval=1d"), "1d") + "\n"


def period(day, interval):
    """(first day, last day) of the week or month holding this day."""
    if interval == "1wk":
        first = day - timedelta(days=day.weekday())
        return first, first + timedelta(days=6)
    if interval == "1mo":
        first = day.replace(day=1)
        return first, (first + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    return day, day


def clean(rows, interval, notes):
    """Check bars, drop non-trading rows and fold bars of the same period together."""
    out, widened, flat = [], 0, 0
    for day, o, h, l, c, v in sorted(rows, key=lambda r: r[0]):
        if not all(math.isfinite(x) and x > 0 for x in (o, h, l, c)) or v < 0:
            raise ValueError(f"{day}: prices must be positive numbers")
        if o == h == l == c and v == 0:
            flat += 1          # exchange holiday carried forward by the data source
            continue
        if h < max(o, l, c) or l > min(o, h, c):
            widened += 1
            h, l = max(o, h, l, c), min(o, h, l, c)
        if out and period(out[-1][0], interval) == period(day, interval):
            if interval == "1d" and len(out) + widened + flat < len(rows) - 1:
                raise ValueError(f"{day}: duplicate date")
            # The source adds the latest session again as its own row; its volume is already counted.
            last = out[-1]
            out[-1] = (last[0], last[1], max(last[2], h), min(last[3], l), c, max(last[5], v))
            continue
        out.append((day, o, h, l, c, v))
    label = NAMES[interval]
    if flat:
        notes.append(f"{flat} {label} rows with no trading were dropped.")
    if widened:
        notes.append(f"{widened} {label} bars had a high or low inside the open or close; the range was widened to fit.")
    return out


def resample(rows, interval):
    out = []
    for day, o, h, l, c, v in rows:
        first = period(day, interval)[0]
        if out and out[-1][0] == first:
            p = out[-1]
            out[-1] = (first, p[1], max(p[2], h), min(p[3], l), c, p[5] + v)
        else:
            out.append((first, o, h, l, c, v))
    return out


def number(text, where):
    try:
        return float((text or "").replace(",", ""))
    except ValueError:
        raise ValueError(f"{where}: {text!r} is not a number") from None


def parse(text, today=None):
    """Return ({interval: Series}, notes)."""
    today = today or date.today()
    sections, meta, body = [], {}, []
    for line in text.lstrip("\ufeff").splitlines():
        if line.startswith("#"):
            if body:
                sections.append((meta, body))
            meta, body = dict(p.split("=", 1) for p in line[1:].split(";") if "=" in p), []
        elif line.strip():
            body.append(line)
    if body:
        sections.append((meta, body))
    if not sections:
        raise ValueError("the price file is empty")
    data, metas, notes = {}, {}, []
    for meta, body in sections:
        if not body[0][:1].isdigit():
            header = [c.strip().lower() for c in next(csv.reader([body[0]]))]
            missing = [c for c in ("date",) + FIELDS[:4] if c not in header]
            if missing:
                raise ValueError(f"missing columns {missing}; found {header}")
            body = body[1:]
        else:
            header = ["date", *FIELDS]
        rows, unit = [], float(meta.get("volume_unit") or 1)
        for n, row in enumerate(csv.reader(io.StringIO("\n".join(body))), 1):
            cell = dict(zip(header, row))
            try:
                day = date.fromisoformat(cell["date"].strip()[:10])
            except ValueError:
                raise ValueError(f"row {n}: date {cell['date']!r} is not YYYY-MM-DD") from None
            rows.append((day, *(number(cell.get(f), f"row {n} {f}") for f in FIELDS[:4]),
                         number(cell.get("volume") or "0", f"row {n} volume") * unit))
        interval = meta.get("interval", "1d")
        if interval not in NAMES:
            raise ValueError(f"interval must be one of {list(NAMES)}, got {interval!r}")
        if interval in data:
            raise ValueError(f"two {NAMES[interval]} sections in one file")
        data[interval], metas[interval] = clean(rows, interval, notes), meta
    if "1d" in data:
        for interval in ("1wk", "1mo"):
            if interval not in data:
                data[interval], metas[interval] = resample(data["1d"], interval), metas["1d"]
                notes.append(f"{NAMES[interval].capitalize()} bars were built from the daily prices.")
    out = {}
    for interval, rows in data.items():
        if not rows:
            raise ValueError(f"no usable {NAMES[interval]} prices")
        m = metas[interval]
        if interval == "1d":
            partial = bool(m.get("last_trade") and m.get("session_end")
                           and int(m["last_trade"]) < int(m["session_end"]) - 60
                           and rows[-1][0] == datetime.fromtimestamp(
                               int(m["last_trade"]) + int(m.get("gmtoffset") or 0), timezone.utc).date())
        else:
            # A trading week is over on Saturday; a month is over once the next one starts.
            end = period(rows[-1][0], interval)[1] - timedelta(days=2 if interval == "1wk" else 0)
            partial = today <= end
        out[interval] = Series(interval, rows, m, partial)
    return out, notes


def as_of(series, day):
    """The same series as they stood at the close of an earlier day, with nothing later left in."""
    if "1d" not in series:
        raise ValueError("daily prices are needed to go back to an earlier date")
    bars = {k: list(zip(s.dates, s.o, s.h, s.l, s.c, s.v)) for k, s in series.items()}
    daily = [r for r in bars["1d"] if r[0] <= day]
    if not daily:
        raise ValueError(f"the daily prices start on {bars['1d'][0][0]}, after {day}")
    last, out = daily[-1][0], {}
    for k, s in series.items():
        first, end = period(last, k)
        if k == "1d":
            rows, partial = daily, s.partial and last == s.dates[-1]
        else:
            if daily[0][0] > first and bars["1d"][0][0] != bars[k][0][0]:
                raise ValueError(f"daily prices must reach back to {first} to rebuild the {NAMES[k]} bar of {last}")
            # the bar that was still forming is built again from the days known by then
            rows = [r for r in bars[k] if r[0] < first] + resample([r for r in daily if r[0] >= first], k)
            partial = day < end - timedelta(days=2 if k == "1wk" else 0)
        out[k] = Series(k, rows, s.meta, partial)
    return out


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Find a symbol or download its price history")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("find").add_argument("name")
    g = commands.add_parser("get")
    g.add_argument("symbol")
    g.add_argument("--out", required=True)
    args = parser.parse_args()
    try:
        if args.command == "find":
            matches = find(args.name)
            if not matches:
                sys.exit(f"error: nothing found for {args.name!r}")
            for m in matches:
                print(" | ".join(m))
        else:
            text = get(args.symbol)
            series, notes = parse(text)
            with open(args.out, "w", encoding="utf-8") as f:
                f.write(text)
            for size, s in series.items():
                print(f"{NAMES[size]:<8}{len(s):>5} bars  {s.dates[0]} to {s.dates[-1]}")
            print("\n".join(notes))
    except urllib.error.HTTPError as e:
        sys.exit(f"error: the price source answered {e.code} for this request")
    except urllib.error.URLError as e:
        sys.exit(f"network: could not reach {HOST} ({e.reason})")
    except (OSError, ValueError, KeyError, IndexError, TypeError) as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
