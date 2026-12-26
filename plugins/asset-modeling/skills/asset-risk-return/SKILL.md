---
name: asset-risk-return
description: Measure the risk and return of a stock, fund, index, commodity or crypto asset from a CSV of historical prices, giving CAGR, volatility, Sharpe ratio, maximum drawdown, value at risk, and beta against a benchmark. Use when the user has price history and asks how risky or volatile an asset is, how it performed, or how two assets compare.
---

# Asset risk and return

The script does the arithmetic. Never estimate these figures by hand.

1. Get a price CSV with a date column (YYYY-MM-DD) and a price column. Prefer prices adjusted for splits and dividends; if they are unadjusted, say that returns leave out dividends and that splits will distort them.
2. Agree the annual risk-free rate for the asset's currency and state its source.
3. Run it:

   ```
   python "${CLAUDE_SKILL_DIR}/scripts/risk_return.py" prices.csv --risk-free 0.065 --periods 252 --benchmark index.csv
   ```

   - `--periods` is observations per year: 252 daily, 365 daily crypto, 52 weekly, 12 monthly.
   - `--date-col` and `--price-col` default to `date` and `close`, ignoring case.
   - `--benchmark` is optional and uses the same column names.
4. Report the figures with the date range and number of observations.

To compare assets, run each one over the same date range.

## Reading the output

- VaR 95% is the one-period loss exceeded on about 5% of past periods. It says nothing about how bad those periods were.
- With under a year of data, CAGR extrapolates a short period. Say so.
- These describe the past. They are not a forecast or a recommendation to buy or sell.
