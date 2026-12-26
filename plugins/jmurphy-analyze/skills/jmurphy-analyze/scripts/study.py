"""Chart study rules after John J. Murphy, Technical Analysis of the Financial Markets (1999).

Every finding carries the page of the book its rule comes from. The book leaves some points to
the analyst's eye; where a program needs a number for them, the number is a named constant here
and is this plugin's choice, not Murphy's.
"""
import math
import statistics

# Choices of this plugin
SWING = {"1d": 2.5, "1wk": 2.5, "1mo": 2.0}   # a swing must cover this many typical bar ranges
LEVEL_TOL = 0.75                               # levels within this many bar ranges are one area
SAME = 0.20                                    # peaks this close, as a share of pattern height, are "equal"
FLAT = 0.20                                    # a pattern edge moving less than this share of height is flat
HEAVY = 1.3                                    # volume this many times its 20-bar average is heavy
VOLUME_BARS = {"1d": 20, "1wk": 10, "1mo": 6}  # bars compared for rising against falling volume
STRETCH = {"1d": 0.15, "1wk": 0.25, "1mo": 0.35}  # overbought and this far above its last trough is stretched
RECENT = {"1d": 25, "1wk": 16, "1mo": 8}       # bars for which a finished pattern stays in the report
WINDOW = {"1d": 190, "1wk": 156, "1mo": 240}   # bars studied: the book's 6-9 months daily, then longer

# Benchmarks the book gives
FILTER = {"1d": 0.01, "1wk": 0.03, "1mo": 0.03}   # price filter, p. 63-64 and 71
MONTH = {"1d": 20, "1wk": 4, "1mo": 4}            # a double top needs about a month between peaks, p. 121


# ---------- indicators ----------
def sma(x, n):
    out, total = [None] * len(x), 0.0
    for i, v in enumerate(x):
        total += v - (x[i - n] if i >= n else 0)
        if i >= n - 1:
            out[i] = total / n
    return out


def ema(x, n):
    out, value = [None] * len(x), None
    for i, v in enumerate(x):
        if v is None:
            continue
        value = v if value is None else value + 2 / (n + 1) * (v - value)
        out[i] = value
    return out


def rsi(c, n=14):
    """Wilder's RSI, p. 239-242."""
    out = [None] * len(c)
    if len(c) <= n:
        return out
    moves = [b - a for a, b in zip(c, c[1:])]
    up = sum(max(m, 0) for m in moves[:n]) / n
    down = sum(max(-m, 0) for m in moves[:n]) / n
    for i in range(n, len(c)):
        if i > n:
            up = (up * (n - 1) + max(moves[i - 1], 0)) / n
            down = (down * (n - 1) + max(-moves[i - 1], 0)) / n
        out[i] = 50.0 if up == down == 0 else 100 * up / (up + down)
    return out


def stochastic(s, n=14, d=3):
    """%K and %D, p. 246-249."""
    k = [None] * len(s)
    for i in range(n - 1, len(s)):
        hi, lo = max(s.h[i - n + 1:i + 1]), min(s.l[i - n + 1:i + 1])
        k[i] = 50.0 if hi == lo else 100 * (s.c[i] - lo) / (hi - lo)
    good = sma([v for v in k if v is not None], d)
    return k, [None] * (len(s) - len(good)) + good


def macd(c):
    """12-26 exponential averages with a 9-period signal line, p. 252-255."""
    line = [a - b for a, b in zip(ema(c, 12), ema(c, 26))]
    return line, ema(line, 9)


def true_ranges(s):
    return [s.h[0] - s.l[0]] + [max(s.h[i], s.c[i - 1]) - min(s.l[i], s.c[i - 1]) for i in range(1, len(s))]


def directional(s, n=14):
    """Wilder's +DI, -DI and ADX, p. 384-386."""
    size = len(s)
    plus, minus, adx = [None] * size, [None] * size, [None] * size
    if size <= 2 * n:
        return plus, minus, adx
    tr, pdm, mdm = true_ranges(s), [0.0], [0.0]
    for i in range(1, size):
        up, down = s.h[i] - s.h[i - 1], s.l[i - 1] - s.l[i]
        pdm.append(up if up > down and up > 0 else 0.0)
        mdm.append(down if down > up and down > 0 else 0.0)
    a, b, t, dx = sum(pdm[1:n + 1]), sum(mdm[1:n + 1]), sum(tr[1:n + 1]), []
    for i in range(n, size):
        if i > n:
            a, b, t = a - a / n + pdm[i], b - b / n + mdm[i], t - t / n + tr[i]
        plus[i], minus[i] = (100 * a / t, 100 * b / t) if t else (0.0, 0.0)
        both = plus[i] + minus[i]
        dx.append(100 * abs(plus[i] - minus[i]) / both if both else 0.0)
        if len(dx) == n:
            adx[i] = sum(dx) / n
        elif len(dx) > n:
            adx[i] = (adx[i - 1] * (n - 1) + dx[-1]) / n
    return plus, minus, adx


