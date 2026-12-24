# Stock2Face

[Open Stock2Face](https://bnitzlab.github.io/stock2face/) to compare the 100 Nasdaq-100 companies by sector. Select a face to see its readings or the legend to compare examples. The timestamp is the end of the latest displayed interval in New York time.

- **Colour** shows the price change from the previous session’s close. Red reaches full intensity at −3%, green at +3%, with a neutral face at 0%.
- **Eyes** show cumulative trading volume divided by the average volume over the same part of the previous 20 trading sessions. Each comparison stops at the session’s close on shortened days.
- **Mouth** shows where the latest price sits between the session low and high. It frowns at the low (0%), is straight halfway up (50%) and smiles at the high (100%). If the high and low are identical, the mouth is blank and the detail card shows a dash.

## Production updates

[GitHub Actions](https://github.com/bnitzlab/stock2face/actions/workflows/pages.yml) builds the map on pushes to main, manual runs and market timer requests. It uses the Alpaca trading calendar and [split-adjusted SIP bars](https://docs.alpaca.markets/us/reference/stockbars). Each update uses the latest completed ten-minute interval at least 15 minutes old. The closing snapshot uses the daily close, high and low when available.

The build publishes the same 100 readings in the homepage and `market.json`. Open tabs check every minute and when they regain visibility. An incomplete update leaves the previous snapshot and timestamp in place. Alpaca credentials stay in the build job. Set `APCA_API_KEY_ID` and `APCA_API_SECRET_KEY` as repository Actions secrets and select GitHub Actions as the Pages source.

The [market timer](https://github.com/bnitzlab/stock2face/actions/workflows/market-timer.yml) dispatches updates every ten minutes on weekdays from 09:55 through 16:15 ET. The calendar handles holidays and early closes. The timer uses the GitHub environments `market-wait-1m`, `market-wait-9m`, `market-wait-59m` and `market-wait-359m`, each with the wait indicated by its name. Cron restarts a stopped chain. To restart immediately, run **Market timer** with the defaults. To refresh once, run **Update Stock2Face**.

## Local use

Open `index.html` directly for the 23 December 2026 closing snapshot calculated from [Stock Analysis daily histories](https://stockanalysis.com/stocks/nvda/history/). Production replaces that snapshot with delayed Alpaca data. To preview fresh readings privately, run `python3 scripts/alpaca.py` with Python 3.9+ and Alpaca paper credentials.

Run `python3 -m unittest discover -s tests` and `node tests/check_map.js` to test the calculations, timer and rendering offline. The Pages workflow also checks the rendered faces against the generated snapshot before deployment.

## Constituents

[stocks.js](stocks.js) follows the [Nasdaq-100 membership effective 21 December 2026](https://www.nasdaq.com/press-release/nasdaq-announces-annual-reconstitution-nasdaq-100-indexr-2026-12-12). Alphabet appears once as GOOGL. [sectors.js](sectors.js) groups companies by [TradingView sector](https://www.tradingview.com/symbols/NASDAQ-NDX/components/) in descending market-cap order as of 24 December 2026. All faces have the same size.

When membership changes, run `python3 scripts/update_stocks.py` with an optional saved Nasdaq JSON file. Update the sector lists and company logos together, then check the layout on desktop and mobile.

[BNITZ](https://bnitz.org/) created Stock2Face. The [BNITZ rosette](assets/bnitz.svg) is distributed under its [ISC licence](assets/bnitz-LICENSE.txt). Company logos come from [LogoAPI](https://logoapi.sh/) and [Financial Modeling Prep](https://financialmodelingprep.com/).
