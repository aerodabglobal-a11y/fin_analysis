# fin_analysis

Claude plugins for financial analysis and modeling of financial assets. This repo is a plugin marketplace named `fin-analysis`.

## Install

```
/plugin marketplace add aerodabglobal-a11y/fin_analysis
/plugin install asset-modeling@fin-analysis
```

Needs Python 3.10 or later on PATH as `python`. No packages to install.

## Plugins

**asset-modeling**

| Skill | What it does |
|---|---|
| `/asset-modeling:dcf-valuation` | DCF value per share from your assumptions, with a WACC and growth sensitivity table |
| `/asset-modeling:asset-risk-return` | CAGR, volatility, Sharpe, drawdown, VaR and beta from a price CSV |

Claude also picks these up from ordinary requests, such as "build a DCF for this company".

## Develop

```
python -m unittest discover tests
claude plugin validate . --strict
claude --plugin-dir ./plugins/asset-modeling
```

`CLAUDE.md` has the conventions for adding skills and plugins.

Outputs are estimates based on the inputs given, not investment advice.
