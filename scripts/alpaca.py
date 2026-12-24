"""Stock2Face snapshots from delayed, split-adjusted Alpaca SIP bars."""

import json
import os
import sys
import webbrowser
from datetime import datetime, timedelta
from getpass import getpass
from http.client import HTTPSConnection, HTTPException
from math import inf
from pathlib import Path
from time import sleep
from urllib.parse import urlencode
from zoneinfo import ZoneInfo

ROOT = Path(__file__).resolve().parents[1]
ET = ZoneInfo("America/New_York")
DELAY = timedelta(minutes=15)
INTERVAL = timedelta(minutes=10)
SECOND = timedelta(seconds=1)


def credentials():
    def read(name, prompt):
        value = os.getenv(name)
        if not value and sys.stdin.isatty():
            value = getpass(prompt).strip()
        if not value or not all("!" <= char <= "~" for char in value):
            raise SystemExit(f"Missing or invalid {name}. Use Alpaca paper account keys.")
        return value

    return {
        "APCA-API-KEY-ID": read("APCA_API_KEY_ID", "Alpaca key ID (hidden): "),
        "APCA-API-SECRET-KEY": read("APCA_API_SECRET_KEY", "Alpaca secret key (hidden): "),
    }


def symbols():
    listings = (ROOT / "stocks.js").read_text(encoding="utf-8")
    tickers = [
        json.loads(line.strip().rstrip(","))[0]
        for line in listings.splitlines()
        if line.strip().startswith("[")
    ]
    if len(tickers) != 100 or len(set(tickers)) != 100:
        raise ValueError("Check stocks.js for missing or duplicate symbols.")
    return tickers


def request(host, path, params, headers):
    for attempt in range(3):
        connection = HTTPSConnection(host, timeout=25)
        try:
            connection.request("GET", path + "?" + urlencode(params), headers=headers)
            response = connection.getresponse()
            if response.status == 200:
                return json.load(response)
            if response.status not in (429, 500, 502, 503, 504) or attempt == 2:
                raise SystemExit(f"Alpaca returned HTTP {response.status} on {path}.")
        except (HTTPException, OSError):
            if attempt == 2:
                raise SystemExit("Could not reach Alpaca.")
        finally:
            connection.close()
        sleep(2 ** (attempt + 1))


