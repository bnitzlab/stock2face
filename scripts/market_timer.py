"""Use GitHub environment timers to dispatch Pages on New York market time."""

import os
import subprocess
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

ET = ZoneInfo("America/New_York")


def plan(now):
    # Anchor each tick to :05, :15, ... so runner startup time cannot accumulate.
    slot = now - (now - 300) % 600
    local = datetime.fromtimestamp(slot, ET)
    opening = local.replace(hour=9, minute=55)
    closing = local.replace(hour=16, minute=15)
    publish = local.weekday() < 5 and opening <= local <= closing

    # Take longer steps overnight and on weekends, including DST changes.
    minutes = 10
    if not publish or local == closing:
        while opening <= local or opening.weekday() >= 5:
            opening += timedelta(days=1)
        gap = (opening.timestamp() - slot) / 60
        minutes = next(step for step in (360, 60, 10) if step <= gap)
    due = int(slot + minutes * 60)
    wait = 1 if due - now <= 180 else minutes - 1
    return publish, due, wait


def dispatch(workflow, *fields):
    subprocess.run(["gh", "workflow", "run", workflow, "--ref", "main", *fields], check=True)


def main():
    remaining = int(os.getenv("DUE") or 0) - time.time()
    if remaining > 120:
        raise SystemExit("Timer released too early. Check the environment wait settings.")
    if remaining > 0:
        time.sleep(remaining)

    publish, due, wait = plan(time.time())
    print(f"Next tick at {datetime.fromtimestamp(due, ET)} using a {wait}-minute wait.", flush=True)
    # Arm the next tick even if the data provider or Pages subsequently fails.
    dispatch("market-timer.yml", "-f", f"minutes={wait}", "-f", f"due={due}")
    if publish:
        dispatch("pages.yml", "-f", "scheduled=true")


if __name__ == "__main__":
    main()
