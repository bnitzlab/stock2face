"""Exercise the same data path used by Pages without API access."""

import json
import re
import sys
import unittest
from base64 import b64decode
from datetime import date, datetime, timedelta
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import alpaca
import build


def at(value):
    return datetime.fromisoformat(value).replace(tzinfo=alpaca.ET)


def calendar(end):
    days = [date.fromisoformat(end) - timedelta(days=i) for i in range(49, -1, -1)]
    return [
        {"date": str(day), "open": "09:30", "close": "13:00" if str(day) == "2026-11-27" else "16:00"}
        for day in days if day.weekday() < 5 and str(day) != "2026-11-26"
    ]


class MarketTests(unittest.TestCase):
    def test_current_collection(self):
        tickers = alpaca.symbols()
        settlement, values = alpaca.short_interest(tickers)
        self.assertEqual(set(values), set(tickers))
        self.assertLessEqual(date.fromisoformat(settlement), date.today())

    def test_csv_percentage_points(self):
        with TemporaryDirectory() as tmp, patch.object(alpaca, "INTEREST_FILE", Path(tmp) / "test.csv"):
            alpaca.INTEREST_FILE.write_text(
                "symbol,short_interest_pct,settlement_date,collected_on\n"
                "GOOGL,0.80,2026-11-30,2026-12-21\n"
                "GOOG,0.56,2026-11-30,2026-12-21\n"
            )
            self.assertEqual(alpaca.short_interest(["GOOG", "GOOGL"]),
                             ("2026-11-30", {"GOOG": 0.56, "GOOGL": 0.80}))

    def test_invalid_collections(self):
        with TemporaryDirectory() as tmp, patch.object(alpaca, "INTEREST_FILE", Path(tmp) / "test.csv"):
            for second in (
                "", "A,0,2026-11-30", "B,,2026-11-30", "B,-1,2026-11-30",
                "B,NaN,2026-11-30", "B,inf,2026-11-30", "B,2.3,2026-11-13", "C,5,2026-11-30",
            ):
                with self.subTest(second=second), self.assertRaises(ValueError):
                    alpaca.INTEREST_FILE.write_text(
                        "symbol,short_interest_pct,settlement_date,collected_on\n"
                        "A,1.23,2026-11-30,2026-12-21\n" +
                        (second + ",2026-12-21\n" if second else "")
                    )
                    alpaca.short_interest(["A", "B"])

    def window(self, when, scheduled=False):
        with patch.object(alpaca, "request", return_value=calendar(when[:10])):
            return alpaca.trading_window(at(when), {}, scheduled)

    def test_cutoff(self):
        self.assertIsNone(self.window("2026-11-30T09:54:59", True))
        self.assertEqual(self.window("2026-11-30T09:55")[1], at("2026-11-30T09:40"))
        self.assertEqual(self.window("2026-11-30T10:14:59")[1], at("2026-11-30T09:50"))
        self.assertEqual(self.window("2026-11-30T16:15")[1], at("2026-11-30T16:00"))
        self.assertEqual(self.window("2026-11-27T13:15")[1], at("2026-11-27T13:00"))

    def test_closures(self):
        self.assertIsNone(self.window("2026-11-26T11:05", True))
        self.assertIsNone(self.window("2026-11-27T15:05", True))
        self.assertIsNone(self.window("2026-11-28T11:05", True))
        self.assertEqual(self.window("2026-11-29T11:05")[1], at("2026-11-27T13:00"))

    def test_intraday(self):
        now = at("2026-11-30T10:05")
        calls = []

        def api(host, path, params, headers):
            if path == "/v2/calendar":
                return calendar("2026-11-30")
            self.assertEqual(params["feed"], "sip")
            self.assertEqual(params["adjustment"], "split")
            end = datetime.fromisoformat(params["end"])
            self.assertLess(end, now - alpaca.DELAY)
            if params["timeframe"] == "1Day":
                return {"bars": {"TEST": [{"t": "2026-11-27T05:00:00Z", "c": 100}]}}
            start = datetime.fromisoformat(params["start"])
            self.assertEqual(start.strftime("%H:%M"), "09:30")
            self.assertEqual(end.strftime("%H:%M:%S"), "09:49:59")
            calls.append(start)
            volume = 300 if start.date() == now.date() else 150
            return {"bars": {"TEST": [
                {"t": start.isoformat(), "c": 101, "v": volume},
                {"t": (start + alpaca.INTERVAL).isoformat(), "c": 102, "v": volume},
            ]}}

        with patch.object(alpaca, "symbols", return_value=["TEST"]), \
             patch.object(alpaca, "short_interest", return_value=("2026-11-13", {"TEST": 3.14})), \
             patch.object(alpaca, "request", api):
            data = alpaca.snapshot(now, {}, scheduled=True)
        self.assertEqual(len(set(calls)), 21)
        self.assertEqual(data, {"date": "2026-11-30", "time": "09:50", "shortInterestDate": "2026-11-13",
                                "faces": {"TEST": [2, 2, 3.14]}})

    def test_close_and_short_day(self):
        now = at("2026-11-30T16:15")
        history = {"TEST": {"c": 50, "v": 500}}
        days = {"TEST": [{"t": "2026-11-27", "c": 50}, {"t": "2026-11-30", "c": 48}]}
        with patch.object(alpaca, "symbols", return_value=["TEST"]), \
             patch.object(alpaca, "short_interest", return_value=("2026-11-13", {"TEST": 12.8})), \
             patch.object(alpaca, "request", return_value=calendar("2026-11-30")), \
             patch.object(alpaca, "session_totals", return_value=history) as totals, \
             patch.object(alpaca, "bars", return_value=days):
            self.assertEqual(alpaca.snapshot(now, {})["faces"]["TEST"], [-4, 1, 12.8])
            self.assertEqual(totals.call_args.args[-1], at("2026-11-27T13:00"))
            totals.return_value = {}
            with self.assertRaises(ValueError):
                alpaca.snapshot(now, {})

    def test_pagination(self):
        pages = [{"bars": {"TEST": [1]}, "next_page_token": "next"}, {"bars": {"TEST": [2]}}]
        with patch.object(alpaca, "request", side_effect=pages) as api:
            result = alpaca.bars(["TEST"], {}, at("2026-11-30T09:30"), at("2026-11-30T09:50"), "10Min")
            self.assertEqual(result["TEST"], [1, 2])
            self.assertEqual(api.call_args.args[2]["page_token"], "next")

    def test_static_site(self):
        data = {"date": "2026-11-30", "time": "09:50", "shortInterestDate": "2026-11-13",
                "faces": {"TEST": [2, 2, 3.14]}}
        with TemporaryDirectory() as tmp, patch.object(build, "ROOT", Path(tmp)):
            root = Path(tmp)
            copytree(alpaca.ROOT / "assets", root / "assets")
            for name in ("app.js", "stocks.js", "style.css", "alpaca.html", ".env"):
                (root / name).touch()
            build.build(data)
            site = root / "dist"
            self.assertEqual({f.name for f in site.iterdir()},
                             {"app.js", "stocks.js", "style.css", "assets", "index.html", "market.json"})
            self.assertEqual(json.loads((site / "market.json").read_text()), data)
            html = (site / "index.html").read_text()
            self.assertIn(json.dumps(data), html)
            self.assertNotIn("assets/bnitz.svg", html)
            self.assertNotIn("assets/logos/", html)
            initial = dict(re.findall(r'data-symbol="(\w+)" href="(data:[^"]+)"', html))
            self.assertEqual(list(initial), ["NVDA", "TSLA", "ANT", "SPCX"])
            other = json.loads((site / "assets/logos.json").read_text())
            self.assertTrue(initial.keys().isdisjoint(other))
            urls = {**initial, **other}
            self.assertEqual(set(urls), set(alpaca.symbols()) - {"GOOG"})
            for path in (site / "assets/logos").iterdir():
                self.assertEqual(b64decode(urls[path.stem].split(",")[1]), path.read_bytes())
