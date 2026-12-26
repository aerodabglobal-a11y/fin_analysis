"""Study a share, index, commodity or currency by the rules in Murphy's book.

  python analyze.py prices.csv --html report.html
  python analyze.py prices.csv --horizons "short=6-8w,mid=6-8m,long=12-18m"

Prints a fact sheet with a page of the book beside every finding.
"""
import argparse
import re
import sys
from datetime import date, timedelta

import report
from prices import as_of, parse
from study import FILTER, RECENT, VOLUME_BARS, exit_signals, guard, last_cross, sma, stops, study

DEFAULT = "short=6-8w,mid=6-8m,long=12-18m"
WEEKS = {"d": 1 / 5, "w": 1, "m": 52 / 12, "y": 52}
UNITS = {"d": "trading days", "w": "weeks", "m": "months", "y": "years"}
BARS = {"1d": "daily", "1wk": "weekly", "1mo": "monthly"}
AVERAGES = {"1d": (10, 50), "1wk": (10, 40)}      # pairs the book gives for stocks, p. 203 and 215


def horizons(text):
    """'short=6-8w,long=12-18m' -> [(name, from weeks, to weeks, label, interval)]"""
    out = []
    for part in text.split(","):
        m = re.fullmatch(r"\s*(?:([\w ]+?)\s*=)?\s*(\d+)(?:\s*-\s*(\d+))?\s*([dwmy])\w*\s*", part, re.I)
        if not m:
            raise ValueError(f"cannot read the duration {part.strip()!r}; write it like short=6-8w or 3m")
        name, low, high, unit = m[1], int(m[2]), int(m[3] or m[2]), m[4].lower()
        if not 0 < low <= high:
            raise ValueError(f"the duration {part.strip()!r} must run from low to high")
        weeks = high * WEEKS[unit]
        # The book reads daily charts for 6-9 months, weekly for about 5 years, monthly for 20 (p. 181-186).
        interval = "1d" if weeks <= 13 else "1wk" if weeks <= 44 else "1mo"
        label = f"{low}-{high} {UNITS[unit]}" if high != low else f"{high} {UNITS[unit]}"
        out.append((name or label, low * WEEKS[unit], weeks, label, interval))
    return out


