# fin_analysis

Claude plugins for financial analysis and modeling of financial assets. This repo is a plugin marketplace named `fin-analysis`.

## Install

```
/plugin marketplace add aerodabglobal-a11y/fin_analysis
/plugin install asset-modeling@fin-analysis
/plugin install jmurphy-analyze@fin-analysis
```

Needs Python 3.10 or later on PATH as `python`. No packages to install.

## Plugins

**asset-modeling**

| Skill | What it does |
|---|---|
| `/asset-modeling:dcf-valuation` | DCF value per share from your assumptions, with a WACC and growth sensitivity table |
| `/asset-modeling:asset-risk-return` | CAGR, volatility, Sharpe, drawdown, VaR and beta from a price CSV |

Claude also picks these up from ordinary requests, such as "build a DCF for this company".

**jmurphy-analyze**

`/jmurphy-analyze reliance` studies a chart by the rules in John J. Murphy's *Technical Analysis of the Financial Markets* and gives the page behind each finding: trend, support and resistance, trendlines, patterns, gaps, targets and what would prove each view wrong. It also writes an HTML report with charts.

| Horizon | Default | Bars |
|---|---|---|
| Short | 6-8 weeks | daily |
| Mid | 6-8 months | weekly |
| Long | 12-18 months | monthly |

For someone who already holds the share, it gives three lines for each horizon: where the book looks to sell into strength, where it protects the rest, and what would prove that wrong. An exit plan adds which of the book's exit rules are on, with tight, medium and loose stop levels. Ask for a past date, such as `/jmurphy-analyze reliance on 7 October 2026`, to see the chart as it stood then.

Add your own durations after the name, such as `/jmurphy-analyze gold short=3w` or `/jmurphy-analyze gold 3m`.

Prices come from Yahoo Finance's public chart service, which is unofficial and meant for personal use, or from your own CSV. In Claude's cloud sessions, allow `query1.finance.yahoo.com` under Settings > Capabilities on claude.ai. Pattern finding is mechanical: it also finds patterns in random prices, so treat a pattern as a question to check, not an answer.

## Develop

```
python -m unittest discover tests
claude plugin validate . --strict
claude --plugin-dir ./plugins/asset-modeling
```

`CLAUDE.md` has the conventions for adding skills and plugins.

Outputs are estimates based on the inputs given, not investment advice.
