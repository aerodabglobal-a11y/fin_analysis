"""HTML report with SVG charts, using no packages and no outside files."""
from html import escape

W, PRICE_H, VOL_H, RSI_H, GAP, LEFT, RIGHT = 1000, 380, 60, 90, 22, 8, 92

CSS = """
:root{--bg:#fff;--ink:#17212b;--mute:#5d6b78;--line:#dde3e8;--card:#f5f7f9;--up:#0f8b6d;--down:#c8414f;--blue:#2e6fbb;--amber:#b87503;--violet:#7a5aa8}
@media(prefers-color-scheme:dark){:root{--bg:#12181e;--ink:#e6ebef;--mute:#9aa7b3;--line:#2c3640;--card:#1a222a;--up:#3cc09c;--down:#f0717d;--blue:#6fa8e8;--amber:#e3a43a;--violet:#b296e0}}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--ink);font:16px/1.5 system-ui,"Segoe UI",sans-serif}
main{max-width:1060px;margin:auto;padding:28px 20px 60px}h1{font-size:28px;margin:0}h2{font-size:22px;margin:44px 0 4px}h3{font-size:16px;margin:22px 0 6px}
p{margin:6px 0}.mute{color:var(--mute)}.wide{overflow-x:auto}table{border-collapse:collapse;width:100%;font-size:15px}
th,td{text-align:left;padding:7px 10px;border-bottom:1px solid var(--line);vertical-align:top}th{color:var(--mute);font-weight:600}
.up{color:var(--up)}.down{color:var(--down)}.flat{color:var(--mute)}b.up,b.down,b.flat{text-transform:capitalize}
svg{width:100%;min-width:720px;height:auto;display:block}svg text{font:13px system-ui,"Segoe UI",sans-serif;fill:var(--mute)}
.key span{margin-right:16px;font-size:14px;color:var(--mute)}.key i{display:inline-block;width:18px;height:3px;vertical-align:middle;margin-right:5px}
a{color:var(--blue)}
.pg{color:var(--mute);white-space:nowrap}
"""


def num(x):
    return f"{x:,.0f}" if abs(x) >= 10000 else f"{x:,.2f}" if abs(x) >= 1 else f"{x:.4g}"


def tone(word):
    return "up" if "bull" in word else "down" if "bear" in word else "flat"


def spread(marks, gap):
    """Move labels apart so that none overlap; marks are [y, ...] lists sorted by y."""
    marks.sort(key=lambda m: m[0])
    for a, b in zip(marks, marks[1:]):
        b[0] = max(b[0], a[0] + gap)
    return marks


