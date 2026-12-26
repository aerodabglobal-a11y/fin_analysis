---
name: jmurphy-analyze
description: Technical chart analysis of a share, index, commodity, currency or crypto asset using only the rules in John J. Murphy's book Technical Analysis of the Financial Markets, giving trend, support and resistance, trendlines, chart patterns, gaps, targets, scenarios and an exit plan for the short (6-8 weeks), mid (6-8 months) and long term (12-18 months), with a page of the book for every finding. Use when the user types /jmurphy-analyze with a name, or asks for a Murphy-style or by-the-book technical or chart analysis, chart patterns, support and resistance, price targets or exit and stop levels, or how a chart looked on a past date.
argument-hint: <share, index or commodity name> [durations, such as short=4w or 3m] [on a past date]
---

# Murphy chart analysis

Request: $ARGUMENTS

The scripts read the prices and apply the rules. Never judge a pattern, level, indicator or target by eye or from memory, and never quote a price they did not print. If `python` is missing, use `python3`.

## 1. Find the symbol

If no name was given, ask for one. Otherwise:

```
python "${CLAUDE_SKILL_DIR}/scripts/prices.py" find "<name>"
```

Skip this when the user gave an exact symbol such as `RELIANCE.NS`, `AAPL` or `GC=F`. Pick the main listing. For an Indian company listed on both exchanges, use NSE (`.NS`). If two different companies fit, ask which one. Say in the answer which symbol you used.

Commodities resolve to US futures priced in dollars. If the user wants an Indian (MCX) price, say that this is the dollar contract and offer to read a CSV of the MCX price instead.

## 2. Get the prices

```
python "${CLAUDE_SKILL_DIR}/scripts/prices.py" get <SYMBOL> --out prices.csv
```

If either command prints `network:`, the session cannot reach the price source. Take the first of these that works:

1. If a browser tool is available, follow `${CLAUDE_SKILL_DIR}/references/browser-prices.md`.
2. Ask the user for a CSV with date, open, high, low, close and volume columns, daily, ideally ten years or more.

Then tell the user, once, that they can avoid this in cloud sessions by adding `query1.finance.yahoo.com` to the allowed domains in Settings > Capabilities on claude.ai. Never go on with remembered or guessed prices.

## 3. Run the study

```
python "${CLAUDE_SKILL_DIR}/scripts/analyze.py" prices.csv --html <SYMBOL>-chart-study.html
```

The default horizons are `short=6-8w,mid=6-8m,long=12-18m`. If the user named durations, pass them: `--horizons "short=3-4w,mid=6-8m,long=12-18m"`, or `--horizons 3m` for one horizon only. Horizons up to 3 months use daily bars, up to 10 months weekly, and longer ones monthly.

**Past dates.** To see the chart as it stood on an earlier day, add `--as-of YYYY-MM-DD`. Nothing later is used. Do this whenever the user asks what the analysis would have said at a peak, on a results day or on any past date, and give each date its own `--html` file name. If the date comes from an event, look the event's date up and cite it. Report what the study showed that day, including where it was wrong, and only then say what happened next.

If a horizon fails for lack of history, run the others and say which was left out and why.

## 4. Interpret

Read `${CLAUDE_SKILL_DIR}/references/rules.md` before writing. Work from the long horizon down to the short one, as the book does (p. 181-186), and settle these points:

- **Do the horizons agree?** When they do not, say so plainly. Usually a short move is a correction inside the larger trend.
- **What outweighs what?** Trend and completed patterns come before moving averages, and averages before oscillators. An oversold reading in a downtrend is not a buy signal.
- **What is unconfirmed?** A forming pattern is a possibility, not a signal. Mark provisional signals, two-point trendlines and patterns already mostly undone by later prices as weak.
- **Where do tools agree?** An area backed by several tools matters more than one with a single reason.

- **Is it stretched?** A "stretched" warning means the trend is up but overbought, with the level that proves it wrong far below. Say this beside the word bullish, never in place of it.
- **Does the exit plan disagree?** The horizon readings follow the trend and turn late. The exit rules turn earlier and give more false alarms. When a bullish reading comes with four or more exit rules on, or a bounce inside the 40-60% zone, lead with that conflict.

Use only this book's concepts. Leave out news, earnings, valuation, analyst targets and the user's own holdings, even if you know them. If the user asks for those, keep them in a separate, labelled section.

## 5. Answer

Show the HTML report with whatever this session offers for showing a file. In the reply, keep it short and plain:

1. One or two sentences with the overall reading, the price and its date.
2. A table with a row per horizon: reading, trend, key support, key resistance, target or next level, and the level that proves the reading wrong.
3. For each horizon, two to four sentences: the main reasons, any pattern with its state and target, and the most likely path with what would change it. Give page references as (p. 103).
4. "If you hold it", for every horizon, from the section of that name: **Sell into strength**, **Protect the rest** and **Proved wrong by**, with the levels as printed. Add in one line how many exit rules are on. Put this straight after the table when the user holds the share or asks about getting out, and then also give the tight, medium and loose stops and the false-alarm counts.
5. What the evidence disagrees on, and any data notes that matter.

Rules for the wording:

- Targets are the book's *minimum* measured objectives. Say "minimum target", with the page, and only for completed patterns. For a forming pattern say "would point to".
- Never invent a probability. The score is a weighing of evidence, with weights chosen by this plugin, not by Murphy.
- State both scenarios for each horizon, even when the reading is clear.
- "Sell into strength" and stop levels are where the book's rules point, not an instruction to sell. The user decides. Say that tight stops give more false alarms, and that a stop may not fill when a share trades at a single price all day.
- Explain a term in a few words the first time it appears.
- Describe and explain; do not tell the user to buy, sell or hold. Close with one line saying that this is a reading of the chart, and that patterns fail and targets are missed.
- Paraphrase the book. Do not quote passages from it.
