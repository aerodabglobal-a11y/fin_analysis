import sys
import unittest
from datetime import date, timedelta
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parents[1] / "plugins/jmurphy-analyze/skills/jmurphy-analyze/scripts"
sys.path.insert(0, str(SCRIPTS))

import analyze
import prices
import report
import study


def path(points, wiggle=0.3, volume=None, interval="1d"):
    """Bars that walk in straight lines through (bar, price) points, so every answer is known."""
    rows, day = [], date(2024, 1, 1)
    for (a, p), (b, q) in zip(points, points[1:]):
        for i in range(a, b):
            o, c = p + (q - p) * (i - a) / (b - a), p + (q - p) * (i + 1 - a) / (b - a)
            rows.append((day + timedelta(days=i), o, max(o, c) + wiggle, min(o, c) - wiggle, c,
                         (volume or (lambda i: 1000))(i)))
    return prices.Series(interval, rows)


def found(s, name):
    return next((p for p in study.study(s)["patterns"] if p["name"] == name), None)


class Patterns(unittest.TestCase):
    TOP = [(0, 60), (40, 100), (55, 85), (70, 100), (90, 85)]

    def test_double_top_waits_for_the_break(self):
        p = found(path(self.TOP[:-1] + [(82, 88)]), "double top")
        self.assertEqual(p["state"], "forming")
        self.assertAlmostEqual(p["level"], 84.7)                       # the low of the middle trough
        self.assertAlmostEqual(p["would_target"], 84.7 - (100.3 - 84.7))

    def test_double_top_completed_target(self):
        p = found(path(self.TOP + [(96, 80)]), "double top")
        self.assertEqual(p["state"], "completed")
        self.assertAlmostEqual(p["target"], 69.1)                      # height 15.6 taken off 84.7
        p = found(path(self.TOP + [(106, 68)]), "double top")
        self.assertEqual(p["state"], "completed, target reached")

    def test_failed_double_top(self):
        p = found(path(self.TOP + [(96, 80), (106, 95)]), "double top")
        self.assertEqual(p["state"], "failed")

    def test_no_top_without_a_prior_rise(self):
        flat = [(0, 100), (15, 85), (30, 100), (45, 85), (60, 100), (75, 85), (81, 80)]
        self.assertIsNone(found(path(flat), "double top"))

    def test_head_and_shoulders_measures_from_the_neckline(self):
        s = path([(0, 60), (30, 100), (40, 90), (52, 115), (64, 90), (74, 100), (86, 86)])
        p = found(s, "head and shoulders top")
        self.assertEqual(p["state"], "completed")
        self.assertAlmostEqual(p["target"], 89.7 - (115.3 - 89.7))

    def test_inverse_head_and_shoulders(self):
        s = path([(0, 140), (30, 100), (40, 110), (52, 85), (64, 110), (74, 100), (86, 114)])
        p = found(s, "inverse head and shoulders")
        self.assertEqual(p["state"], "completed")
        self.assertAlmostEqual(p["target"], 110.3 + (110.3 - 84.7))

    def test_ascending_triangle(self):
        s = path([(0, 60), (30, 100), (42, 82), (54, 100), (64, 88), (74, 100), (82, 94), (92, 106)])
        p = found(s, "ascending triangle")
        self.assertEqual(p["state"], "completed")
        self.assertFalse(p["down"])
        self.assertGreater(p["target"], 115)

    def test_rectangle_height(self):
        s = path([(0, 60), (30, 100), (40, 90), (50, 100), (60, 90), (70, 100), (80, 90), (92, 103)])
        p = found(s, "rectangle")
        self.assertEqual((p["state"], p["down"]), ("completed", False))
        self.assertAlmostEqual(p["target"], 100.3 + 10.6, places=3)