def evidence(f, weekly):
    """[(direction, weight, finding, page)]. The weights are this plugin's: trend and finished
    patterns lead and oscillators follow, which is the order of importance the book gives them."""
    s, out = f["series"], []
    n, size, day = len(s), s.interval, s.dates

    def add(direction, weight, text, page):
        out.append((direction, weight, text, page))
    t = f["trend"]["direction"]
    add({"up": 1, "down": -1}.get(t, 0), 3, f"Trend by peaks and troughs is {t} ({f['trend']['why']})", "49-51")
    for key, sign, name in (("up_line", 1, "Up"), ("down_line", -1, "Down")):
        x = f[key]
        if not x:
            continue
        kind = "confirmed" if x["touches"] >= 3 else "tentative, two-point"
        if x["broken"]:
            i, how = x["broken"]
            add(-sign, 2 if x["touches"] >= 3 else 1, f"{name} trendline ({kind}) broken on {day[i]}: {how}", "71-74")
        else:
            add(sign, 2 if x["touches"] >= 3 else 1,
                f"{name} trendline holds ({kind}, {x['touches']} touches), now at {num(x['now'])}", "65-69")
    counted = []
    for p in f["patterns"]:
        sign = -1 if p["down"] else 1
        name = p["name"].capitalize()
        if p["state"] == "completed" and any(way == sign and abs(p["signal"] - i) <= 2 for way, i in counted):
            add(0, 1, f"{name} completed on {day[p['signal']]}: the same break as the pattern above, so not counted again", p["page"])
        elif p["state"] == "completed":
            counted.append((sign, p["signal"]))
            unsure = " on the unfinished bar, so provisional" if p.get("provisional") else ""
            # The book doubts upside breaks without volume (p. 102) and triangles that run too long (p. 133).
            weak = (p.get("volume") is False and not p["down"]) or p.get("progress", 0) > 0.75
            add(sign, 1 if unsure else 2 if weak else 3,
                f"{name} completed on {day[p['signal']]}{unsure}{', a weaker signal' if weak else ''}", p["page"])
        elif p["state"] == "failed":
            add(-sign, 1, f"{name} failed: price came back through the signal level on {day[p['failed']]}", "114-115")
    if size in AVERAGES:
        a, b = AVERAGES[size]
        unit = "day" if size == "1d" else "week"
        short, long = sma(s.c, a), sma(s.c, b)
        if long[-1] is not None:
            add(1 if s.c[-1] > long[-1] else -1, 1,
                f"Price is {'above' if s.c[-1] > long[-1] else 'below'} its {b}-{unit} average ({num(long[-1])})", "201-203")
            add(1 if short[-1] > long[-1] else -1, 1,
                f"{a}-{unit} average is {'above' if short[-1] > long[-1] else 'below'} the {b}-{unit}", "203-204")
    elif weekly:
        w = weekly["series"]
        long = sma(w.c, 40)[-1]
        if long:
            add(1 if w.c[-1] > long else -1, 1,
                f"Price is {'above' if w.c[-1] > long else 'below'} its 40-week average ({num(long)})", "201-203, 215")
    if f["rule"]:
        way, i = f["rule"]
        add(1 if way == "up" else -1, 1, f"Four-week rule is {'long' if way == 'up' else 'short'} since {day[i]}", "215-219")
    if n >= 35:
        cross = last_cross(f["macd"], f["macd_signal"])
        over = f["macd"][-1] > f["macd_signal"][-1]
        when = f" since {day[cross[0]]}" if cross else ""
        add(1 if over else -1, 1, f"MACD is {'above' if over else 'below'} its signal line{when}", "252-255")
    if f["up_volume"] and f["down_volume"]:
        ratio = f["up_volume"] / f["down_volume"]
        way = 1 if ratio > 1.1 else -1 if ratio < 1 / 1.1 else 0
        add(way, 1, f"Typical volume on rising bars is {ratio:.2f} times that on falling bars (last {VOLUME_BARS[size]})", "162-165")
    for x in f["divergence"]:
        add(-1 if x["top"] else 1, 1, f"{'Bearish' if x['top'] else 'Bullish'} RSI divergence, {day[x['a']]} to "
            f"{day[x['b']]} ({x['from']:.0f} then {x['to']:.0f})", "244")
    for x in f["reversal_bars"][-2:]:
        extra = [w for w, on in (("outside bar", x["outside"]), ("heavy volume", x["heavy"])) if on]
        add(-1 if x["top"] else 1, 1 if size == "1d" else 2,
            f"{'Top' if x['top'] else 'Bottom'} reversal {'day' if size == '1d' else 'bar'} on {day[x['i']]}"
            + (f" ({', '.join(extra)})" if extra else ""), "90-93")
    r = f["retracement"]
    if r and r["now"] > 2 / 3:
        add(-1 if r["up"] else 1, 2, f"The last big {'rise' if r['up'] else 'fall'} is {r['now']:.0%} retraced, "
            "past the two-thirds limit", "85-86")
    for g in f["gaps"]:
        if n - g["i"] <= RECENT[size] and g["state"] != "filled" and g["kind"][:3] in ("bre", "run"):
            add(1 if g["up"] else -1, 1, f"{'Up' if g['up'] else 'Down'} gap of {day[g['i']]} still {g['state']} "
                f"({g['kind']})", g["page"])
    b = f["rebound"]
    if b and b["inside"]:
        what = "bounce" if b["bounce"] else "dip"
        add(-1 if b["bounce"] else 1, 1, f"Price has taken back {b['now']:.0%} of its last main {'fall' if b['bounce'] else 'rise'}, "
            f"inside the 40-60% zone where a {what} often ends", "402")
    c = f["channel"]
    if c and c["short"]:
        add(-1 if c["offset"] > 0 else 1, 1, "The last swing fell short of the channel line", "83")
    for x in f["candles"]:
        if x["accepted"]:
            add(1 if x["bull"] else -1, 1, f"{x['name'].capitalize()} on {day[x['i']]}, accepted by the %D filter", x["page"])
    return out


def verdict(items):
    total = sum(w for d, w, *_ in items if d)
    score = sum(d * w for d, w, *_ in items) / total if total else 0.0
    side = "bullish" if score > 0 else "bearish"
    word = side if abs(score) >= 0.5 else f"leaning {side}" if abs(score) >= 0.2 else "neutral"
    return word, score


