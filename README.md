# Stock2Face

Compare four Nasdaq-100 stocks through Chernoff faces. Click a face or ticker to replace it. Search by symbol or company name, then select a result or press Enter.

**The market readings are simulated.** The picker uses the [Nasdaq-100 list](https://api.nasdaq.com/api/quote/list-type/nasdaq100) with [Nasdaq’s changes effective 21 December 2026](https://www.nasdaq.com/press-release/nasdaq-announces-annual-reconstitution-nasdaq-100-indexr-2026-12-12). It includes 101 tickers for 100 companies because Alphabet has two share classes. The four default faces are NVDA, TSLA, ANT and SPCX.

- The **mouth** curves up or down with the price change since the previous close.
- Larger **eyes** indicate higher trading volume relative to the usual volume by this time of day.
- **Colour** shifts from pale yellow to orange as the gap between the day’s high and low grows relative to the previous close.

## Run locally

Open `index.html` in a browser. No build, API key or server is required.

## Refresh the Nasdaq-100 list

Run `python3 scripts/update_stocks.py` when membership changes. You can also pass a saved copy of the Nasdaq JSON as the first argument. The script checks that all four defaults are present before overwriting `stocks.js`.

[BNITZ](https://bnitz.org/) created Stock2Face. The [BNITZ rosette](assets/bnitz.svg) is distributed under its [ISC licence](assets/bnitz-LICENSE.txt).
