"""Refresh the ChartExchange percentages only for a complete, verified settlement."""

import csv
import os
import re
from datetime import date, datetime
from html.parser import HTMLParser
from io import StringIO
from urllib.parse import urlencode
from urllib.request import Request, urlopen

import alpaca

REPORT = "https://chartexchange.com/symbol/nasdaq-nvda/short-interest/"
SCREENER = "https://chartexchange.com/screener/"
FINRA = "https://cdn.finra.org/equity/otcmarket/biweekly/shrt{:%Y%m%d}.csv"
PAGE_SIZE = 100


def fetch(url):
    request = Request(url, headers={"User-Agent": "Stock2Face/1.0 (+https://github.com/bnitzlab/stock2face)"})
    with urlopen(request, timeout=30) as response:
        return response.read().decode("utf-8-sig")


class Table(HTMLParser):
    """Read rendered table cells by ChartExchange's column names."""

    def __init__(self, html):
        super().__init__()
        self.rows = []
        self.column = None
        self.feed(html)
        self.close()

    def handle_starttag(self, tag, attrs):
        if tag == "tr":
            self.row = {}
        elif tag == "td":
            attrs = dict(attrs)
            self.column = attrs.get("data-col") or attrs.get("class", "").split(" ")[0]
            self.value = ""

    def handle_data(self, data):
        if self.column:
            self.value += data

    def handle_endtag(self, tag):
        if tag == "td" and self.column:
            self.row[self.column] = self.value.strip()
            self.column = None
        elif tag == "tr" and self.row:
            self.rows.append(self.row)


def latest_settlement():
    for row in Table(fetch(REPORT)).rows:
        if "si-date" in row:
            return date.fromisoformat(row["si-date"])
    raise ValueError("ChartExchange settlement date unavailable.")


def collect(tickers, settlement):
    # The screener omits settlement dates. Match each position to FINRA's dated file.
    records = csv.DictReader(StringIO(fetch(FINRA.format(settlement))), delimiter="|")
    positions = {
        row["symbolCode"]: int(row["currentShortPositionQuantity"])
        for row in records if row["symbolCode"] in tickers and row["settlementDate"] == settlement.isoformat()
    }
    values = {}
    for offset in range(0, len(tickers), PAGE_SIZE):
        query = urlencode({
            "equity_type_name": "ad,cs,et", "display_group": "BATS,NASDAQ,NYSE,NYSEAMERICAN",
            "display": ",".join(tickers), "sort": "display,asc",
            "page": offset // PAGE_SIZE + 1, "per_page": PAGE_SIZE,
            "view_cols": "display,shortint_pct,shortint_position",
        }, safe=",")
        for row in Table(fetch(SCREENER + "?" + query)).rows:
            if "screener-sym" not in row:
                continue
            symbol = row["screener-sym"]
            if symbol in values or symbol not in tickers:
                raise ValueError(f"Unexpected or duplicate ticker: {symbol}")
            position = int(row["shortint_position"].replace(",", ""))
            if positions.get(symbol) != position:
                raise ValueError(f"{symbol} short position differs from FINRA for {settlement}.")
            percent = row["shortint_pct"]
            if not re.fullmatch(r"[0-9]+(?:\.[0-9]{1,2})?", percent):
                raise ValueError(f"Invalid short interest for {symbol}.")
            values[symbol] = percent
    if set(values) != set(tickers):
        raise ValueError(f"Missing short interest for {sorted(set(tickers) - values.keys())}")
    return values


def update(verify_current=False):
    tickers = alpaca.symbols()
    current, previous = alpaca.short_interest(tickers)
    today = datetime.now(alpaca.ET).date()
    settlement = latest_settlement()
    if settlement.isoformat() == current:
        if verify_current:
            values = collect(tickers, settlement)
            if {s: float(v) for s, v in values.items()} != previous:
                raise ValueError(f"ChartExchange differs from the saved values for {current}.")
            print(f"Verified all {len(values)} saved readings against ChartExchange and FINRA.")
        print(f"Short interest is current as of {current}.")
        return
    if settlement.isoformat() < current or settlement > today:
        raise ValueError(f"Unexpected settlement date: {settlement}")

    values = collect(tickers, settlement)
    path = alpaca.INTEREST_FILE
    temp = path.with_suffix(".csv.tmp")
    try:
        with temp.open("w", encoding="utf-8", newline="") as output:
            writer = csv.writer(output, lineterminator="\n")
            writer.writerow(["symbol", "short_interest_pct", "settlement_date", "collected_on"])
            writer.writerows((symbol, values[symbol], settlement, today) for symbol in tickers)
        temp.replace(path)
    finally:
        temp.unlink(missing_ok=True)
    print(f"Verified {len(values)} ChartExchange percentages against FINRA positions for {settlement}.")


if __name__ == "__main__":
    update(verify_current=os.getenv("GITHUB_EVENT_NAME") == "workflow_dispatch")