def areas(f):
    """Chart levels grouped where several tools agree, which the book prefers (p. 401-403)."""
    s, price, wide = f["series"], f["price"], f["unit"] * f["price"]
    marks = []
    for x in f["support"] + f["resistance"]:
        extra = [f"{x['touches']} turn{'s' if x['touches'] > 1 else ''}", f"last {s.dates[x['last']]}"]
        extra += ["was both floor and ceiling"] * x["both"] + ["heavy volume"] * x["heavy"]
        marks.append((x["mid"], f"past {'low' if x['side'] == 'support' else 'high'} area ({', '.join(extra)})"
                      if not x["both"] else f"past turning area ({', '.join(extra)})", "55-64", x["touches"]))
    r = f["retracement"]
    if r:
        for k in ("33%", "50%", "66%"):
            marks.append((r["marks"][k], f"{k} retracement", "85-87", 1))
    for key in ("up_line", "down_line"):
        x = f[key]
        if x:
            old = "broken " if x["broken"] else ""
            marks.append((x["now"], f"{old}{'up' if x['up'] else 'down'} trendline", "72" if old else "65-69", 1))
    if f["channel"]:
        marks.append((f["channel"]["far"], "channel line", "80-83", 1))
    for g in f["gaps"]:
        if g["state"] != "filled":
            marks.append((g["high"] if g["up"] else g["low"], f"edge of the {s.dates[g['i']]} gap", "94-97", 1))
    if s.interval in AVERAGES:
        k = AVERAGES[s.interval][1]
        long = sma(s.c, k)[-1]
        if long:
            marks.append((long, f"{k}-{'day' if s.interval == '1d' else 'week'} average", "201-203", 1))
    for p in f["patterns"]:
        if p["state"] in ("forming", "completed"):
            marks.append((p["level"], f"{p['name']} signal level", p["page"], 1))
    for x in f["round"]:
        marks.append((x, "round number", "64-65", 0.5))
    marks = sorted(m for m in marks if m[0] > 0)
    groups = []
    for m in marks:
        # an area never straddles the current price, so each one is clearly above or below it
        if groups and m[0] - groups[-1][0][0] <= wide and (m[0] > price) == (groups[-1][0][0] > price):
            groups[-1].append(m)
        else:
            groups.append([m])
    out = [{"low": g[0][0], "high": g[-1][0], "strength": sum(m[3] for m in g), "tools": len({m[1].split(' (')[0] for m in g}),
            "why": [(m[1], m[2]) for m in g]} for g in groups]
    out = [a for a in out if a["strength"] >= 1]
    return ([a for a in reversed(out) if a["high"] <= price][:4], [a for a in out if a["low"] > price][:4])


def scenarios(f, below, above):
    """What would carry price higher or lower, the next stops, and where each view is wrong."""
    s, price, pct = f["series"], f["price"], FILTER[f["series"].interval]
    peaks, troughs = f["trend"]["peaks"], f["trend"]["troughs"]
    out = {}
    for up in (True, False):
        ahead = [(a["low"] if up else a["high"], a["why"][0][0], a["why"][0][1])
                 for a in (above if up else below)]
        for p in f["patterns"]:
            if p["state"] == "completed" and p["down"] != up and p["target"] and (p["target"] > price) == up:
                ahead.append((p["target"], f"minimum target of the {p['name']}", p["page"]))
        c = f["channel"]
        if c and c["beyond"]:
            t = c["far"] + c["offset"]
            if (t > price) == up:
                ahead.append((t, "channel width added after the channel line broke", "82-85"))
        room = 0.5 * f["unit"] * price
        ahead = sorted((a for a in ahead if abs(a[0] - price) > room), key=lambda x: x[0], reverse=not up)
        goal = next((a[0] for a in ahead if a[1].startswith("minimum target")), None)
        if goal is None and ahead:      # otherwise the strongest area on that side
            side = [a for a in (above if up else below) if abs((a["low"] if up else a["high"]) - price) > room]
            best = max(side, key=lambda a: a["strength"], default=None)
            goal = (best["low"] if up else best["high"]) if best else ahead[0][0]
        # The latest swing decides, or the one before it when price has already passed the latest.
        swing = [p.p for p in (peaks if up else troughs) if (p.p > price) == up]
        trigger = swing[-1] if swing else (ahead[0][0] if ahead else None)
        guard = [p.p for p in (troughs if up else peaks) if (p.p < price) == up]
        wrong = guard[-1] if guard else None
        near = (above if up else below)[:1]
        sign = (near[0]["high"] if up else near[0]["low"]) if near else None
        if sign and trigger and (sign >= trigger) == up:
            sign = None
        if wrong is None:
            other = below if up else above
            wrong = (other[0]["low"] if up else other[0]["high"]) if other else None
        ratio = None
        if goal and wrong and wrong != price:
            ratio = abs(goal - price) / abs(price - wrong)
        out["up" if up else "down"] = {
            "trigger": trigger, "confirm": trigger * (1 + pct if up else 1 - pct) if trigger else None,
            "sign": sign, "targets": ahead[:4], "wrong": wrong, "goal": goal, "ratio": ratio}
    return out


