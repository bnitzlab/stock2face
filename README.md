# Stock2Face

Compare four US-listed stocks through Chernoff faces. Click a face or ticker to replace it. Search by symbol or company name, then select a result or press Enter.

**The market readings are simulated.** The stock symbols and company names come from [Nasdaq Trader’s US exchange directory](https://www.nasdaqtrader.com/dynamic/SymDir/nasdaqtraded.txt).

- The **mouth** curves up or down with the price change since the previous close.
- Larger **eyes** indicate higher trading volume relative to the usual volume by this time of day.
- **Colour** shifts from pale yellow to orange as the gap between the day’s high and low grows relative to the previous close.

## Run locally

Open `index.html` in a browser. No build, API key or server is required.

## Update the stock directory

Run `python3 scripts/update_stocks.py` to rebuild `stocks.js`. The first line records the snapshot date. The script filters out test symbols, ETFs and non-stock instruments such as warrants and notes using Nasdaq’s flags and security names. OTC shares are outside this directory.

[BNITZ](https://bnitz.org/) created Stock2Face. The [BNITZ rosette](assets/bnitz.svg) is distributed under its [ISC licence](assets/bnitz-LICENSE.txt).