def obv(s):
    """On balance volume, p. 165-167."""
    out = [0.0]
    for i in range(1, len(s)):
        out.append(out[-1] + (s.v[i] if s.c[i] > s.c[i - 1] else -s.v[i] if s.c[i] < s.c[i - 1] else 0))
    return out


def parabolic(s, step=0.02, most=0.20):
    """Wilder's parabolic stop and reverse, p. 381-383. True where the stop is above price (short)."""
    long, stop, best, pace, out = True, s.l[0], s.h[0], step, [False]
    for i in range(1, len(s)):
        stop += pace * (best - stop)
        back = range(max(0, i - 2), i)
        if long:
            stop = min(stop, *(s.l[k] for k in back))
            if s.l[i] < stop:
                long, stop, best, pace = False, best, s.l[i], step
            elif s.h[i] > best:
                best, pace = s.h[i], min(most, pace + step)
        else:
            stop = max(stop, *(s.h[k] for k in back))
            if s.h[i] > stop:
                long, stop, best, pace = True, best, s.h[i], step
            elif s.l[i] < best:
                best, pace = s.l[i], min(most, pace + step)
        out.append(not long)
    return out


# ---------- swings and trend ----------
class Pivot:
    __slots__ = ("i", "p", "peak", "firm")

    def __init__(self, i, p, peak, firm=True):
        self.i, self.p, self.peak, self.firm = i, p, peak, firm

    def __repr__(self):
        return f"{'P' if self.peak else 'T'}({self.i},{self.p:g}{'' if self.firm else '?'})"


def swings(s, start, turn):
    """Alternating peaks and troughs. A swing ends once price turns by the fraction `turn`.
    The last pivot is the running extreme and has firm=False."""
    hi = lo = start
    out, up = [], None
    for i in range(start, len(s)):
        if up is None:
            hi, lo = (i if s.h[i] > s.h[hi] else hi), (i if s.l[i] < s.l[lo] else lo)
            if s.l[i] <= s.h[hi] * (1 - turn) and hi < i:
                out.append(Pivot(hi, s.h[hi], True))
                up, lo = False, i
            elif s.h[i] >= s.l[lo] * (1 + turn) and lo < i:
                out.append(Pivot(lo, s.l[lo], False))
                up, hi = True, i
        elif up:
            if s.h[i] > s.h[hi]:
                hi = i
            elif s.l[i] <= s.h[hi] * (1 - turn):
                out.append(Pivot(hi, s.h[hi], True))
                up, lo = False, i
        else:
            if s.l[i] < s.l[lo]:
                lo = i
            elif s.h[i] >= s.l[lo] * (1 + turn):
                out.append(Pivot(lo, s.l[lo], False))
                up, hi = True, i
    if up is not None:
        out.append(Pivot(hi, s.h[hi], True, False) if up else Pivot(lo, s.l[lo], False, False))
    return out


def effective(pivots):
    """Peaks and troughs, counting the running extreme only once it passes the last one of its kind."""
    lists = {True: [], False: []}
    for p in pivots:
        same = lists[p.peak]
        if p.firm or (same and (p.p > same[-1].p if p.peak else p.p < same[-1].p)):
            same.append(p)
    return lists[True], lists[False]


def trend(pivots, tol):
    """Direction from the last two peaks and troughs, p. 49-51."""
    peaks, troughs = effective(pivots)
    if len(peaks) < 2 or len(troughs) < 2:
        return {"direction": "unclear", "peaks": peaks[-2:], "troughs": troughs[-2:],
                "why": "fewer than two clear peaks and two clear troughs"}

    def step(a, b):
        return 0 if abs(b.p - a.p) <= tol * a.p else 1 if b.p > a.p else -1
    p, t = step(*peaks[-2:]), step(*troughs[-2:])
    words = {1: "higher", 0: "level", -1: "lower"}
    # A level peak and then a broken trough is a finished turn down, and the reverse is a turn up (p. 57-58).
    direction = ("up" if p == 1 and t >= 0 else "down" if t == -1 and p <= 0 else "sideways" if p == t == 0 else "mixed")
    return {"direction": direction, "peaks": peaks[-2:], "troughs": troughs[-2:],
            "why": f"{words[p]} peak and {words[t]} trough"}


def breach(s, first, level, down, pct):
    """First bar at or after `first` that breaks a level by the book's filters: a close beyond it by
    pct, or two closes in a row beyond it (p. 71-72, 122). `level` maps a bar number to a price."""
    row = 0
    for i in range(first, len(s)):
        at = level(i)
        gap = (at - s.c[i] if down else s.c[i] - at) / abs(at)
        row = row + 1 if gap > 0 else 0
        if gap >= pct or row == 2:
            return i, (f"close {gap:.1%} beyond" if gap >= pct else "two closes beyond")
    return None


# ---------- support and resistance ----------
def round_step(price):
    ten = 10 ** math.floor(math.log10(price))
    lead = price / ten
    return ten / 10 if lead < 2 else ten / 4 if lead < 5 else ten / 2 if price < 100 else ten / 10