def trading_window(now, headers, scheduled=False):
    """Use the last 21 sessions with at least one complete, delay-eligible bar."""
    now = now.astimezone(ET)
    cutoff = now - DELAY
    calendar = request("paper-api.alpaca.markets", "/v2/calendar", {
        "start": (now.date() - timedelta(days=50)).isoformat(),
        "end": now.date().isoformat(),
    }, headers)
    sessions = []
    for row in calendar:
        start, close = [
            datetime.fromisoformat(row["date"] + "T" + row[field]).replace(tzinfo=ET)
            for field in ("open", "close")
        ]
        if start + INTERVAL <= cutoff:
            sessions.append((start, close))
    if len(sessions) < 21:
        raise ValueError("Missing trading sessions in the market calendar.")
    sessions.sort()
    start, close = sessions[-1]
    # Scheduled runs skip holidays and the hours after a shortened session.
    if scheduled and (start.date() != now.date() or cutoff >= close + timedelta(hours=1)):
        return None
    end = min(close, start + ((cutoff - start) // INTERVAL) * INTERVAL)
    return sessions[-21:], end


def bars(tickers, headers, start, end, timeframe):
    # Alpaca uses inclusive bar start timestamps. Never include the bar starting at end.
    params = {
        "symbols": ",".join(tickers), "feed": "sip", "timeframe": timeframe,
        "adjustment": "split", "start": start.isoformat(),
        "end": (end - SECOND).isoformat(), "limit": 10000, "sort": "asc",
    }
    result = {}
    while True:
        page = request("data.alpaca.markets", "/v2/stocks/bars", params, headers)
        for symbol, rows in (page["bars"] or {}).items():
            result.setdefault(symbol, []).extend(rows)
        token = page.get("next_page_token")
        if not token:
            return result
        params["page_token"] = token


def session_totals(tickers, headers, start, end):
    data = bars(tickers, headers, start, end, "10Min")
    totals = {}
    for symbol, rows in data.items():
        if not rows:
            continue
        last = datetime.fromisoformat(rows[-1]["t"].replace("Z", "+00:00"))
        if last + INTERVAL != end:
            continue
        totals[symbol] = {
            "c": rows[-1]["c"], "v": sum(row["v"] for row in rows),
            "l": min(row["l"] for row in rows), "h": max(row["h"] for row in rows),
        }
    return totals


def range_position(price, low, high):
    """Return the price's percentage of the way from the session low to high."""
    if not 0 < low <= price <= high < inf:
        raise ValueError("Invalid price or session range.")
    if high == low:
        return None
    return round(100 * (price - low) / (high - low), 6)


def snapshot(now, headers, scheduled=False):
    window = trading_window(now, headers, scheduled)
    if window is None:
        return None
    sessions, end = window
    tickers = symbols()
    start, close = sessions[-1]
    elapsed = end - start
    current = session_totals(tickers, headers, start, end)
    # A daily bar gives the official previous close, including the closing auction.
    midnight = sessions[-2][0].replace(hour=0, minute=0)
    daily = bars(tickers, headers, midnight, end if end == close else midnight + timedelta(days=1), "1Day")
    previous_date = midnight.date().isoformat()
    today = start.date().isoformat()
    baseline = []
    for opened, closed in sessions[:-1]:
        baseline.append(session_totals(tickers, headers, opened, min(closed, opened + elapsed)))

    faces = {}
    for symbol in tickers:
        if symbol not in current or any(symbol not in past for past in baseline):
            continue
        days = {row["t"][:10]: row for row in daily.get(symbol, [])}
        if previous_date not in days:
            continue
        previous = days[previous_date]["c"]
        average = sum(past[symbol]["v"] for past in baseline) / 20
        session = current[symbol]
        if not (0 < previous < inf and 0 < average < inf and 0 <= session["v"] < inf):
            continue
        # At the close prefer official prices. Compare volume across matching hours.
        prices = days.get(today, session) if end == close else session
        faces[symbol] = {
            "change": round(100 * (prices["c"] - previous) / previous, 6),
            "volume": round(session["v"] / average, 6),
            "position": range_position(prices["c"], prices["l"], prices["h"]),
        }
    missing = sorted(set(tickers) - faces.keys())
    if missing:
        raise ValueError(f"Incomplete market coverage for {', '.join(missing)}. Keeping the previous deployment.")
    return {"date": today, "time": end.strftime("%H:%M"), "faces": faces}


def page(data):
    template = (ROOT / "index.html").read_text(encoding="utf-8")
    marker = '<script type="application/json" id="market-data">'
    if template.count(marker) != 1:
        raise ValueError("Missing the market data placeholder in index.html.")
    before, _, rest = template.partition(marker)
    _, closing, after = rest.partition("</script>")
    if not closing:
        raise ValueError("Unclosed market data in index.html.")
    payload = json.dumps(data, allow_nan=False).replace("<", r"\u003c")
    return before + marker + payload + closing + after


if __name__ == "__main__":
    print("Stock2Face · Private preview · Use your Alpaca paper keys")
    headers = credentials()
    print("Fetching Alpaca price, volume and range data…")
    data = snapshot(datetime.now(ET), headers)
    path = ROOT / "alpaca.html"
    path.write_text(page(data), encoding="utf-8")
    print(f"{data['date']} · {data['time']} ET · {len(data['faces'])} stocks available")
    if not webbrowser.open(path.as_uri()):
        print(f"Open {path} in a browser.")