class Rules(unittest.TestCase):
    def test_trend_needs_both_peaks_and_troughs(self):
        up = study.study(path([(0, 100), (15, 120), (25, 110), (40, 135), (50, 124), (65, 150), (70, 140)]))
        down = study.study(path([(0, 200), (15, 170), (25, 185), (40, 150), (50, 168), (65, 130), (70, 138)]))
        self.assertEqual((up["trend"]["direction"], down["trend"]["direction"]), ("up", "down"))

    def test_broken_trough_ends_the_uptrend(self):
        s = path([(0, 90), (15, 120), (25, 108), (40, 140), (52, 126), (64, 139), (80, 115)])
        self.assertEqual(study.study(s)["trend"]["direction"], "down")

    def test_filters(self):
        s = path([(0, 100), (45, 100)])
        s.c[20], s.c[21] = 99.5, 100.5                                  # one close, half a percent: no break
        self.assertIsNone(study.breach(s, 0, lambda i: 100, True, 0.01))
        s.c[21] = 99.6
        self.assertEqual(study.breach(s, 0, lambda i: 100, True, 0.01), (21, "two closes beyond"))
        s.c[20] = 98.9
        self.assertEqual(study.breach(s, 0, lambda i: 100, True, 0.01)[0], 20)

    def test_retracement_levels(self):
        r = study.retracement(path([(0, 240), (30, 300), (45, 270)], wiggle=0), 0)
        self.assertTrue(r["up"])
        self.assertAlmostEqual(r["marks"]["50%"], 270)
        self.assertAlmostEqual(r["marks"]["66%"], 260)
        self.assertAlmostEqual(r["now"], 0.5)
        r = study.retracement(path([(0, 300), (30, 240), (45, 255)], wiggle=0), 0)
        self.assertAlmostEqual(r["now"], 0.25)
        self.assertAlmostEqual(r["marks"]["33%"], 260)

    def test_trendline_value(self):
        s = path([(0, 95), (10, 110), (20, 100), (35, 130), (50, 115), (65, 145), (72, 138)])
        line = study.study(s)["up_line"]
        self.assertIsNone(line["broken"])
        self.assertAlmostEqual(line["line"](50) - line["line"](20), 15, places=6)

    def test_breakaway_gap(self):
        s = path([(0, 98), (10, 102), (20, 98), (30, 102), (40, 98), (45, 101)], volume=lambda i: 1000)
        day, rows = s.dates[-1], list(zip(s.dates, s.o, s.h, s.l, s.c, s.v))
        rows.append((day + timedelta(1), 106, 109, 105.5, 108.5, 3000))
        g = study.study(prices.Series("1d", rows))["gaps"][-1]
        self.assertEqual((g["kind"], g["state"], g["heavy"]), ("breakaway", "open", True))

    def test_round_numbers(self):
        self.assertEqual([study.round_step(p) for p in (85, 1228, 24500)], [5, 100, 2500])


class Indicators(unittest.TestCase):
    def test_rsi(self):
        self.assertEqual(study.rsi(list(range(1, 30)))[-1], 100)
        self.assertEqual(study.rsi([5.0] * 30)[-1], 50)
        self.assertAlmostEqual(study.rsi([10] + [11, 10] * 7)[14], 50)

    def test_stochastic_and_averages(self):
        s = path([(0, 100), (40, 140)], wiggle=0)
        self.assertEqual(study.stochastic(s)[0][-1], 100)
        self.assertEqual(study.sma([1, 2, 3, 4], 2), [None, 1.5, 2.5, 3.5])
        self.assertAlmostEqual(study.ema([1, 4], 2)[-1], 3)

    def test_adx_in_a_pure_trend(self):
        plus, minus, adx = study.directional(path([(0, 100), (60, 160)], wiggle=0.5))
        self.assertAlmostEqual(adx[-1], 100)
        self.assertEqual(minus[-1], 0)

    def test_obv(self):
        s = path([(0, 10), (2, 12), (3, 11)], volume=lambda i: 5)
        self.assertEqual(study.obv(s), [0, 5, 0])


class Data(unittest.TestCase):
    HEAD = "date,open,high,low,close,volume\n"

    def test_weekly_and_monthly_bars(self):
        days = "".join(f"2026-06-{d:02d},{d},{d + 1},{d - .5},{d + .5},10\n" for d in (1, 2, 3, 4, 5, 8, 9))
        s, _ = prices.parse(self.HEAD + days, today=date(2026, 6, 9))
        w = s["1wk"]
        self.assertEqual((w.o[0], w.h[0], w.l[0], w.c[0], w.v[0]), (1, 6, .5, 5.5, 50))
        self.assertTrue(w.partial and s["1mo"].partial and len(s["1mo"]) == 1)
        self.assertFalse(prices.parse(self.HEAD + days, today=date(2026, 7, 1))[0]["1mo"].partial)

    def test_source_reply(self):
        reply = {"chart": {"error": None, "result": [{
            "meta": {"symbol": "X", "gmtoffset": -18000},
            # midnight in New York on Monday 8 June 2026 (summer time) and Tuesday 6 January 2026 (winter)
            "timestamp": [1780891200, 1767675600, 1767762000],
            "indicators": {"quote": [{"open": [1, 1, None], "high": [2, 2, None], "low": [1, 1, None],
                                      "close": [2, 2, None], "volume": [3, 3, None]}]}}]}}
        rows = prices.chart_text(reply, "1d").splitlines()[1:]
        self.assertEqual([r[:10] for r in rows], ["2026-06-08", "2026-01-06"])

    def test_volume_unit_and_empty_days(self):
        text = "#symbol=X;interval=1d;volume_unit=1000\n2026-06-01,1,2,1,2,5\n2026-06-02,2,2,2,2,0\n"
        s, notes = prices.parse(text)
        self.assertEqual((s["1d"].v, len(notes)), ([5000], 3))

    def test_bad_rows(self):
        for bad in ("2026-06-01,1,2,1,-2,5", "2026-06-01,1,2,1,x,5", "01/06/2026,1,2,1,2,5",
                    "2026-06-01,1,2,1,2,5\n2026-06-01,1,2,1,2,5\n2026-06-02,1,2,1,2,5"):
            with self.subTest(bad), self.assertRaises(ValueError):
                prices.parse(self.HEAD + bad)
        with self.assertRaises(ValueError):
            prices.parse("date,close\n2026-06-01,5\n")


