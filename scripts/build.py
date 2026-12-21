"""Build the static Pages artifact on a clean GitHub Actions runner."""

import json
import os
import re
from base64 import b64encode
from datetime import datetime
from shutil import copyfile, copytree

from alpaca import ET, ROOT, credentials, page, snapshot


def bundle_logos(html, site):
    """Embed first-paint images and serve the others in one cacheable file."""
    def image_url(path):
        mime = "image/svg+xml" if path.suffix == ".svg" else "image/png"
        return f"data:{mime};base64,{b64encode(path.read_bytes()).decode('ascii')}"

    assets = site / "assets"
    logos = {p.stem: image_url(p) for p in sorted((assets / "logos").glob("*"))
             if p.suffix in (".svg", ".png")}
    html = html.replace("assets/bnitz.svg", image_url(assets / "bnitz.svg"))
    html = re.sub(r'assets/logos/(\w+)\.(?:svg|png)', lambda m: logos.pop(m[1]), html)
    (assets / "logos.json").write_text(json.dumps(logos, separators=(",", ":")), encoding="utf-8")
    return html


def build(data):
    site = ROOT / "dist"
    site.mkdir(exist_ok=True)
    for name in ("app.js", "stocks.js", "style.css"):
        copyfile(ROOT / name, site / name)
    copytree(ROOT / "assets", site / "assets", dirs_exist_ok=True)
    (site / "index.html").write_text(bundle_logos(page(data), site), encoding="utf-8")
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