def levels(s, pivots, width, price):
    """Support and resistance areas from past peaks and troughs, p. 55-65, strongest evidence noted."""
    marks = sorted((p for p in pivots if p.firm), key=lambda p: p.p)
    groups = []
    for p in marks:
        if groups and p.p - groups[-1][0].p <= width:
            groups[-1].append(p)
        else:
            groups.append([p])
    average = statistics.fmean(s.v[-WINDOW[s.interval]:]) if s.has_volume else None
    out = []
    for g in groups:
        kinds, last = {p.peak for p in g}, max(p.i for p in g)
        heavy = average and max(statistics.fmean(s.v[max(0, p.i - 1):p.i + 2]) for p in g) > HEAVY * average
        middle = statistics.fmean(p.p for p in g)
        out.append({"low": g[0].p, "high": g[-1].p, "mid": middle, "touches": len(g), "last": last,
                    "both": len(kinds) == 2, "heavy": bool(heavy),
                    "side": "support" if middle < price else "resistance",
                    "score": len(g) + (len(s) - last < len(s) / 4) + bool(heavy) + (len(kinds) == 2)})
    below = sorted((x for x in out if x["side"] == "support"), key=lambda x: -x["mid"])[:4]
    above = sorted((x for x in out if x["side"] == "resistance"), key=lambda x: x["mid"])[:4]
    step = round_step(price)
    down = math.floor(price / step) * step
    if down >= price:
        down -= step
    return below, above, (down, down + step)


# ---------- trendlines and channels ----------
class Line:
    """Straight line through two points, on a log scale for monthly bars (p. 186, long-term charts)."""

    def __init__(self, a, b, log=False):
        self.a, self.b, self.log = a, b, log
        self.y0, y1 = (math.log(a.p), math.log(b.p)) if log else (a.p, b.p)
        self.slope = (y1 - self.y0) / (b.i - a.i)

    def __call__(self, i):
        y = self.y0 + self.slope * (i - self.a.i)
        return math.exp(y) if self.log else y


def trendline(s, pivots, up, tr, pct):
    """Best trendline under troughs (up) or over peaks (down), p. 65-73."""
    pts = [p for p in pivots if p.firm and p.peak != up][-7:]
    best, log = None, s.interval == "1mo"
    for x, a in enumerate(pts):
        for b in pts[x + 1:]:
            if (b.p - a.p if up else a.p - b.p) < 0.5 * tr(b.i):
                continue            # level turns make a horizontal area, not a trendline
            line = Line(a, b, log)
            if line(len(s) - 1) <= 0 or breach(s, a.i, line, up, pct) and breach(s, a.i, line, up, pct)[0] <= b.i:
                continue
            broken = breach(s, b.i + 1, line, up, pct)
            until = broken[0] if broken else len(s)
            touch = [p for p in pts if a.i <= p.i < until and abs(p.p - line(p.i)) <= 0.5 * tr(p.i)]
            if broken and len(s) - broken[0] > RECENT[s.interval]:
                continue
            key = (len(touch) >= 3, not broken, b.i - a.i)
            if best is None or key > best["key"]:
                best = {"key": key, "line": line, "touches": len(touch), "broken": broken, "up": up,
                        "now": line(len(s) - 1), "from": a.i, "until": until}
    return best


def channel(s, pivots, tl, tr):
    """Parallel through the first clear opposite pivot, kept if a second one respects it, p. 80-85."""
    if not tl or tl["broken"] or tl["line"].log:
        return None
    line, up = tl["line"], tl["up"]
    pts = [p for p in pivots if p.firm and p.peak == up and p.i > tl["from"]]
    if len(pts) < 2:
        return None
    width = pts[0].p - line(pts[0].i)
    if (width <= 0) if up else (width >= 0):
        return None
    hits = [p for p in pts if abs(p.p - line(p.i) - width) <= tr(p.i)]
    if len(hits) < 2:
        return None
    last = pts[-1]
    short = (width - (last.p - line(last.i))) / width
    return {"width": abs(width), "far": tl["now"] + width, "touches": len(hits), "offset": width,
            "short": short > 0.25, "beyond": breach(s, hits[1].i + 1, lambda i: line(i) + width, not up, 0.01)}


# ---------- retracements ----------
def retracement(s, start):
    """The window's largest move and how much of it has been given back, p. 85-87."""
    n = len(s)
    hi = max(range(start, n), key=lambda i: s.h[i])
    lo = min(range(start, n), key=lambda i: s.l[i])
    if hi == lo:
        return None
    up = hi > lo
    if up:      # measure from the low before the high
        lo = min(range(start, hi), key=lambda i: s.l[i])
    else:
        hi = max(range(start, lo), key=lambda i: s.h[i])
    size = s.h[hi] - s.l[lo]
    end, sign = (s.h[hi], -1) if up else (s.l[lo], 1)
    after = (hi if up else lo) + 1
    reached = (max(0.0, end - min(s.l[after:], default=end)) if up
               else max(0.0, max(s.h[after:], default=end) - end)) / size
    return {"up": up, "from": lo if up else hi, "to": hi if up else lo, "size": size,
            "now": max(0.0, (s.c[-1] - end) * sign / size),
            "deepest": reached, "marks": {k: end + sign * size * f for k, f in
                                          (("33%", 1 / 3), ("38%", .382), ("50%", .5), ("62%", .618), ("66%", 2 / 3))}}


