"""Exercise scheduled and manual refreshes with offline report fixtures."""

import sys
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import alpaca
import update_short_interest as interest


REPORT = '<table><tr><td class="si-date">2025-11-28</td><td>1.44</td></tr></table>'
FINRA = '''"symbolCode"|"currentShortPositionQuantity"|"settlementDate"
"A"|"1500"|"2025-11-28"
"B"|"910"|"2025-11-28"
'''


def screener(symbol, pct, position):
    return f'''<table><tr><td class="screener-sym txt"><a>{symbol}</a></td>
        <td data-col="shortint_pct">{pct}</td>
        <td data-col="shortint_position">{position}</td></tr></table>'''


class RefreshTests(unittest.TestCase):
    def setUp(self):
        tmp = TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "short-interest.csv"
        self.path.write_text("symbol,short_interest_pct,settlement_date,collected_on\n"
                             "A,1.40,2025-11-14,2025-11-25\nB,0.90,2025-11-14,2025-11-25\n")
        for mock in (patch.object(alpaca, "INTEREST_FILE", self.path),
                     patch.object(alpaca, "symbols", return_value=["A", "B"]),
                     patch.object(interest, "PAGE_SIZE", 1)):
            mock.start()
            self.addCleanup(mock.stop)

    def test_new_settlement_and_repeat_checks(self):
        pages = [REPORT, FINRA, screener("A", "1.50", "1,500"), screener("B", "0.91", "910")]
        with patch.object(interest, "fetch", side_effect=pages + [REPORT] + pages) as fetch:
            interest.update()
            self.assertIn("shrt20251128.csv", fetch.call_args_list[1].args[0])
            self.assertIn("&page=2&", fetch.call_args.args[0])
            self.assertEqual(alpaca.short_interest(["A", "B"]), ("2025-11-28", {"A": 1.5, "B": 0.91}))
            saved = self.path.read_bytes()
            interest.update()
            self.assertEqual(fetch.call_count, 5)
            interest.update(verify_current=True)
            self.assertEqual(fetch.call_count, 9)
            self.assertEqual(self.path.read_bytes(), saved)

    def test_bad_release_preserves_csv(self):
        saved = self.path.read_bytes()
        for second in ("", screener("A", "1.50", "1500"), screener("B", "0.91", "909"),
                       screener("B", "NaN", "910"), screener("B", "-", "910"), TimeoutError()):
            pages = [REPORT, FINRA, screener("A", "1.50", "1500"), second]
            with self.subTest(second=second), patch.object(interest, "fetch", side_effect=pages):
                with self.assertRaises((ValueError, TimeoutError)):
                    interest.update()
                self.assertEqual(self.path.read_bytes(), saved)

    def test_missing_or_regressing_report_date_is_rejected(self):
        for report in ("<html>Unavailable</html>", REPORT.replace("2025-11-28", "2025-10-31")):
            with patch.object(interest, "fetch", return_value=report), self.assertRaises(ValueError):
                interest.update()