def exit_plan(series):
    """Stops and exit signals for someone who already holds the share, from daily bars."""
    s = series.get("1d")
    if s is None or len(s) < 60:
        return None
    f = study(s)
    flat = sum(1 for i in range(len(s) - 60, len(s)) if s.h[i] == s.l[i])
    return {"facts": f, "stops": stops(f), "signals": exit_signals(s), "rebound": f["rebound"],
            "stretched": f["stretched"], "locked": flat}


def exit_lines(x):
    """The plan in words, shared by the text sheet and the report."""
    f, s = x["facts"], x["facts"]["series"]
    out = []
    on = [q for q in x["signals"] if q[2] is not None]
    out.append(f"{len(on)} of {len(x['signals'])} exit rules are giving a signal.")
    if x["stretched"]:
        out.append(f"Stretched: momentum is overbought and the last main trough is {x['stretched']:.0%} below the price. That can last in a strong trend "
                   "[244-246], but the book then suggests some profit-taking or a tight stop [399].")
    b = x["rebound"]
    if b:
        low, high = b["zone"]
        what, move = ("bounce", "fall") if b["bounce"] else ("dip", "rise")
        place = "inside" if b["inside"] else "short of" if b["now"] < 0.4 else "past"
        out.append(f"Last main {move}: {num(b['from'].p)} to {num(b['to'].p)}. Price has taken back {max(0, b['now']):.0%}, {place} the 40-60% zone of "
                   f"{num(low)} to {num(high)} where a {what} often ends [402].")
    if x["stops"][0][2] == x["stops"][2][2]:
        out.append("All three stops sit at the same low, so there is no room to stage an exit between them.")
    if x["locked"]:
        out.append(f"On {x['locked']} of the last 60 sessions it traded at a single price all day, so a stop may not fill near its level.")
    return out


def holder_note(results, plan):
    """One line for a holder when the reading and the exit rules pull apart."""
    if not plan:
        return ""
    on = sum(q[2] is not None for q in plan["signals"])
    text = f"{on} of {len(plan['signals'])} exit rules are on"
    b = plan["rebound"]
    if b and b["bounce"] and b["inside"]:
        text += ", and price is in the 40-60% zone where a bounce often ends [402]"
    first = results[0]
    if "bull" in first["verdict"] and first["interval"] == "1d" and on >= 4:
        text += f". This conflicts with the {first['verdict']} {first['name']} reading: the trend is not broken, but the momentum behind it is"
    return "For a holder: " + text + "."


