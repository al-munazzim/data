# Free Coin Metrics data archives

> **Independent fork:** The upstream `csv/` archive stopped updating in May 2026. This fork does **not** refresh those original multi-metric files. Only [`docs/btc-usd.csv`](docs/btc-usd.csv) is updated daily and published on [GitHub Pages](https://al-munazzim.github.io/data/). The new file contains BTC `PriceUSD` at daily UTC frequency, not all metrics.

These data archives are produced using free Community tier of [Coin Metrics API](https://docs.coinmetrics.io/api).

Scripts for data generation are in [scripts](scripts) directory.

## Available data

### CSV archives

This data is similar to Coin Metrics [Community Data Downloads](https://coinmetrics.io/community-network-data/).

Files:

* `csv/<coin>.csv` - CSV file per coin with all available free metrics
* `https://github.com/coinmetrics/data/archive/refs/heads/master.zip` - All CSV files in a zip archive

The upstream `csv/` archives were historically updated daily, but that schedule is no longer active on this fork. The separate BTC price file above has its own daily GitHub Actions workflow.

## BTC/USD daily download (this fork)

- Direct CSV: https://al-munazzim.github.io/data/btc-usd.csv
- Source: Coin Metrics Community API `btc` / `PriceUSD` / `1d`; the CSV is a separately generated two-column mirror (`time,PriceUSD`). Dates are UTC daily observation dates. This is not a live quote.
- GitHub Action: [daily at 13:17 UTC, or manually](.github/workflows/update-btc-price.yml). It backfills missing days, rechecks the previous 14 days for corrections, refuses stale data, and publishes the `docs/` directory to Pages. It commits data changes to `master`; a `GITHUB_TOKEN` commit alone does not trigger a new Pages build, so the same workflow explicitly deploys Pages.
- Test: `python3 -m unittest discover -s tests -v`. Manual refresh: `python3 scripts/update_btc_price.py --output docs/btc-usd.csv`.
- The dataset is Coin Metrics data under [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/); include attribution to Coin Metrics and do not use it commercially. This fork is not endorsed by Coin Metrics.

## Stability

We will try to keep the layout and file formats of this repository stable, but there is no guarantee. In particular, sets of available assets and metrics can be changed at any time.

## Environment variables

- `OUT` - **required** - the output folder
- `THROTTLE` - when set, throttles the requests to honor the rate limit
- `VERBOSE` - when set, emits additional messages to STDOUT
- `ASSETS` - generate files for the comma-separated list of assets (default: all assets)

Example of a full local debug invocation to generate only BTC and ETH:

```shell
yarn --cwd scripts
mkdir test
OUT=./test THROTTLE=1 VERBOSE=1 ASSETS=btc,eth node ./scripts/generate.js
```

## License

This data is published in the hope it will be useful, but without any warranty. You are using it at your own risk.

Data is made available under the [CC BY-NC 4.0](https://creativecommons.org/licenses/by-nc/4.0/) license.
