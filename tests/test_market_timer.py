import sys
import unittest
from datetime import datetime
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import market_timer as timer


def epoch(value):
    return int(datetime.fromisoformat(value).replace(tzinfo=timer.ET).timestamp())


class TimerTests(unittest.TestCase):
    def test_regular_session(self):
        for day in ("2026-12-21", "2027-07-06"):
            now = epoch(day + "T09:45")
            ticks = []
            while now < epoch(day + "T17:00"):
                publish, due, wait = timer.plan(now + 17)
                if publish:
                    ticks.append(now)
                self.assertEqual(due - now, (wait + 1) * 60)
                now = due
            self.assertEqual(ticks, list(range(epoch(day + "T09:55"), epoch(day + "T16:16"), 600)))

    def test_weekend_clock_changes(self):
        for friday, monday in (("2027-03-12", "2027-03-15"), ("2027-11-05", "2027-11-08")):
            now = epoch(friday + "T16:25")
            while now < epoch(monday + "T09:55"):
                publish, now, _ = timer.plan(now)
                self.assertFalse(publish)
            self.assertEqual(now, epoch(monday + "T09:55"))

    def test_missing_wait_timer_stops_dispatch(self):
        with patch.dict(timer.os.environ, DUE="1600"), patch.object(timer.time, "time", return_value=1000), \
             patch.object(timer, "dispatch") as dispatch:
            with self.assertRaises(SystemExit):
                timer.main()
            dispatch.assert_not_called()