def chart(x):
    f = x["facts"]
    s, first = f["series"], f["start"]
    n, bars = len(s), len(s) - f["start"]
    levels = [("up", a) for a in x["above"][:3]] + [("down", a) for a in x["below"][:3]]
    lo, hi = min(s.l[first:]), max(s.h[first:])
    room = 0.35 * (hi - lo)
    targets = [p for p in f["patterns"] if p["state"] == "completed" and p["target"]]
    for v in [p["target"] for p in targets] + [a["low"] for _, a in levels]:
        if lo - room < v < hi + room:
            lo, hi = min(lo, v), max(hi, v)
    pad = 0.04 * (hi - lo)
    lo, hi = lo - pad, hi + pad
    step = (W - LEFT - RIGHT) / bars
    X = lambda i: LEFT + (i - first + 0.5) * step
    Y = lambda p: 10 + (hi - p) / (hi - lo) * PRICE_H
    edge, out = W - RIGHT, []

    def path(points, color, width=1.6, dash=""):
        pts = " ".join(f"{a:.1f},{b:.1f}" for a, b in points)
        out.append(f'<polyline points="{pts}" fill="none" stroke="var(--{color})" stroke-width="{width}"'
                   + (f' stroke-dasharray="{dash}"' if dash else "") + "/>")
    out.append(f'<clipPath id="c{x["interval"]}"><rect x="{LEFT}" y="10" width="{edge - LEFT}" height="{PRICE_H}"/></clipPath>')
    labels = []
    for side, a in levels:
        y1, y2 = Y(a["high"]), Y(a["low"])
        if y2 < 10 or y1 > 10 + PRICE_H:
            continue
        color = "down" if side == "up" else "up"
        out.append(f'<rect x="{LEFT}" y="{y1:.1f}" width="{edge - LEFT}" height="{max(1.5, y2 - y1):.1f}" fill="var(--{color})" opacity="{.28 if a["tools"] > 1 else .16}"/>')
        labels.append([(y1 + y2) / 2, num((a["low"] + a["high"]) / 2), color])
    out.append(f'<g clip-path="url(#c{x["interval"]})">')
    for i in range(first, n):
        c, px = "up" if s.c[i] >= s.o[i] else "down", X(i)
        w = max(1, min(2.4, step * .3))
        t = step * .38
        out.append(f'<path d="M{px:.1f} {Y(s.h[i]):.1f}V{Y(s.l[i]):.1f}M{px - t:.1f} {Y(s.o[i]):.1f}H{px:.1f}M{px:.1f} {Y(s.c[i]):.1f}H{px + t:.1f}" stroke="var(--{c})" stroke-width="{w:.1f}" fill="none"/>')
    for key in ("up_line", "down_line"):
        line = f[key]
        if line:
            spots = range(max(first, line["from"]), n)
            path([(X(i), Y(line["line"](i))) for i in spots], "blue", 2, "6 5" if line["broken"] else "")
    if f["channel"]:
        line = f["up_line"] if f["channel"]["offset"] > 0 else f["down_line"]
        path([(X(i), Y(line["line"](i) + f["channel"]["offset"])) for i in range(line["from"], n)], "blue", 1.4, "2 5")
    k = {"1d": 50, "1wk": 40}.get(x["interval"])
    if k:
        path([(X(i), Y(sum(s.c[i - k + 1:i + 1]) / k)) for i in range(max(first, k - 1), n)], "amber", 1.8)
    for p in f["patterns"]:
        if p["state"] != "failed":
            path([(X(i), Y(v)) for i, v in p["points"]], "violet", 2.4)
            for a, b, c, d in p.get("lines", []):
                path([(X(a), Y(b)), (X(c), Y(d))], "violet", 1.4, "4 4")
            i, v = max(p["points"], key=lambda q: q[1])
            at = min(max(X(i), 120), edge - 120)
            out.append(f'<text x="{at:.0f}" y="{max(22, Y(v) - 9):.0f}" text-anchor="middle" style="fill:var(--violet);font-weight:600">{escape(p["name"])}{" (forming)" if p["state"] == "forming" else ""}</text>')
    out.append("</g>")
    for p in targets:
        if lo < p["target"] < hi:
            path([(X(p["signal"]), Y(p["target"])), (edge, Y(p["target"]))], "violet", 1.6, "8 4")
            labels.append([Y(p["target"]), num(p["target"]) + " target", "violet"])
    labels.append([Y(f["price"]), num(f["price"]) + " now", "ink"])
    for y, text, color in spread(labels, 15):
        out.append(f'<text x="{edge + 5}" y="{y + 4:.0f}" style="fill:var(--{color});font-weight:{700 if color == "ink" else 500}">{text}</text>')
    base = 10 + PRICE_H + GAP
    if s.has_volume:
        top = max(s.v[first:])
        for i in range(first, n):
            h = s.v[i] / top * VOL_H
            c = "up" if s.c[i] >= s.c[max(0, i - 1)] else "down"
            out.append(f'<rect x="{X(i) - step * .35:.1f}" y="{base + VOL_H - h:.1f}" width="{step * .7:.1f}" height="{h:.1f}" fill="var(--{c})" opacity=".55"/>')
        out.append(f'<text x="{edge + 5}" y="{base + 14}">Volume</text>')
        base += VOL_H + GAP
    R = lambda v: base + (100 - v) / 100 * RSI_H
    for v in (30, 70):
        path([(LEFT, R(v)), (edge, R(v))], "line", 1.2)
        out.append(f'<text x="{edge + 5}" y="{R(v) + 4:.0f}">{v}{" RSI" if v == 70 else ""}</text>')
    path([(X(i), R(f["rsi"][i])) for i in range(first, n) if f["rsi"][i] is not None], "blue", 1.6)
    base += RSI_H + 18
    for q in range(6):
        i = first + round(q * (bars - 1) / 5)
        anchor = "start" if q == 0 else "end" if q == 5 else "middle"
        out.append(f'<text x="{X(i):.0f}" y="{base}" text-anchor="{anchor}">{s.dates[i].strftime("%d %b %Y" if x["interval"] == "1d" else "%b %Y")}</text>')
    title = f"{x['name']} chart with trendlines, patterns and support and resistance areas"
    return f'<svg viewBox="0 0 {W} {base + 8:.0f}" role="img" aria-label="{escape(title)}">{"".join(out)}</svg>'


