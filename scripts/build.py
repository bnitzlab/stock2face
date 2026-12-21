"""Build the static Pages artifact on a clean GitHub Actions runner."""

import json
import os
from datetime import datetime
from shutil import copyfile, copytree

from alpaca import ET, ROOT, credentials, page, snapshot


def build(data):
    site = ROOT / "dist"
    site.mkdir(exist_ok=True)
    for name in ("app.js", "stocks.js", "style.css"):
        copyfile(ROOT / name, site / name)
    copytree(ROOT / "assets", site / "assets", dirs_exist_ok=True)
    (site / "index.html").write_text(page(data), encoding="utf-8")
    (site / "market.json").write_text(json.dumps(data, allow_nan=False), encoding="utf-8")


if __name__ == "__main__":
    scheduled = os.getenv("GITHUB_EVENT_NAME") == "schedule"
    data = snapshot(datetime.now(ET), credentials(), scheduled)
    if data is None:
        print("Outside the trading session. Keeping the previous close.")
    else:
        build(data)
        print(f"{data['date']} {data['time']} ET · {len(data['faces'])} stocks")
        print(f"ChartExchange short interest as of {data['shortInterestDate']}")
        if "GITHUB_OUTPUT" in os.environ:
            with open(os.environ["GITHUB_OUTPUT"], "a", encoding="utf-8") as output:
                print("publish=true", file=output)
