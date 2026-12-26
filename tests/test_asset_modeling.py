import json
import math
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[1] / "plugins" / "asset-modeling" / "skills"
for skill in ("dcf-valuation", "asset-risk-return"):
    sys.path.insert(0, str(SKILLS / skill / "scripts"))

import dcf
import risk_return as rr

# Zero growth, no reinvestment: FCF is 100 forever, so EV is 100 / 0.10 = 1000.
PERPETUITY = {"base_revenue": 1000, "revenue_growth": [0, 0, 0], "ebit_margin": 0.125,
              "tax_rate": 0.2, "da_pct": 0.05, "capex_pct": 0.05, "nwc_pct": 0.1,
              "wacc": 0.10, "terminal_growth": 0, "net_debt": 200, "shares": 10}


class Dcf(unittest.TestCase):
    def test_perpetuity(self):
        r = dcf.value(PERPETUITY)
        self.assertAlmostEqual(r["enterprise_value"], 1000)
        self.assertAlmostEqual(r["value_per_share"], 80)

    def test_mid_year_adds_half_a_year(self):
        r = dcf.value({**PERPETUITY, "mid_year": True})
        self.assertAlmostEqual(r["enterprise_value"], 1000 * math.sqrt(1.1))

    def test_constant_growth_matches_gordon(self):
        r = dcf.value({**PERPETUITY, "revenue_growth": [0.04] * 5, "terminal_growth": 0.04})
        first = 1040 * 0.125 * 0.8 - 40 * 0.1
        self.assertAlmostEqual(r["enterprise_value"], first / (0.10 - 0.04))

    def test_bad_inputs(self):
        for change in ({"wacc": 12}, {"terminal_growth": 0.10}, {"ebit_margin": [0.1]},
                       {"typo": 1}, {"shares": 0}, {"tax_rate": "25%"}):
            with self.subTest(change), self.assertRaises(ValueError):
                dcf.value({**PERPETUITY, **change})

    def test_example_and_sensitivity_centre(self):
        inputs = json.loads((SKILLS / "dcf-valuation/examples/inputs.json").read_text("utf-8"))
        centre = dcf.sensitivity(inputs)["value_per_share"][2][2]
        self.assertAlmostEqual(centre, dcf.value(inputs)["value_per_share"])


class RiskReturn(unittest.TestCase):
    def series(self, prices):
        return {date(2025, 1, i + 1): p for i, p in enumerate(prices)}

    def test_drawdown_and_total_return(self):
        r = rr.analyse(self.series([100, 120, 90, 110]), 0)
        self.assertAlmostEqual(r["max_drawdown"], -0.25)
        self.assertAlmostEqual(r["total_return"], 0.10)

    def test_cagr_uses_calendar_time(self):
        s = {date(2021, 1, 1): 100, date(2023, 1, 1): 110, date(2025, 1, 1): 146.41}
        self.assertAlmostEqual(rr.analyse(s, 0)["cagr"], 0.10, places=6)

    def test_beta_of_doubled_returns(self):
        moves = [0.01, -0.02, 0.03, 0.005]
        a, b = [100], [100]
        for m in moves:
            a.append(a[-1] * (1 + 2 * m))
            b.append(b[-1] * (1 + m))
        r = rr.analyse(self.series(a), 0, benchmark=self.series(b))
        self.assertAlmostEqual(r["beta"], 2)
        self.assertAlmostEqual(r["correlation"], 1)

    def test_flat_prices_have_no_sharpe(self):
        self.assertIsNone(rr.analyse(self.series([5, 5, 5]), 0.05)["sharpe"])

    def test_load_sorts_and_rejects_bad_rows(self):
        with tempfile.TemporaryDirectory() as d:
            f = Path(d) / "p.csv"
            f.write_text('Date,Close\n2025-01-03,"1,200"\n2025-01-01,1000\n2025-01-02,1100\n')
            self.assertEqual(list(rr.load(f).values()), [1000, 1100, 1200])
            for bad in ("2025-01-01,5", "2025-01-04,0", "2025-01-04,", "04/01/2025,5"):
                f.write_text(f"date,close\n2025-01-01,1\n2025-01-02,2\n2025-01-03,3\n{bad}\n")
                with self.subTest(bad), self.assertRaises(ValueError):
                    rr.load(f)


if __name__ == "__main__":
    unittest.main()