def holding(x):
    """For someone who holds the share, over one horizon: where the book looks to sell into strength,
    where it protects the rest, and what would prove that wrong. [(heading, text, pages)]"""
    f, b, price = x["facts"], x["facts"]["rebound"], x["facts"]["price"]
    pct = FILTER[x["interval"]]
    stop, why, page = guard(f)
    away = f"{abs(stop / price - 1):.0%} below" if stop < price else "at the price now"
    protect = ("Protect the rest", f"a stop at {num(stop)}, {away} ({why})", page)
    if b and b["bounce"] and b["now"] <= 0.6:
        low, high = b["zone"]
        place = "price is inside it now" if b["inside"] else "just above the price" if low / price < 1.01 else f"{low / price - 1:.0%} above the price"
        return [("Sell into strength", f"{num(low)} to {num(high)}, the area where a bounce often ends; {place}", "402"), protect,
                ("Proved wrong by", f"a close above {num(high * (1 + pct))}, clearly past {num(high)}. Above {num(b['from'].p)}, "
                 "where the fall began, the uptrend would be back", "71, 402")]
    ahead = x["scenarios"]["up"]["targets"]
    if ahead:
        level, what, where = ahead[0]
        sell = ("Sell into strength", f"{num(level)}, the next level above ({what})", where)
    else:
        sell = ("Sell into strength", "no level above to aim for, so the book lets profits run and moves the stop up"
                + (". It is stretched, though, so some profit-taking or a closer stop fits" if f["stretched"] else ""),
                "398-399")
    peak = max((p.p for p in f["pivots"][-2:] if p.peak), default=None)
    wrong = f"a close below {num(stop * (1 - pct))}, clearly past the stop, which puts the rise in doubt"
    if peak and peak > price:
        wrong += f". Above {num(peak)}, the rise goes on"
    return [sell, protect, ("Proved wrong by", wrong, "49-57, 71")]


def stretch_note(f):
    return (f"stretched: overbought, with the last main trough, which would prove the view wrong, {f['stretched']:.0%} below the price"
            if f["stretched"] else "")


def num(x):
    return f"{x:,.0f}" if abs(x) >= 10000 else f"{x:,.2f}" if abs(x) >= 1 else f"{x:.4g}"


def band(a):
    return num(a["low"]) if num(a["low"]) == num(a["high"]) else f"{num(a['low'])} to {num(a['high'])}"


def analyse(series, wanted):
    studies, out = {}, []
    for name, low, high, label, interval in wanted:
        if interval not in series:
            raise ValueError(f"{BARS[interval]} prices are needed for {name}")
        for k in {interval, "1wk"} & set(series):
            if k not in studies and len(series[k]) >= 40:
                studies[k] = study(series[k])
        if interval not in studies:
            raise ValueError(f"{name}: only {len(series[interval])} {BARS[interval]} bars; at least 40 are needed. "
                             "Leave this horizon out, or use a longer price history")
        f = studies[interval]
        items = evidence(f, studies.get("1wk"))
        below, above = areas(f)
        word, score = verdict(items)
        end = f["series"].dates[-1] if interval == "1d" else max(x.dates[-1] for x in series.values())
        out.append({"name": name, "label": label, "interval": interval, "facts": f, "evidence": items,
                    "verdict": word, "score": score, "below": below, "above": above,
                    "scenarios": scenarios(f, below, above),
                    "until": (end + timedelta(weeks=low), end + timedelta(weeks=high))})
    return out


def pattern_line(p, s):
    text = f"{p['name']} [{p['page']}]: {p['state']}, {s.dates[p['start']]} to {s.dates[p['end']]}"
    side = "below" if p["down"] else "above"
    if p["signal"] is None:
        text += f"; not a signal until a close {side} {num(p['level'])}"
        if p.get("would_target"):
            text += f", which would point to at least {num(p['would_target'])}"
        if p.get("expected"):
            text += f"; the book expects a break {p['expected']}"
    else:
        text += f"; broke {side} {num(p['level'])} on {s.dates[p['signal']]} ({p['how']})"
        if p["target"]:
            text += f"; minimum target {num(p['target'])}"
        if p.get("volume") is not None:
            text += "; on heavy volume" if p["volume"] else "; without heavy volume"
            if not p["volume"] and not p["down"]:
                text += ", a weakness in an upside breakout"
    if p.get("progress"):
        text += f"; {p['progress']:.0%} of the way to the apex"
        if p["progress"] > 0.75:
            text += " (past three-quarters it loses force)"
    if p.get("shape_volume") is not None:
        text += f"; volume {'fades' if p['shape_volume'] else 'does not fade'} from shoulder to head to shoulder"
    return text


