"""Exercise the same data path used by Pages without API access."""

import json
import sys
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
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
                {"t": start.isoformat(), "c": 101, "h": 106, "l": 100, "v": volume},
                {"t": (start + alpaca.INTERVAL).isoformat(), "c": 102, "h": 103, "l": 98, "v": volume},
            ]}}

        with patch.object(alpaca, "symbols", return_value=["TEST"]), patch.object(alpaca, "request", api):
            data = alpaca.snapshot(now, {}, scheduled=True)
        self.assertEqual(len(set(calls)), 21)
        self.assertEqual(data, {"date": "2026-11-30", "time": "09:50", "faces": {"TEST": [2, 2, 8]}})

    def test_close_and_short_day(self):
        now = at("2026-11-30T16:15")
        history = {"TEST": {"c": 50, "v": 500, "h": 51, "l": 49}}
        days = {"TEST": [{"t": "2026-11-27", "c": 50}, {"t": "2026-11-30", "c": 48, "h": 51, "l": 47}]}
        with patch.object(alpaca, "symbols", return_value=["TEST"]), \
             patch.object(alpaca, "request", return_value=calendar("2026-11-30")), \
             patch.object(alpaca, "session_totals", return_value=history) as totals, \
             patch.object(alpaca, "bars", return_value=days):
            self.assertEqual(alpaca.snapshot(now, {})["faces"]["TEST"], [-4, 1, 8])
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
        data = {"date": "2026-11-30", "time": "09:50", "faces": {"TEST": [2, 2, 8]}}
        with TemporaryDirectory() as tmp, patch.object(build, "ROOT", Path(tmp)):
            root = Path(tmp)
            (root / "assets").mkdir()
            for name in ("app.js", "stocks.js", "style.css", "alpaca.html", ".env"):
                (root / name).touch()
            build.build(data)
            site = root / "dist"
            self.assertEqual({f.name for f in site.iterdir()},
                             {"app.js", "stocks.js", "style.css", "assets", "index.html", "market.json"})
            self.assertEqual(json.loads((site / "market.json").read_text()), data)
            self.assertIn(json.dumps(data), (site / "index.html").read_text())