class Exits(unittest.TestCase):
    def test_parabolic_follows_a_trend_and_then_turns(self):
        rise = study.parabolic(path([(0, 100), (40, 140)], wiggle=0.2))
        self.assertFalse(any(rise))
        turn = study.parabolic(path([(0, 100), (40, 140), (60, 120)], wiggle=0.2))
        self.assertFalse(turn[39])
        self.assertTrue(turn[-1])

    def test_exit_rules_after_a_turn(self):
        s = path([(0, 60), (70, 130), (90, 110)])
        on = {name: since for name, _, since, _ in study.exit_signals(s)}
        # Peak bar 69 has a low of 128.7. Bar 74 is the first below the low of the five bars before it.
        first = next(i for i in range(70, 90) if s.l[i] < min(s.l[i - 5:i]))
        self.assertEqual(on["One-week low broken"], first)
        self.assertIsNotNone(on["RSI came back below 70"])
        self.assertTrue(all(v is None for v in (q[2] for q in study.exit_signals(path([(0, 60), (90, 150)])))))

    def test_stop_levels(self):
        f = study.study(path([(0, 60), (30, 100), (45, 80), (70, 130)]))
        got = {name: level for name, _, level, _ in study.stops(f)}
        self.assertAlmostEqual(got["loose"], 79.7)
        self.assertAlmostEqual(got["tight"], 130 - 5 * 2 - 0.3)     # two a bar, five bars back
        self.assertAlmostEqual(got["medium"], 130 - 10 * 2 - 0.3)

    def test_loose_stop_is_never_above_the_medium_one(self):
        f = study.study(path([(0, 60), (30, 100), (45, 80), (66, 130), (70, 112), (71, 113)]))
        tight, medium, loose = (level for _, _, level, _ in study.stops(f))
        self.assertAlmostEqual(tight, 111.7)
        self.assertTrue(tight >= medium >= loose)

    def test_bounce_zone(self):
        f = study.study(path([(0, 60), (40, 150), (55, 110), (62, 130)], wiggle=0))
        b = f["rebound"]
        self.assertTrue(b["bounce"] and b["inside"])
        self.assertAlmostEqual(b["now"], 0.5)                       # 20 back out of a fall of 40
        self.assertEqual([round(x, 6) for x in b["zone"]], [126, 134])

    def test_stretched_needs_distance_and_momentum(self):
        far = study.study(path([(0, 100), (30, 120), (40, 110), (70, 170)]))
        self.assertAlmostEqual(far["stretched"], (170 - 109.7) / 170)
        self.assertIsNone(study.study(path([(0, 100), (30, 120), (40, 110), (70, 170), (82, 150)]))["stretched"])

    def test_one_break_counts_once(self):
        s = path([(0, 60), (40, 100), (55, 85), (70, 100), (90, 85), (96, 80)])
        f = study.study(s)
        twin = dict(next(p for p in f["patterns"] if p["state"] == "completed"), name="twin")
        before = analyze.verdict(analyze.evidence(f, None))[1]
        f["patterns"].append(twin)
        items = analyze.evidence(f, None)
        self.assertEqual(analyze.verdict(items)[1], before)
        self.assertTrue(any("not counted again" in i[2] for i in items))

    def test_one_huge_bar_does_not_decide_volume(self):
        s = path([(0, 100), (3, 103), (6, 100)] + [(6 + 3 * k, 103 if k % 2 else 100) for k in range(1, 16)],
                 volume=lambda i: 10 ** 9 if i == 49 else 1000)
        f = study.study(s)
        self.assertEqual(f["up_volume"], f["down_volume"])