def readings(f):
    """Context that is reported but not scored."""
    s, out = f["series"], []
    r, d, a = f["rsi"][-1], f["d"][-1], f["adx"][-1]
    if r is not None:
        out.append(f"RSI {r:.0f}: {'overbought' if r > 70 else 'oversold' if r < 30 else 'mid-range'} [239-242]")
    if d is not None:
        out.append(f"Stochastic %D {d:.0f}: {'overbought' if d > 80 else 'oversold' if d < 20 else 'mid-range'} [246-249]")
    if a is not None:
        before = f["adx"][-6] if f["adx"][-6] is not None else a
        out.append(f"ADX {a:.0f} and {'rising: trending, favour moving averages' if a > before else 'falling: not trending well, favour oscillators'}; "
                   f"+DI {f['plus'][-1]:.0f}, -DI {f['minus'][-1]:.0f} [384-387]")
    if f["bands"]:
        b = f["bands"]
        width = "narrow, a new move may be near" if b["rank"] < 0.15 else "wide, the move may be ending" if b["rank"] > 0.9 else "ordinary"
        out.append(f"Bollinger Bands {num(b['low'])} to {num(b['high'])}; width {width} [209-211]")
    x = f["retracement"]
    if x:
        m = x["marks"]
        out.append(f"Largest move in view: {'up' if x['up'] else 'down'} from {s.dates[x['from']]} to {s.dates[x['to']]}; "
                   f"{x['now']:.0%} retraced now, {x['deepest']:.0%} at the deepest; "
                   + ", ".join(f"{k} = {num(v)}" for k, v in m.items()) + " [85-87]")
    if s.has_volume:
        for pts, top in ((f["trend"]["peaks"], True), (f["trend"]["troughs"], False)):
            if len(pts) == 2:
                a, b = pts
                price, flow = b.p - a.p, f["obv"][b.i] - f["obv"][a.i]
                if (price > 0) != (flow > 0):
                    out.append(f"OBV did not confirm the last {'peak' if top else 'trough'} [165-169]")
    for g in f["gaps"]:
        out.append(f"{'Up' if g['up'] else 'Down'} gap of {s.dates[g['i']]}, {num(g['low'])} to {num(g['high'])}: {g['kind']}, "
                   f"{g['state']}{', heavy volume' if g['heavy'] else ''} [{g['page']}]")
    for c in f["candles"]:
        if not c["accepted"]:
            out.append(f"{c['name'].capitalize()} on {s.dates[c['i']]}, ignored because %D is not at an extreme [306-308]")
    return out