# ---------- gaps and reversal bars ----------
def gaps(s, start, tr):
    """Open or recent gaps with a tentative type, p. 94-98."""
    out, n = [], len(s)
    if s.interval == "1mo":
        return out
    for i in range(max(start, 21), n):
        up = s.l[i] > s.h[i - 1]
        if not up and s.h[i] >= s.l[i - 1]:
            continue
        near, far = (s.h[i - 1], s.l[i]) if up else (s.l[i - 1], s.h[i])   # near = where it is fully filled
        if abs(far - near) < 0.25 * tr(i):
            continue
        rest = s.l[i + 1:] if up else s.h[i + 1:]
        worst = (min(rest, default=far) if up else max(rest, default=far))
        filled = worst <= near if up else worst >= near
        partly = not filled and (worst < far if up else worst > far)
        if filled and n - i > RECENT[s.interval]:
            continue
        past_h, past_l = max(s.h[i - 20:i]), min(s.l[i - 20:i])
        closes = s.c[i + 1:i + 8]
        back = next((k + 1 for k, c in enumerate(closes) if (c < near if up else c > near)), None)
        run = (s.c[i - 1] - past_l if up else past_h - s.c[i - 1])
        out_of_range = s.c[i] > past_h if up else s.c[i] < past_l
        heavy = s.has_volume and s.v[i] > HEAVY * statistics.fmean(s.v[i - 20:i])
        if back and run > 5 * tr(i):
            kind, page = "exhaustion", "96-97"
        elif out_of_range and run <= 5 * tr(i) and not back:
            kind, page = "breakaway", "94-95"
        elif run > 5 * tr(i) and not filled:
            kind, page = "runaway, or a possible exhaustion gap", "95-97"
        else:
            kind, page = "no clear type", "94-98"
        out.append({"i": i, "up": up, "low": min(near, far), "high": max(near, far), "kind": kind, "page": page,
                    "heavy": heavy, "state": "filled" if filled else "partly filled" if partly else "open",
                    "closed_back": back})
    return out[-8:]


def reversal_bars(s, last=10):
    """Reversal days, or weekly and monthly reversals, p. 90-93."""
    out, n = [], len(s)
    for i in range(max(21, n - last), n):
        top = s.h[i] >= max(s.h[i - 20:i]) and s.c[i] < s.c[i - 1]
        bottom = s.l[i] <= min(s.l[i - 20:i]) and s.c[i] > s.c[i - 1]
        if not (top or bottom) or i == n - 1 and s.partial:
            continue
        if max(s.h[i:]) > s.h[i] if top else min(s.l[i:]) < s.l[i]:
            continue            # price went past the extreme afterwards, so nothing was reversed
        out.append({"i": i, "top": top, "outside": s.h[i] > s.h[i - 1] and s.l[i] < s.l[i - 1],
                    "heavy": s.has_volume and s.v[i] > HEAVY * statistics.fmean(s.v[i - 20:i])})
    return out


# ---------- price patterns ----------
def finish(s, pat, level, height, down, first, pct):
    """Fill in state, breakout and target for a pattern whose signal level is `level(i)`."""
    hit, n = breach(s, first, level, down, pct), len(s)
    sign = -1 if down else 1
    pat.update(level=level(n - 1), height=height, down=down, state="forming", signal=None, target=None)
    if not hit:
        pat["would_target"] = max(0.0, pat["level"] + sign * height)
        return pat
    i, how = hit
    pat.update(signal=i, how=how, level=level(i), target=max(0.0, level(i) + sign * height), state="completed",
               provisional=s.partial and i == n - 1,
               volume=(s.v[i] > HEAVY * statistics.fmean(s.v[max(0, i - 20):i])) if s.has_volume and i else None)
    if (min(s.l[i:]) <= pat["target"]) if down else (max(s.h[i:]) >= pat["target"]):
        pat["state"] = "completed, target reached"
    else:
        undo = breach(s, i + 1, level, not down, pct)
        if undo:
            pat.update(state="failed", failed=undo[0])
    return pat


def came_from(s, first, down, base, height, span):
    """A reversal needs a prior trend to reverse, p. 101."""
    look = range(max(0, first - max(span, 20)), first)
    if not look:
        return False
    return (min(s.l[i] for i in look) <= base - 0.5 * height if down
            else max(s.h[i] for i in look) >= base + 0.5 * height)


