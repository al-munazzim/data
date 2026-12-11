#!/usr/bin/env python3
"""Maintain a daily BTC/USD CSV from Coin Metrics Community API (stdlib only)."""

import argparse
import csv
import io
import json
import os
import re
import tempfile
import time
from datetime import date, timedelta
from decimal import Decimal, InvalidOperation
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode, urlsplit
from urllib.request import Request, urlopen

API = "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics"
FIRST_DAY = date(2010, 7, 18)
DATE_TIME = re.compile(r"^(\d{4}-\d{2}-\d{2})T00:00:00(?:\.\d+)?Z$")


def fetch_json(url):
    """Fetch JSON with bounded retries; never retry malformed data indefinitely."""
    for attempt in range(4):
        try:
            with urlopen(Request(url, headers={"User-Agent": "coinmetrics-btc-daily/1"}), timeout=45) as response:
                return json.load(response)
        except HTTPError as exc:
            if exc.code not in (429, 500, 502, 503, 504) or attempt == 3:
                raise
        except (URLError, TimeoutError):
            if attempt == 3:
                raise
        time.sleep(2 ** attempt)
    raise RuntimeError("Coin Metrics request failed")


def read_prices(path):
    if not path.exists():
        return {}
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if reader.fieldnames != ["time", "PriceUSD"]:
            raise ValueError("unexpected CSV schema")
        prices = {}
        for row in reader:
            day = date.fromisoformat(row["time"])
            if day.isoformat() != row["time"] or day in prices:
                raise ValueError("invalid or duplicate date in CSV")
            value = Decimal(row["PriceUSD"])
            if not value.is_finite() or value <= 0:
                raise ValueError("invalid price in CSV")
            prices[day] = row["PriceUSD"]
        return prices


def update(path, fetch=fetch_json, today=None):
    today = today or date.today()
    prices = read_prices(path)
    start = max(FIRST_DAY, max(prices) - timedelta(days=14)) if prices else FIRST_DAY
    url = API + "?" + urlencode({
        "assets": "btc", "metrics": "PriceUSD", "frequency": "1d",
        "start_time": start.isoformat(), "page_size": 10000,
    })
    received = set()
    pages = 0
    while url:
        parts = urlsplit(url)
        if parts.scheme != "https" or parts.hostname != "community-api.coinmetrics.io" or parts.port is not None or not parts.path.startswith("/v4/timeseries/asset-metrics"):
            raise ValueError("untrusted pagination URL")
        if url in received or pages >= 20:
            raise ValueError("pagination loop or excessive pages")
        received.add(url)
        pages += 1
        payload = fetch(url)
        if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
            raise ValueError("invalid Coin Metrics response")
        for row in payload["data"]:
            if row.get("asset") != "btc":
                raise ValueError("unexpected asset")
            match = DATE_TIME.fullmatch(row.get("time", ""))
            if not match:
                raise ValueError("unexpected observation time")
            day = date.fromisoformat(match.group(1))
            if day < start or day >= today:
                raise ValueError("observation outside completed UTC days")
            value = row.get("PriceUSD")
            if value is None or value == "":
                continue
            try:
                number = Decimal(str(value))
            except InvalidOperation as exc:
                raise ValueError("invalid price") from exc
            if not number.is_finite() or number <= 0:
                raise ValueError("invalid price")
            prices[day] = str(value)
        url = payload.get("next_page_url")

    if not prices or max(prices) < today - timedelta(days=3):
        raise ValueError("Coin Metrics data missing or stale; refusing to publish")
    output = io.StringIO(newline="")
    writer = csv.writer(output, lineterminator="\n")
    writer.writerow(["time", "PriceUSD"])
    for day in sorted(prices):
        writer.writerow([day.isoformat(), prices[day]])
    new_content = output.getvalue()
    if path.exists() and path.read_text(encoding="utf-8") == new_content:
        return False
    path.parent.mkdir(parents=True, exist_ok=True)
    name = None
    try:
        with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=path.parent, prefix=".btc-usd-", delete=False) as file:
            name = file.name
            file.write(new_content)
        os.replace(name, path)
    finally:
        if name and os.path.exists(name):
            os.unlink(name)
    print(f"Updated {path}: {len(prices)} observations, latest {max(prices)}")
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=Path("docs/btc-usd.csv"))
    args = parser.parse_args()
    update(args.output, today=date.today())


if __name__ == "__main__":
    main()
