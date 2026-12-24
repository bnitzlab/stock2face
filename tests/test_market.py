"""Exercise the same data path used by Pages without API access."""

import json
import re
import sys
import unittest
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
    def test_map_coverage(self):
        symbols = alpaca.symbols()
        self.assertEqual(len(symbols), 100)
        self.assertIn("GOOGL", symbols)
        self.assertNotIn("GOOG", symbols)
        logos = (alpaca.ROOT / "assets/logos").iterdir()
        self.assertCountEqual([p.stem for p in logos if p.suffix in (".svg", ".png")], symbols)
        page = (alpaca.ROOT / "index.html").read_text()
        data = json.loads(page.split('id="market-data">', 1)[1].split("</script>", 1)[0])
        self.assertEqual(set(data["faces"]), set(symbols))
        for face in data["faces"].values():
            self.assertEqual(set(face), {"change", "volume", "position"})
            self.assertGreaterEqual(face["volume"], 0)
            self.assertTrue(0 <= face["position"] <= 100)

    def test_range_position(self):
        self.assertEqual(alpaca.range_position(90, 90, 110), 0)
        self.assertEqual(alpaca.range_position(100, 90, 110), 50)
        self.assertEqual(alpaca.range_position(110, 90, 110), 100)
        self.assertIsNone(alpaca.range_position(100, 100, 100))
        with self.assertRaises(ValueError):
            alpaca.range_position(111, 90, 110)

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
            # The first bar sets the low, the second sets the high and ends at the midpoint.
            price = 100 if start.date() == now.date() else 200
            return {"bars": {"TEST": [
                {"t": start.isoformat(), "c": price+1, "v": volume, "l": price, "h": price+1},
                {"t": (start + alpaca.INTERVAL).isoformat(), "c": price+2, "v": volume,
                 "l": price+1, "h": price+4},
            ]}}

        with patch.object(alpaca, "symbols", return_value=["TEST"]), \
             patch.object(alpaca, "request", api):
            data = alpaca.snapshot(now, {}, scheduled=True)
        self.assertEqual(len(set(calls)), 21)
        self.assertEqual(data, {"date": "2026-11-30", "time": "09:50",
                                "faces": {"TEST": {"change": 2, "volume": 2, "position": 50}}})

    def test_close_and_short_day(self):
        now = at("2026-11-30T16:15")
        history = {"TEST": {"c": 50, "v": 500, "l": 46, "h": 51}}
        days = {"TEST": [{"t": "2026-11-27", "c": 50}, {"t": "2026-11-30", "c": 48, "l": 47, "h": 51}]}
        with patch.object(alpaca, "symbols", return_value=["TEST"]), \
             patch.object(alpaca, "request", return_value=calendar("2026-11-30")), \
             patch.object(alpaca, "session_totals", return_value=history) as totals, \
             patch.object(alpaca, "bars", return_value=days):
            data = alpaca.snapshot(now, {})
            self.assertEqual(data["faces"]["TEST"], {"change": -4, "volume": 1, "position": 25})
            self.assertEqual(totals.call_args.args[-1], at("2026-11-27T13:00"))

    def test_missing_one_company_blocks_publication(self):
        tickers = alpaca.symbols()
        history = {symbol: {"c": 50, "v": 500, "l": 46, "h": 51} for symbol in tickers}
        days = {symbol: [{"t": "2026-11-27", "c": 50}] for symbol in tickers if symbol != "NVDA"}
        with patch.object(alpaca, "request", return_value=calendar("2026-11-30")), \
             patch.object(alpaca, "session_totals", return_value=history), \
             patch.object(alpaca, "bars", return_value=days), \
             self.assertRaisesRegex(ValueError, "NVDA"):
            alpaca.snapshot(at("2026-11-30T14:15"), {})

    def test_pagination(self):
        pages = [{"bars": {"TEST": [1]}, "next_page_token": "next"}, {"bars": {"TEST": [2]}}]
        with patch.object(alpaca, "request", side_effect=pages) as api:
            result = alpaca.bars(["TEST"], {}, at("2026-11-30T09:30"), at("2026-11-30T09:50"), "10Min")
            self.assertEqual(result["TEST"], [1, 2])
            self.assertEqual(api.call_args.args[2]["page_token"], "next")

    def test_static_site(self):
        data = {"date": "2026-11-30", "time": "09:50",
                "faces": {"TEST": {"change": 2, "volume": 2, "position": 75}}}
        with TemporaryDirectory() as tmp, patch.object(build, "ROOT", Path(tmp)):
            root = Path(tmp)
            copytree(alpaca.ROOT / "assets", root / "assets")
            assets = {"app.js", "stocks.js", "style.css", "face.js", "sectors.js"}
            for name in assets | {"alpaca.html", ".env"}:
                (root / name).touch()
            build.build(data)
            site = root / "dist"
            self.assertEqual({f.name for f in site.iterdir()}, assets | {"assets", "index.html", "market.json"})
            published = json.loads((site / "market.json").read_text())
            self.assertEqual(published, data)
            page = (site / "index.html").read_text()
            embedded = page.split('id="market-data">', 1)[1].split("</script>", 1)[0]
            self.assertEqual(json.loads(embedded), published)
            self.assertNotIn('"snapshot"', page)
            self.assertEqual(set(re.findall(r'(?:src|href)="(\w+\.(?:js|css))', page)), assets)