def reversals(s, piv, pct):
    """Head and shoulders, triple and double tops and bottoms, p. 103-125, 153-154."""
    out, n = [], len(s)
    for end in range(len(piv)):
        for size, name in ((5, "hs"), (5, "triple"), (3, "double")):
            w = piv[end - size + 1:end + 1]
            if end - size + 1 < 0 or not w[-1].firm:
                continue
            top, g = w[0].peak, 1 if w[0].peak else -1
            y, span = [g * p.p for p in w], w[-1].i - w[0].i
            word = "top" if top else "bottom"
            if name == "double":
                height = min(y[0], y[2]) - y[1]
                if abs(y[0] - y[2]) > SAME * height or span < MONTH[s.interval]:
                    continue
                if not came_from(s, w[0].i, top, w[1].p, height, span):
                    continue
                pat = {"name": f"double {word}", "page": "117-121"}
                level = (lambda v: lambda i: v)(w[1].p)
            else:
                neck = max(y[1], y[3])
                height = max(y[0], y[2], y[4]) - max(y[1], y[3])
                if height <= 0 or min(y[0], y[2], y[4]) <= neck:
                    continue
                equal = max(y[0], y[2], y[4]) - min(y[0], y[2], y[4]) <= SAME * height
                if name == "triple":
                    if not equal or span < MONTH[s.interval]:
                        continue
                    pat = {"name": f"triple {word}", "page": "115-117"}
                    low = min(y[1], y[3])
                    height = max(y[0], y[2], y[4]) - low
                    level = (lambda v: lambda i: v)(g * low)
                else:
                    line = Line(w[1], w[3])
                    height = y[2] - g * line(w[2].i)
                    if y[2] - max(y[0], y[4]) < SAME * height or abs(y[0] - y[4]) > 0.35 * height:
                        continue
                    pat = {"name": "head and shoulders top" if top else "inverse head and shoulders",
                           "page": "103-110" if top else "110-112"}
                    level = line
                    if s.has_volume:
                        near = [statistics.fmean(s.v[max(0, p.i - 2):p.i + 3]) for p in (w[0], w[2], w[4])]
                        pat["shape_volume"] = near[0] > near[1] > near[2]
                if not came_from(s, w[0].i, top, g * neck, height, span):
                    if name == "hs" and came_from(s, w[0].i, not top, g * neck, 0.5 * height, span):
                        pat.update(name="continuation head and shoulders", page="153-155")
                    else:
                        continue
            pat.update(points=[(p.i, p.p) for p in w], start=w[0].i, end=w[-1].i, rank=size + (name == "hs"))
            out.append(finish(s, pat, level, height, top, w[-1].i + 1, pct))
    return [p for p in out if n - (p["signal"] if p["signal"] is not None else p["end"]) <=
            (RECENT[s.interval] if p["signal"] is not None else 2 * RECENT[s.interval])]


def edges(s, piv, pct, tr, fewest):
    """Triangles, wedges, rectangles and broadening formations, p. 129-151."""
    piv = piv[1:]       # the first pivot is where the window starts, not a real turn
    found, n = [], len(s)
    for end in range(3, len(piv)):
        for size in range(6, fewest - 1, -1):
            w = piv[end - size + 1:end + 1]
            if end - size + 1 < 0 or not w[-1].firm:
                continue
            hi, lo = [p for p in w if p.peak], [p for p in w if not p.peak]
            top, bottom = Line(hi[0], hi[-1]), Line(lo[0], lo[-1])
            if any(abs(p.p - (top if p.peak else bottom)(p.i)) > 0.6 * tr(p.i) for p in w):
                continue
            a, b = w[0].i, w[-1].i
            wide, narrow = top(a) - bottom(a), top(b) - bottom(b)
            if min(wide, narrow) <= 0:
                continue
            tall = max(wide, narrow)
            up, down = (top(b) - top(a)) / tall, (bottom(b) - bottom(a)) / tall
            shape = lambda x: 0 if abs(x) < FLAT else 1 if x > 0 else -1
            key, closing = (shape(up), shape(down)), narrow < 0.75 * wide
            before = s.c[a] - s.c[max(0, a - max(20, b - a))]
            page, bias = "", 0
            if key == (0, 0):
                name, page, bias = "rectangle", "147-151", 1 if before > 0 else -1
            elif key == (-1, 1) and closing:
                name, page, bias = "symmetrical triangle", "130-135", 1 if before > 0 else -1
            elif key == (0, 1) and closing:
                name, page, bias = "ascending triangle", "136-138", 1
            elif key == (-1, 0) and closing:
                name, page, bias = "descending triangle", "138-140", -1
            elif key == (1, 1) and closing:
                name, page, bias = "rising wedge", "146-147", -1
            elif key == (-1, -1) and closing:
                name, page, bias = "falling wedge", "146-147", 1
            elif key == (1, -1) and wide < 0.75 * narrow:
                name, page, bias = "broadening formation", "140-141", -1
            else:
                continue
            hits = [(breach(s, b + 1, line, side, pct), side) for line, side in ((top, False), (bottom, True))]
            hits = [(h, side) for h, side in hits if h]
            down_side = min(hits, key=lambda x: x[0][0])[1] if hits else bias < 0
            pat = {"name": name, "page": page, "expected": "up" if bias > 0 else "down", "rank": size - 3,
                   "points": [(p.i, p.p) for p in w], "start": a, "end": b,
                   "lines": [(a, top(a), b, top(b)), (a, bottom(a), b, bottom(b))]}
            if closing and key != (0, 0):
                rate = (wide - narrow) / (b - a)
                apex = a + wide / rate
                pat["progress"] = (min(n - 1, hits and min(h[0][0] for h in hits) or n - 1) - a) / (apex - a)
                if not hits and pat["progress"] >= 1:
                    continue
            height = max(p.p for p in hi) - min(p.p for p in lo)
            finish(s, pat, bottom if down_side else top, height, down_side, b + 1, pct)
            if "wedge" in name:                 # the book gives wedges no measuring rule of their own
                pat["target"] = pat["would_target"] = None
                if pat["state"] == "completed, target reached":
                    pat["state"] = "completed"
            found.append(pat)
            break
    return [p for p in found if n - (p["signal"] if p["signal"] is not None else p["end"]) <=
            (RECENT[s.interval] if p["signal"] is not None else 2 * RECENT[s.interval])]