def pages(p):
    return f'<span class="pg">p. {escape(p)}</span>'


def exits(plan):
    from analyze import exit_lines
    s, price = plan["facts"]["series"], plan["facts"]["price"]
    b = ["<h2 id='exit'>Exit plan</h2><p class='mute'>For someone who already holds it. From daily bars.</p>"]
    b += [f"<p>{escape(q)}</p>" for q in exit_lines(plan)]
    b.append("<h3>Stop levels</h3><div class='wide'><table><tr><th>Stop</th><th>Level</th><th>From here</th><th>Set by</th><th></th></tr>")
    b += [f"<tr><td>{name.capitalize()}</td><td>{num(level)}</td><td>{level / price - 1:.0%}</td><td>{escape(why.capitalize())}</td><td>{pages(pg)}</td></tr>"
          for name, why, level, pg in plan["stops"]]
    b.append("</table></div><p class='mute'>The book splits a holding: a tight stop on one part, a loose one on the rest (p. 398-399). A tight stop gives more false alarms.</p>"
             "<h3>Exit rules</h3><div class='wide'><table><tr><th>Rule</th><th>Now</th><th>Signals in the period studied</th><th></th></tr>")
    b += [f"<tr><td>{escape(name)}</td><td class='{'flat' if i is None else 'down'}'>{'No signal' if i is None else f'Exit since {s.dates[i]:%d %b %Y}, at {num(s.c[i])}'}</td>"
          f"<td>{times}</td><td>{pages(pg)}</td></tr>" for name, pg, i, times in plan["signals"]]
    return "".join(b) + "</table></div>"


