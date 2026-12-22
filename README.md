# Stock2Face

Compare four Nasdaq-100 stocks through Chernoff faces. Click a face to see the three numbers behind it. To change stocks, click the ticker and search by symbol or company name.

[Open Stock2Face](https://bnitzlab.github.io/stock2face/) for delayed market readings. The local demo uses simulated readings. The picker uses the [Nasdaq-100 list](https://api.nasdaq.com/api/quote/list-type/nasdaq100) with [Nasdaq’s changes effective 21 December 2026](https://www.nasdaq.com/press-release/nasdaq-announces-annual-reconstitution-nasdaq-100-indexr-2026-12-12). It includes 101 tickers for 100 companies because Alphabet has two share classes. The four default faces are NVDA, TSLA, ANT and SPCX.

- The **mouth** curves up or down with the price change since the previous close.
- Larger **eyes** indicate higher trading volume relative to the usual volume by this time of day.
- **Colour** shows short interest, the percentage of publicly tradable shares sold short and still outstanding. Faces are nearly white at 0%, lavender at 3% and deep violet at 8% or more. Click a face to see the actual percentage.

## Short interest

[Refresh short interest](https://github.com/bnitzlab/stock2face/actions/workflows/short-interest.yml) checks the [ChartExchange settlement date](https://chartexchange.com/symbol/nasdaq-nvda/short-interest/) at 18:00 New York time each weekday. [FINRA publishes twice a month](https://www.finra.org/filing-reporting/regulatory-filing-systems/short-interest). The date shown on the site is the settlement date.

For a new report, the job reads the short interest percentages and positions from the public [ChartExchange screener](https://chartexchange.com/screener/). It checks every ticker’s short position against [FINRA’s file for that settlement](https://www.finra.org/finra-data/browse-catalog/equity-short-interest/files). On success it commits [short-interest.csv](short-interest.csv) and starts the Pages workflow. A missing or mismatched reading leaves the previous CSV in place. No ChartExchange key is needed.

Use **Run workflow** to retry or verify the current CSV. Manual runs check all tickers even if the date is unchanged. To update locally, run `python3 scripts/update_short_interest.py`.

## Automatic updates

[GitHub Actions](https://github.com/bnitzlab/stock2face/actions/workflows/pages.yml) builds and deploys to GitHub Pages on pushes to main, manual runs and every 10 minutes on weekdays from 09:55 to 16:15 New York time. A 09:55 run includes the first 10 minutes of trading. The footer shows the end of the last completed interval at least 15 minutes old.

The [Market timer](https://github.com/bnitzlab/stock2face/actions/workflows/market-timer.yml) queues its next run and dispatches the Pages workflow with the repository token. These updates appear as `workflow_dispatch`. The GitHub environments `market-wait-1m`, `market-wait-9m`, `market-wait-59m` and `market-wait-359m` must each have a wait timer matching the name. Longer waits cover nights and weekends. GitHub cron can arrive hours late, so it only restarts a stopped timer. To restart immediately, run **Market timer** with the defaults.

The workflow uses the Alpaca paper calendar for holidays and early closes and split-adjusted historical SIP bars for prices and volume. Each volume comparison uses the previous 20 sessions up to the same time, capped at each session’s close. The site includes the three readings per symbol, the market timestamp and the short interest settlement date. Open tabs check for a new snapshot every minute. A failed build leaves the previous site online.

Use repository Actions secrets `APCA_API_KEY_ID` and `APCA_API_SECRET_KEY` and select GitHub Actions as the Pages source. Run **Update Stock2Face** manually to refresh outside scheduled hours. Check public display rights before deploying a copy.

## Run locally

Open `index.html` in a browser. No build, API key or server is required.

## Private Alpaca preview

Run `python3 scripts/alpaca.py` with Python 3.9 or newer. Enter your [Alpaca paper key ID and secret](https://docs.alpaca.markets/us/docs/getting-started-with-alpaca-market-data) at the hidden prompts, or set `APCA_API_KEY_ID` and `APCA_API_SECRET_KEY` locally.

The script requests the same [delayed SIP data](https://docs.alpaca.markets/us/docs/market-data-faq) and opens a dated `alpaca.html` on your computer. Keep that file private. It contains only calculated readings, with no credentials or raw bars. The script makes no trading requests.

The local preview is a snapshot. Run the script again to refresh it. Run `python3 -m unittest discover -s tests` to test the calculations offline.

## Refresh the Nasdaq-100 list

Run `python3 scripts/update_stocks.py` when membership changes. You can also pass a saved copy of the Nasdaq JSON as the first argument. The script checks that all four defaults are present before overwriting `stocks.js`. Keep the CSV in sync with the new list. Use the same settlement date for every ticker and enter percentages as numbers, e.g. `1.44` for 1.44%.

[BNITZ](https://bnitz.org/) created Stock2Face. The [BNITZ rosette](assets/bnitz.svg) is distributed under its [ISC licence](assets/bnitz-LICENSE.txt).

Company logos are stored locally for identification. The SVGs come from [LogoAPI](https://logoapi.sh/) and the PNGs from [Financial Modeling Prep](https://financialmodelingprep.com/). Both Alphabet share classes use the same Google logo.