def sheet(results, notes, meta, plan=None):
    lines = [f"# {meta.get('name') or meta.get('symbol') or 'Price file'} ({meta.get('symbol', 'symbol not stated')}) "
             f"{meta.get('currency', '')}".rstrip()] + [q for q in [holder_note(results, plan)] if q]
    lines += ["", "## IF YOU HOLD IT, by the book's rules"]
    for x in results:
        lines.append(f"  {x['name'].capitalize()} ({x['label']}), reading {x['verdict']}")
        lines += [f"    {head}: {text} [{page}]" for head, text, page in holding(x)]
    for x in results:
        f, s = x["facts"], x["facts"]["series"]
        lines += ["", f"## {x['name'].upper()}: next {x['label']} ({'to ' if x['until'][0] == x['until'][1] else str(x['until'][0]) + ' to '}{x['until'][1]}), {BARS[x['interval']]} bars",
                  f"Studied {s.dates[f['start']]} to {s.dates[-1]}; last price {num(f['price'])}"
                  + ("; the last bar is unfinished" if s.partial else ""),
                  f"Verdict: {x['verdict']} (score {x['score']:+.2f} on -1 to +1)"]
        if f["stretched"]:
            lines.append(f"Warning: {stretch_note(f)} [244-246, 399]")
        lines += ["", "Evidence"]
        for d, w, text, page in sorted(x["evidence"], key=lambda e: (-abs(e[0]), -e[1])):
            lines.append(f"  {'+' if d > 0 else '-' if d < 0 else '0'}{w if d else ' '} {text} [{page}]")
        lines += ["", "Swings: " + ", ".join(f"{'peak' if p.peak else 'trough'} {num(p.p)} ({s.dates[p.i]}{'' if p.firm else ', running'})"
                                             for p in f["pivots"][-6:]) + " [49-51]"]
        lines += ["", "Patterns"] + ["  " + pattern_line(p, s) for p in f["patterns"]] if f["patterns"] else ["", "Patterns: none that meets the rules"]
        lines += ["", "Resistance areas"] + [f"  {band(a)} ({a['tools']} tool{'s' if a['tools'] > 1 else ''}): " + "; ".join(f"{w} [{g}]" for w, g in a["why"]) for a in reversed(x["above"])]
        lines += ["Support areas"] + [f"  {band(a)} ({a['tools']} tool{'s' if a['tools'] > 1 else ''}): " + "; ".join(f"{w} [{g}]" for w, g in a["why"]) for a in x["below"]]
        lines += ["", "Readings, not scored"] + ["  " + r for r in readings(f)]
        lines += ["", "Scenarios"]
        for way, y in x["scenarios"].items():
            if y["trigger"]:
                lines.append(f"  {way}: confirmed by a close {'above' if way == 'up' else 'below'} {num(y['confirm'])} "
                             f"({num(y['trigger'])} with the {FILTER[x['interval']]:.0%} filter), or two closes past {num(y['trigger'])} [71-72]")
            if y["sign"]:
                lines.append(f"    first sign: a close {'above' if way == 'up' else 'below'} {num(y['sign'])}, the nearest area")
            lines += [f"    on the way {num(p)}  {why} [{g}]" for p, why, g in y["targets"]] or ["    no level or target in view on this side"]
            if y["wrong"]:
                lines.append(f"    this view is wrong {'below' if way == 'up' else 'above'} {num(y['wrong'])}"
                             + (f"; reward to risk from here to {num(y['goal'])} is {y['ratio']:.1f} to 1, against the book's 3 to 1 [397]" if y["ratio"] is not None else ""))
    if plan:
        s = plan["facts"]["series"]
        lines += ["", "## EXIT PLAN, for someone who already holds it (daily bars)"] + ["  " + q for q in exit_lines(plan)]
        lines += ["  Stops"] + [f"    {name}: {num(level)}, {level / plan['facts']['price'] - 1:.0%} from here ({why}) [{page}]"
                                for name, why, level, page in plan["stops"]]
        lines += ["  Exit rules"] + [f"    {'ON ' if i is not None else 'off'} {name}"
                                     + (f", since {s.dates[i]} at {num(s.c[i])}" if i is not None else "")
                                     + f"; {times} signal{'s' if times != 1 else ''} in the period studied [{page}]"
                                     for name, page, i, times in plan["signals"]]
    if notes:
        lines += ["", "Data notes"] + ["  " + n for n in notes]
    return "\n".join(lines)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    parser = argparse.ArgumentParser(description="Chart study by the rules in Murphy's book")
    parser.add_argument("prices", help="file from prices.py, or a CSV with date, open, high, low, close, volume")
    parser.add_argument("--horizons", default=DEFAULT, help=f"default {DEFAULT}")
    parser.add_argument("--as-of", type=date.fromisoformat, metavar="YYYY-MM-DD",
                        help="study the chart as it stood at the close of this day, using no later price")
    parser.add_argument("--html", help="also write a report with charts to this file")
    args = parser.parse_args()
    try:
        with open(args.prices, encoding="utf-8-sig") as f:
            series, notes = parse(f.read())
        if args.as_of:
            series = as_of(series, args.as_of)
            notes.append(f"Shown as it stood at the close of {series['1d'].dates[-1]}; no later price was used.")
        results = analyse(series, horizons(args.horizons))
        meta = next(iter(series.values())).meta
        if meta.get("symbol", "").endswith("=F"):
            notes.append("This is a continuous futures price. Joining contracts can leave false gaps at each changeover [182-184].")
        last = max(s.dates[-1] for s in series.values())
        if not args.as_of and (date.today() - last).days > 7 and "1d" in series:
            notes.append(f"The newest price is from {last}; check that it is recent enough.")
        if not all(s.has_volume for s in series.values()):
            notes.append("Volume is missing or thin, so volume tests were skipped where it was.")
        plan = exit_plan(series)
        print(sheet(results, notes, meta, plan))
        if args.html:
            with open(args.html, "w", encoding="utf-8") as f:
                f.write(report.page(results, notes, meta, plan))
            print(f"\nReport with charts: {args.html}")
    except (OSError, ValueError) as e:
        sys.exit(f"error: {e}")


if __name__ == "__main__":
    main()