def flags(s, tr):
    """Flags and pennants on daily bars: a steep pole, then one to three quiet weeks, p. 141-145."""
    n, out = len(s), []
    if s.interval != "1d" or n < 40:
        return out
    for up in (True, False):
        ends = range(max(12, n - 26), n - 5)
        tip = max(ends, key=lambda i: s.h[i] if up else -s.l[i])
        root = min(range(tip - 10, tip), key=lambda i: s.l[i] if up else -s.h[i])
        pole = s.h[tip] - s.l[root] if up else s.h[root] - s.l[tip]
        if pole < 5 * tr(tip):
            continue
        edge = s.h[tip] if up else s.l[tip]
        hit = breach(s, tip + 1, lambda i: edge, not up, 0.01)
        rest = range(tip + 1, hit[0] if hit else n)
        if not 5 <= len(rest) <= 15:
            continue
        beyond = max(s.h[i] for i in rest) - edge if up else edge - min(s.l[i] for i in rest)
        if beyond > 0.25 * tr(tip):
            continue            # still making new extremes, so price is not resting
        given = (edge - min(s.l[i] for i in rest) if up else max(s.h[i] for i in rest) - edge) / pole
        if given > 0.5:
            continue
        quiet = (statistics.fmean(s.v[i] for i in rest) < statistics.fmean(s.v[root:tip + 1])) if s.has_volume else None
        pat = {"name": f"{'bull' if up else 'bear'} flag or pennant", "page": "141-145", "rank": 3, "start": root,
               "end": rest[-1], "expected": "up" if up else "down", "quiet": quiet,
               "points": [(root, s.l[root] if up else s.h[root]), (tip, edge)]}
        out.append(finish(s, pat, lambda i: edge, pole, not up, tip + 1, 0.01))
        # the pole is measured again from the end of the rest, not from the old extreme
        if out[-1]["signal"] is None:
            out[-1]["would_target"] = max(0.0, s.c[-1] + (pole if up else -pole))
    return out


def patterns(s, all_pivots, pct, tr):
    """All price patterns, with the more complete reading kept where two cover the same bars."""
    found = []
    for k, piv in enumerate(all_pivots):
        # Four turning points are the book's minimum (p. 132). Small swings must show five, since they
        # line up by chance more often.
        found += reversals(s, piv, pct) + edges(s, piv, pct, tr, 5 if k else 4)
    found += flags(s, tr)
    alive = {"completed": 3, "completed, target reached": 2, "forming": 1, "failed": 1}
    found.sort(key=lambda p: (alive[p["state"]], p["rank"], p["end"] - p["start"]), reverse=True)
    kept = []
    for p in found:
        def overlap(q):
            shared = min(p["end"], q["end"]) - max(p["start"], q["start"])
            return shared > 0.5 * min(p["end"] - p["start"], q["end"] - q["start"])
        if not any(overlap(q) for q in kept):
            kept.append(p)
    return kept[:4]


# ---------- candlesticks ----------
def candles(s, percent_d):
    """Common candle patterns in the last five daily bars, filtered by %D, p. 297-317."""
    out, n = [], len(s)
    if s.interval != "1d" or n < 30:
        return out
    ten = sma(s.c, 10)
    body = lambda i: abs(s.c[i] - s.o[i])
    usual = statistics.fmean(body(i) for i in range(n - 25, n))
    white = lambda i: s.c[i] > s.o[i]
    for i in range(n - 5, n):
        rising = s.c[i - 1] > ten[i - 1]
        a, b, mid = i - 1, i, (s.o[i - 1] + s.c[i - 1]) / 2
        name = None
        if rising and white(a) and body(a) > usual and s.o[b] > s.h[a] and s.o[a] < s.c[b] < mid:
            name, bull, page = "dark cloud cover", False, "302"
        elif not rising and not white(a) and body(a) > usual and s.o[b] < s.l[a] and s.o[a] > s.c[b] > mid:
            name, bull, page = "piercing line", True, "302-303"
        elif rising and white(a) and not white(b) and s.o[b] >= s.c[a] and s.c[b] <= s.o[a] and body(b) > usual:
            name, bull, page = "bearish engulfing", False, "309-317"
        elif not rising and not white(a) and white(b) and s.o[b] <= s.c[a] and s.c[b] >= s.o[a] and body(b) > usual:
            name, bull, page = "bullish engulfing", True, "309-317"
        else:
            f, m = i - 2, (s.o[i - 2] + s.c[i - 2]) / 2
            small = body(a) < 0.5 * usual and body(f) > usual
            if small and white(f) and s.c[f] > ten[f] and min(s.o[a], s.c[a]) > s.c[f] and not white(b) and s.c[b] < m:
                name, bull, page = "evening star", False, "303-304"
            elif small and not white(f) and s.c[f] < ten[f] and max(s.o[a], s.c[a]) < s.c[f] and white(b) and s.c[b] > m:
                name, bull, page = "morning star", True, "303-304"
        if name:
            d = percent_d[i]
            out.append({"i": i, "name": name, "bull": bull, "page": page,
                        "accepted": d is not None and (d < 20 if bull else d > 80)})
    return out


