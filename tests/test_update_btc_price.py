import csv
import io
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import update_btc_price as updater


class UpdatePriceTests(unittest.TestCase):
    def test_bootstrap_paginates_and_writes_daily_price_csv(self):
        calls = []

        def fetch(url):
            calls.append(url)
            if "page=second" in url:
                return {"data": [{"asset": "btc", "time": "2026-12-10T00:00:00.000000000Z", "PriceUSD": "47010.356"}]}
            return {
                "data": [{"asset": "btc", "time": "2026-12-09T00:00:00.000000000Z", "PriceUSD": "50439.55"}],
                "next_page_url": "https://community-api.coinmetrics.io/v4/timeseries/asset-metrics?page=second",
            }

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "btc-usd.csv"
            updater.update(path, fetch=fetch, today=date(2026, 12, 11))
            with path.open(newline="") as file:
                self.assertEqual(list(csv.reader(file)), [
                    ["time", "PriceUSD"],
                    ["2026-12-09", "50439.55"],
                    ["2026-12-10", "47010.356"],
                ])
        self.assertEqual(len(calls), 2)
        self.assertIn("assets=btc", calls[0])
        self.assertIn("metrics=PriceUSD", calls[0])

    def test_existing_history_is_kept_and_recent_revisions_are_applied(self):
        calls = []
        def fetch(url):
            calls.append(url)
            return {"data": [
                {"asset": "btc", "time": "2026-12-09T00:00:00Z", "PriceUSD": "101"},
                {"asset": "btc", "time": "2026-12-10T00:00:00Z", "PriceUSD": "102"},
            ]}

        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "btc-usd.csv"
            path.write_text("time,PriceUSD\n2026-12-01,10\n2026-12-09,100\n")
            self.assertTrue(updater.update(path, fetch=fetch, today=date(2026, 12, 11)))
            self.assertEqual(path.read_text(), "time,PriceUSD\n2026-12-01,10\n2026-12-09,101\n2026-12-10,102\n")
            self.assertFalse(updater.update(path, fetch=fetch, today=date(2026, 12, 11)))
            self.assertIn("start_time=2026-11-25", calls[0])
            self.assertIn("start_time=2026-11-26", calls[1])

    def test_bad_pagination_never_replaces_existing_file(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "btc-usd.csv"
            original = "time,PriceUSD\n2026-12-10,100\n"
            path.write_text(original)
            def fetch(url):
                return {"data": [], "next_page_url": "https://example.com/steal"}
            with self.assertRaisesRegex(ValueError, "untrusted pagination"):
                updater.update(path, fetch=fetch, today=date(2026, 12, 11))
            self.assertEqual(path.read_text(), original)

    def test_missing_recent_observation_refuses_publication(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "btc-usd.csv"
            with self.assertRaisesRegex(ValueError, "stale"):
                updater.update(path, fetch=lambda url: {"data": [
                    {"asset": "btc", "time": "2010-07-18T00:00:00Z", "PriceUSD": "0.07"}
                ]}, today=date(2026, 12, 11))
            self.assertFalse(path.exists())


if __name__ == "__main__":
    unittest.main()
