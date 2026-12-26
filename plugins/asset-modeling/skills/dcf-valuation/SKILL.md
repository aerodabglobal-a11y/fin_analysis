---
name: dcf-valuation
description: Build a discounted cash flow (DCF) valuation of a company from revenue, margin and WACC assumptions, giving enterprise value, equity value, value per share and a sensitivity table. Use when the user asks for a DCF, intrinsic or fair value, or how a valuation changes with WACC or growth.
---

# DCF valuation

The script does the arithmetic. Never compute the valuation by hand.

1. Collect the inputs below. Take historical figures from filings or files the user provides, and record the source and period of each one.
2. Where an input is missing, propose a value, label it as an assumption and say why. Never present an assumption as a reported figure.
3. Write the inputs to a JSON file in the user's working folder, starting from `${CLAUDE_SKILL_DIR}/examples/inputs.json`.
4. Run it:

   ```
   python "${CLAUDE_SKILL_DIR}/scripts/dcf.py" inputs.json
   ```

5. Report value per share, the sensitivity table, the assumptions with their sources, and any warnings the script printed.

## Inputs

Rates are decimals (0.12 means 12%). Money fields and `shares` must use the same scale: revenue in ₹ crore needs shares in crore.

| Field | Meaning |
|---|---|
| `base_revenue` | Last actual annual revenue |
| `revenue_growth` | List with one growth rate per forecast year; its length sets the horizon |
| `ebit_margin`, `tax_rate`, `da_pct`, `capex_pct` | One number, or a list with one per year. D&A and capex are shares of revenue |
| `nwc_pct` | Net working capital needed per unit of added revenue |
| `wacc`, `terminal_growth` | Discount rate and perpetual growth; WACC must be higher |
| `net_debt` | Debt less cash; negative for net cash |
| `shares` | Diluted shares outstanding |
| `mid_year` | Optional, default false. Discounts flows from the middle of each year |
| `currency` | Optional label |

## Limits

- Not suitable for banks, insurers and other lenders, whose debt is operating. Say so and suggest a dividend discount or excess return model.
- The final forecast year should look steady: its margin, capex and D&A carry on forever in the terminal value.
- The output is an estimate driven by the assumptions, not a recommendation to buy or sell.