def divergence(s, pivots, line, low, high):
    """Price makes a new extreme and the oscillator does not, starting from an extreme reading, p. 244."""
    peaks, troughs = effective(pivots)
    out = []
    for pts, top in ((peaks, True), (troughs, False)):
        if len(pts) < 2:
            continue
        a, b = pts[-2:]

        def read(p):
            near = [v for v in line[max(0, p.i - 2):p.i + 3] if v is not None]
            return (max(near) if top else min(near)) if near else None
        x, y = read(a), read(b)
        if x is None or y is None or len(s) - b.i > RECENT[s.interval] * 1.5:
            continue
        if top and b.p > a.p and y < x - 2 and x > high or not top and b.p < a.p and y > x + 2 and x < low:
            out.append({"top": top, "a": a.i, "b": b.i, "from": x, "to": y})
    return out


# ---------- leaving a trade ----------
def exit_signals(s):
    """The book's exit rules on daily bars, each as on or off, for someone who holds the share.
    [(rule, page, on since bar or None, times it switched on in the bars studied)]"""
    n, c = len(s), s.c

    def weeks(k):           # out below the low of the last k weeks, back in above their high, p. 216-218
        on, out = False, []
        for i in range(n):
            if i >= 5 * k:
                on = True if s.l[i] < min(s.l[i - 5 * k:i]) else False if s.h[i] > max(s.h[i - 5 * k:i]) else on
            out.append(on)
        return out
    r, hot, left = rsi(c), False, []
    on = False
    for v in r:
        if v is not None:
            if v > 70:
                hot, on = True, False
            elif hot:
                hot, on = False, True
        left.append(on)
    five, twenty, fifty = sma(c, 5), sma(c, 20), sma(c, 50)
    line, signal = macd(c)
    under = lambda a, b: [None not in (x, y) and x < y for x, y in zip(a, b)]
    rules = [("RSI came back below 70", "244-246", left), ("Parabolic stop hit", "381-383", parabolic(s)),
             ("One-week low broken", "217-218", weeks(1)), ("MACD below its signal line", "252-255", under(line, signal)),
             ("5-day average below the 20-day", "203-204", under(five, twenty)),
             ("Two-week low broken", "217-218", weeks(2)), ("Four-week low broken", "215-217", weeks(4)),
             ("Close below the 50-day average", "201-203", under(c, fifty))]
    start, out = max(50, n - WINDOW["1d"]), []
    for name, page, x in rules:
        turns = [i for i in range(start, n) if x[i] and not x[i - 1]]
        since = None
        if x[-1]:
            since = n - 1
            while since and x[since - 1]:
                since -= 1
        out.append((name, page, since, len(turns)))
    return out


def stops(f):
    """Tight, medium and loose stop levels for a holder, p. 217-218 and 398-399."""
    s = f["series"]
    out = [("tight", "low of the last week", min(s.l[-5:]), "217-218"),
           ("medium", "low of the last two weeks", min(s.l[-10:]), "217-218")]
    # a loose stop is never above the medium one, so a fresh low inside the last two weeks is passed over
    trough = [p.p for p in f["pivots"] if not p.peak and p.p <= out[1][2]]
    loose = trough[-1] if trough else min(s.l[-20:])
    out.append(("loose", "last main trough" if trough else "low of the last four weeks", loose,
                "49-57, 398-399" if trough else "215-217"))
    return out


def rebound(f):
    """How much of the last main swing has been taken back. The book looks for bounces of 40-60%
    to end inside a downtrend, and for dips of 40-60% to end inside an uptrend (p. 402)."""
    s, rule, piv = f["series"], f["rule"], f["pivots"]
    if len(piv) < 2:
        return None
    if rule:
        falling = rule[0] == "down"
    else:       # monthly bars are too long for the four-week rule, so the swings decide
        peaks = [p.p for p in piv if p.peak]
        falling = not piv[-1].peak or len(peaks) > 1 and peaks[-1] < peaks[-2]
    ends = [p for p in piv if p.peak != falling]          # troughs after a fall, peaks after a rise
    if not ends:
        return None
    end = ends[-1]
    before = [p for p in piv if p.peak == falling and p.i < end.i]
    if not before:
        return None
    top, size = before[-1], abs(before[-1].p - end.p)
    if size <= 0:
        return None
    sign = 1 if falling else -1
    now = sign * (s.c[-1] - end.p) / size
    return {"bounce": falling, "from": top, "to": end, "now": now,
            "zone": tuple(sorted((end.p + sign * 0.4 * size, end.p + sign * 0.6 * size))), "inside": 0.4 <= now <= 0.6}


