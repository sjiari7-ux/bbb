import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path

from tools.intelligence_store import initialize
from tools.market_trends import build_market_trends, daily_means, trend_metrics
import sqlite3

# Golden values captured from a community market tool (intel.warera.wiki /api/market,
# fetchedAt 2026-12-04T19:59Z): 30 daily prices per item plus the tool's own published
# spot, avg7, avg30, volatilityPct and trendPct. The formulas must reproduce them.
COMMUNITY_SAMPLE = {
 "limestone": {
  "spot": 0.10080747260920787,
  "daily": [
   0.093843389348,
   0.094760716195,
   0.094789429245,
   0.092838888326,
   0.074789668618,
   0.092313939318,
   0.094606707317,
   0.095466907079,
   0.095664659499,
   0.095325004471,
   0.093134528917,
   0.09131076012,
   0.089598472975,
   0.091783889648,
   0.100120719225,
   0.10191515971,
   0.098653696731,
   0.098576403249,
   0.099645015773,
   0.106830652773,
   0.109114214725,
   0.108560475491,
   0.103187657797,
   0.100719518233,
   0.09911991331,
   0.100398525223,
   0.10169136912,
   0.100461428469,
   0.101150741982,
   0.100808101418
  ],
  "avg7": 0.10062137110776799,
  "avg30": 0.09737268514347754,
  "volatilityPct": 3.3523850489409655,
  "trendPct": 0.18495226152361247
 },
 "iron": {
  "spot": 0.089577281449166,
  "daily": [
   0.111390783406,
   0.10245250826,
   0.091855286032,
   0.0883109327,
   0.087879457465,
   0.090355979916,
   0.091242533349,
   0.091505701873,
   0.091427197474,
   0.088066321567,
   0.086563704405,
   0.08085338331,
   0.084632242033,
   0.085752559942,
   0.085799503079,
   0.085735677964,
   0.086104444553,
   0.085897394816,
   0.085562462685,
   0.087068118192,
   0.088871463948,
   0.088580459984,
   0.088488764706,
   0.088514183688,
   0.088088336898,
   0.086833473664,
   0.087593146954,
   0.087763049673,
   0.089327019032,
   0.089577799695
  ],
  "avg7": 0.08824242994341726,
  "avg30": 0.08906979637533982,
  "volatilityPct": 1.4049507559002876,
  "trendPct": 1.5127093696362157
 }
}


def _daily(prices):
    start = datetime(2026, 11, 5)
    return {(start + timedelta(days=i)).strftime("%Y-%m-%d"): p for i, p in enumerate(prices)}


class MarketTrendsTests(unittest.TestCase):
    def test_reproduces_community_tool_values(self):
        for code, sample in COMMUNITY_SAMPLE.items():
            with self.subTest(code=code):
                result = trend_metrics(_daily(sample["daily"]), sample["spot"])
                self.assertEqual(result["status"], "ok")
                self.assertAlmostEqual(result["avg7"], sample["avg7"], places=12)
                self.assertAlmostEqual(result["avg30"], sample["avg30"], places=12)
                self.assertAlmostEqual(result["volatility_pct"], sample["volatilityPct"], places=9)
                self.assertAlmostEqual(result["trend_pct"], sample["trendPct"], places=9)

    def test_short_history_stays_unknown_not_zero(self):
        result = trend_metrics(_daily([1.0] * 10), 1.0)
        self.assertEqual(result["status"], "partial")
        self.assertIsNotNone(result["avg7"])
        self.assertIsNone(result["avg30"])
        self.assertEqual(result["missing_days_in_window"]["avg30"], 20)

    def test_missing_calendar_day_blocks_window(self):
        daily = _daily([2.0] * 14)
        del daily["2026-11-15"]
        result = trend_metrics(daily, 2.0)
        self.assertIsNone(result["volatility_pct"])
        self.assertEqual(result["missing_days_in_window"]["volatility_pct"], 1)

    def test_empty_history(self):
        result = trend_metrics({}, 5.0)
        self.assertEqual(result["status"], "insufficient_history")
        self.assertIsNone(result["trend_pct"])

    def test_daily_means_group_by_utc_day_and_skip_invalid(self):
        midnight = int(datetime(2026, 12, 1, tzinfo=timezone.utc).timestamp())
        points = [{"t": midnight - 1, "price": 1.0}, {"t": midnight, "price": 2.0},
                  {"t": midnight + 3600, "price": 4.0}, {"t": "x", "price": 9.0}, None,
                  {"t": midnight, "price": float("nan")}]
        self.assertEqual(daily_means(points), {"2026-11-30": 1.0, "2026-12-01": 3.0})

    def test_zero_mean_does_not_divide(self):
        result = trend_metrics(_daily([0.0] * 30), 0.0)
        self.assertIsNone(result["volatility_pct"])
        self.assertIsNone(result["trend_pct"])

    def test_build_from_sqlite_archive(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = Path(tmp) / "t.sqlite3"
            initialize(db)
            start = int(datetime(2026, 11, 1, 12, tzinfo=timezone.utc).timestamp())
            with sqlite3.connect(db) as conn:
                for day in range(30):
                    for hour in (0, 6):
                        conn.execute("INSERT INTO price_snapshots VALUES (?,?,?)",
                                     (start + day * 86400 + hour * 3600, "grain", 1.0 + day * 0.01))
                conn.execute("INSERT INTO price_snapshots VALUES (?,?,?)", (start, "steel", 2.0))
            report = build_market_trends({"prices": {"grain": 1.29, "steel": 2.0}}, db, now=1)
        grain, steel = report["items"]["grain"], report["items"]["steel"]
        self.assertEqual(grain["status"], "ok")
        self.assertEqual(grain["samples"], 60)
        self.assertAlmostEqual(grain["avg7"], 1.26, places=6)
        self.assertEqual(steel["status"], "insufficient_history")
        self.assertEqual(report["status"], "PARTIAL")
        self.assertEqual(report["coverage"]["items_ok"], 1)

    def test_missing_database_is_insufficient_not_error(self):
        report = build_market_trends({"prices": {"grain": 1.0}}, "/nonexistent/none.sqlite3")
        self.assertEqual(report["status"], "INSUFFICIENT_HISTORY")


if __name__ == "__main__":
    unittest.main()