class Holding(unittest.TestCase):
    def plan(self, points):
        x = analyze.analyse({"1d": path(points, wiggle=0)}, analyze.horizons("short=6-8w"))[0]
        return x, [text for _, text, _ in analyze.holding(x)]

    def test_after_a_fall(self):
        # 150 to 110 and back to 122: 30% of the fall. The zone is 110 + 16 to 110 + 24.
        x, (sell, protect, wrong) = self.plan([(0, 60), (40, 150), (55, 110), (60, 122)])
        self.assertTrue(sell.startswith("126.00 to 134.00"))
        self.assertIn("3% above the price", sell)
        self.assertTrue(protect.startswith("a stop at 110.00, 10% below"))
        self.assertIn("above 135.34, clearly past 134.00", wrong)       # 134 with the 1% filter
        self.assertIn("Above 150.00", wrong)

    def test_at_a_new_high(self):
        # the last trough, 80, is 47% down: too far to protect anything, so the two-week low is used
        x, (sell, protect, wrong) = self.plan([(0, 60), (20, 90), (30, 80), (70, 150)])
        self.assertIn("no level above", sell)
        self.assertIn("a stop at 132.50", protect)                      # 1.75 a bar, ten bars back
        self.assertNotIn("goes on", wrong)

    def test_levels_stay_on_their_own_side(self):
        for points in ([(0, 60), (40, 150), (55, 110), (60, 122)], [(0, 150), (40, 80), (60, 95), (75, 70)],
                       [(0, 100), (20, 120), (40, 100), (60, 120), (72, 110)], [(0, 60), (40, 150), (55, 110), (66, 140)]):
            x, _ = self.plan(points)
            self.assertLessEqual(study.guard(x["facts"])[0], x["facts"]["price"])


class AsOf(unittest.TestCase):
    def test_nothing_later_is_used(self):
        days = [(date(2026, 1, 5) + timedelta(d), 100 + d) for d in range(150) if (date(2026, 1, 5) + timedelta(d)).weekday() < 5]
        text = Data.HEAD + "".join(f"{d},{p},{p + 1},{p - 1},{p},10\n" for d, p in days)
        full, _ = prices.parse(text, today=date(2026, 12, 1))
        cut = prices.as_of(full, date(2026, 4, 15))                 # a Wednesday
        self.assertEqual({k: s.c[-1] for k, s in cut.items()}, {"1d": 200, "1wk": 200, "1mo": 200})
        self.assertEqual((cut["1wk"].h[-1], cut["1wk"].v[-1]), (201, 30))
        self.assertTrue(cut["1wk"].partial and cut["1mo"].partial)
        same, _ = prices.parse(Data.HEAD + "".join(f"{d},{p},{p + 1},{p - 1},{p},10\n" for d, p in days if d <= date(2026, 4, 15)),
                               today=date(2026, 4, 15))
        for k in same:
            self.assertEqual((same[k].dates, same[k].h, same[k].v), (cut[k].dates, cut[k].h, cut[k].v))
        with self.assertRaises(ValueError):
            prices.as_of(full, date(2025, 1, 1))


class Report(unittest.TestCase):
    def test_horizons(self):
        got = [(h[0], h[4]) for h in analyze.horizons(analyze.DEFAULT)]
        self.assertEqual(got, [("short", "1d"), ("mid", "1wk"), ("long", "1mo")])
        self.assertEqual(analyze.horizons("3m")[0][3:], ("3 months", "1d"))
        for bad in ("soon", "8-6w", "0w"):
            with self.subTest(bad), self.assertRaises(ValueError):
                analyze.horizons(bad)

    def test_whole_run(self):
        s = {"1d": path([(0, 60), (40, 100), (55, 85), (70, 100), (90, 85), (96, 80)])}
        out = analyze.analyse(s, analyze.horizons("short=6-8w"))
        self.assertIn("bearish", out[0]["verdict"])
        text = analyze.sheet(out, [], {"symbol": "X"})
        self.assertIn("minimum target 69.10", text)
        for a in out[0]["below"]:
            self.assertLessEqual(a["high"], 80)
        page = report.page(out, [], {"name": "<X>"})
        self.assertIn("&lt;X&gt;", page)
        self.assertNotIn("<X>", page)

    def test_short_history_is_refused(self):
        with self.assertRaises(ValueError):
            analyze.analyse({"1d": path([(0, 10), (20, 12)])}, analyze.horizons("6w"))


if __name__ == "__main__":
    unittest.main()