def guard(f):
    """(level, what sets it, page): the stop for this time frame. It is the last main trough, unless
    that is too far away to protect anything; then it is the weekly-rule low (p. 215-218)."""
    s, price = f["series"], f["price"]
    trough = [p.p for p in f["pivots"] if not p.peak and p.p <= price]
    if trough and (price - trough[-1]) / price <= STRETCH[s.interval]:
        return trough[-1], "last main trough", "49-57"
    bars, words, page = {"1d": (10, "two weeks", "217-218"), "1wk": (4, "four weeks", "215-217"),
                         "1mo": (2, "two months", "218")}[s.interval]
    low = min(s.l[-bars:])
    if trough and low == trough[-1]:
        return low, "last main trough", "49-57"
    return low, f"low of the last {words}, as the last main trough is too far away", page


# ---------- one time frame ----------
def study(s):
    """Run every rule on one series and return the facts."""
    n = len(s)
    if n < 40:
        raise ValueError(f"only {n} {s.interval} bars; at least 40 are needed")
    start, pct = max(0, n - WINDOW[s.interval]), FILTER[s.interval]
    tr_all = true_ranges(s)
    rel = [t / c for t, c in zip(tr_all, s.c)]
    unit = statistics.median(rel[max(start, 1):])
    tr = lambda i: unit * s.c[i]
    major = swings(s, start, SWING[s.interval] * unit)
    minor = swings(s, start, 0.6 * SWING[s.interval] * unit)
    price = s.c[-1]
    up_line, down_line = (trendline(s, major, u, tr, pct) for u in (True, False))
    k, d = stochastic(s)
    line, signal = macd(s.c)
    plus, minus, adx = directional(s)
    r = rsi(s.c)
    below, above, rounds = levels(s, major, LEVEL_TOL * tr(n - 1) * 2, price)
    week = {"1d": 20, "1wk": 4}.get(s.interval)
    rule = None
    if week:       # position of the four-week rule, p. 215-219
        for i in range(week, n):
            if s.h[i] > max(s.h[i - week:i]):
                rule = ("up", i) if rule is None or rule[0] != "up" else rule
            elif s.l[i] < min(s.l[i - week:i]):
                rule = ("down", i) if rule is None or rule[0] != "down" else rule
    recent = range(max(1, n - VOLUME_BARS[s.interval]), n)
    up_vol = [s.v[i] for i in recent if s.c[i] > s.c[i - 1]]
    down_vol = [s.v[i] for i in recent if s.c[i] < s.c[i - 1]]
    mid20 = sma(s.c, 20)
    bands = None
    if n >= 40:
        widths = [(4 * statistics.pstdev(s.c[i - 19:i + 1]) / mid20[i], i) for i in range(max(19, n - 120), n)]
        dev = statistics.pstdev(s.c[-20:])
        bands = {"low": mid20[-1] - 2 * dev, "mid": mid20[-1], "high": mid20[-1] + 2 * dev,
                 "rank": sum(w <= widths[-1][0] for w, _ in widths) / len(widths)}
    # The middle value is used, so that one or two huge bars cannot decide the comparison.
    enough = s.has_volume and min(len(up_vol), len(down_vol)) >= 2
    out = {"series": s, "start": start, "unit": unit, "price": price, "pivots": major, "minor": minor,
            "trend": trend(major, 0.5 * unit), "minor_trend": trend(minor, 0.5 * unit),
            "support": below, "resistance": above, "round": rounds, "up_line": up_line, "down_line": down_line,
            "channel": channel(s, major, up_line, tr) or channel(s, major, down_line, tr),
            "retracement": retracement(s, start), "gaps": gaps(s, start, tr), "reversal_bars": reversal_bars(s),
            "patterns": patterns(s, (major, minor), pct, tr), "candles": candles(s, d),
            "rsi": r, "k": k, "d": d, "macd": line, "macd_signal": signal, "adx": adx, "plus": plus, "minus": minus,
            "divergence": divergence(s, major, r, 40, 60), "rule": rule, "bands": bands, "obv": obv(s),
            "up_volume": statistics.median(up_vol) if enough else None,
            "down_volume": statistics.median(down_vol) if enough else None}
    out["rebound"] = rebound(out)
    trough = [p.p for p in major if not p.peak and p.p < price]
    room = (price - trough[-1]) / price if trough else 0
    out["stretched"] = room if r[-1] and d[-1] and r[-1] > 70 and d[-1] > 80 and room > STRETCH[s.interval] else None
    return out


def last_cross(a, b):
    """(bar, direction) of the latest crossing of two lines."""
    for i in range(len(a) - 1, 0, -1):
        if None in (a[i], b[i], a[i - 1], b[i - 1]):
            return None
        if (a[i] > b[i]) != (a[i - 1] > b[i - 1]):
            return i, 1 if a[i] > b[i] else -1
    return None