def page(results, notes, meta, plan=None):
    from analyze import BARS, FILTER, band, holder_note, holding, pattern_line, readings, stretch_note
    e, name = escape, meta.get("name") or meta.get("symbol") or "Price file"
    last = results[0]["facts"]
    b = [f"<main><h1>{e(name)}</h1><p class='mute'>{e(meta.get('symbol', ''))} · {num(last['price'])} {e(meta.get('currency', ''))} "
         f"at the close of {last['series'].dates[-1]:%d %B %Y} · studied by the rules in John J. Murphy's "
         "<i>Technical Analysis of the Financial Markets</i>. Page numbers refer to that book.</p>",
         "<div class='wide'><table><tr><th>Horizon</th><th>Reading</th><th>Trend</th><th>Next area above</th><th>Next area below</th></tr>"]
    for x in results:
        b.append(f"<tr><td>{e(x['name'].capitalize())}<br><span class='mute'>{e(x['label'])}</span></td><td><b class='{tone(x['verdict'])}'>{x['verdict']}</b>{'<br>stretched' if x['facts']['stretched'] else ''}</td>"
                 f"<td>{x['facts']['trend']['direction']}</td><td>{band(x['above'][0]) if x['above'] else 'none in view'}</td>"
                 f"<td>{band(x['below'][0]) if x['below'] else 'none in view'}</td></tr>")
    b.append("</table></div>")
    b.append("<h2>If you hold this share</h2>")
    if plan:
        b.append(f"<p>{e(holder_note(results, plan).removeprefix('For a holder: '))} <a href='#exit'>See the exit plan</a>.</p>")
    b.append("<div class='wide'><table><tr><th>Horizon</th><th>Sell into strength</th><th>Protect the rest</th><th>Proved wrong by</th></tr>")
    for x in results:
        cells = "".join(f"<td>{e(text[:1].upper() + text[1:])}. {pages(pg)}</td>" for _, text, pg in holding(x))
        b.append(f"<tr><td>{e(x['name'].capitalize())}<br><span class='mute'>{e(x['label'])}</span></td>{cells}</tr>")
    b.append("</table></div><p class='mute'>These are the levels the book's rules give, not an instruction to sell. A stop may not fill near its level when price jumps.</p>")
    for x in results:
        f, s = x["facts"], x["facts"]["series"]
        b.append(f"<h2>{e(x['name'].capitalize())}: next {e(x['label'])}</h2><p class='mute'>To {x['until'][1]:%d %B %Y}. {BARS[x['interval']].capitalize()} bars. "
                 f"Reading: <b class='{tone(x['verdict'])}'>{x['verdict']}</b>.{' The last bar is unfinished.' if s.partial else ''}</p>")
        if f["stretched"]:
            b.append(f"<p><b>Warning:</b> {e(stretch_note(f))} (p. 244-246, 399).</p>")
        b.append(f"<div class='wide'>{chart(x)}</div><p class='key'><span><i style='background:var(--down)'></i>Resistance</span><span><i style='background:var(--up)'></i>Support</span>"
                 "<span><i style='background:var(--blue)'></i>Trendline (dashed once broken)</span>"
                 + (f"<span><i style='background:var(--amber)'></i>{'50-day' if x['interval'] == '1d' else '40-week'} average</span>" if x["interval"] != "1mo" else "")
                 + "<span><i style='background:var(--violet)'></i>Pattern and target</span></p>")
        b.append("<h3>Evidence</h3><div class='wide'><table>")
        for d, w, text, pg in sorted(x["evidence"], key=lambda v: (-abs(v[0]), -v[1])):
            word, cls = (("Bullish", "up") if d > 0 else ("Bearish", "down") if d < 0 else ("Neutral", "flat"))
            b.append(f"<tr><td class='{cls}'>{word}</td><td>{e(text)}</td><td>{pages(pg)}</td></tr>")
        b.append("</table></div><h3>Patterns</h3>")
        b += [f"<p>{e(pattern_line(p, s)[:1].upper() + pattern_line(p, s)[1:])}</p>" for p in f["patterns"]] or ["<p>None that meets the book's rules.</p>"]
        b.append("<h3>What would come next</h3><div class='wide'><table><tr><th>If price goes</th><th>First sign</th><th>Confirmed by</th><th>Levels on the way</th><th>Wrong if</th><th>Reward to risk</th></tr>")
        for way, y in x["scenarios"].items():
            side = "above" if way == "up" else "below"
            stops = "<br>".join(f"{num(p)} <span class='mute'>{e(w)}, p. {g}</span>" for p, w, g in y["targets"]) or "None in view"
            b.append(f"<tr><td class='{way}'>{'Higher' if way == 'up' else 'Lower'}</td><td>{f'A close {side} ' + num(y['sign']) if y['sign'] else '–'}</td><td>{f'A close {side} ' + num(y['confirm']) if y['confirm'] else 'No level in view'}</td><td>{stops}</td>"
                     f"<td>{('Below ' if way == 'up' else 'Above ') + num(y['wrong']) if y['wrong'] else 'No level in view'}</td><td>{'%.1f to 1, to %s' % (y['ratio'], num(y['goal'])) if y['ratio'] is not None else '–'}</td></tr>")
        b.append(f"</table></div><p class='mute'>Confirmation adds the book's {FILTER[x['interval']]:.0%} filter (p. 71). It asks for a reward of at least 3 to 1 (p. 397).</p><h3>Other readings</h3><ul>")
        b += [f"<li>{e(r)}</li>" for r in readings(f)] + ["</ul>"]
    if plan:
        b.append(exits(plan))
    if notes:
        b.append("<h3>About the data</h3><ul>" + "".join(f"<li>{e(n)}</li>" for n in notes) + "</ul>")
    b.append("<p class='mute'>This describes what the chart shows under the book's rules. Patterns fail and targets are missed. The readings combine evidence with weights chosen for this tool, "
             "not by Murphy. It is analysis for study, not advice to buy or sell.</p></main>")
    return (f"<!DOCTYPE html><html lang='en'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{e(name)} chart study</title><style>{CSS}</style></head><body>{''.join(b)}</body></html>")
