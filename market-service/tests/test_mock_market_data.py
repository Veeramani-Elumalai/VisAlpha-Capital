import unittest
from datetime import date

from Services.mock_market_data import (
    get_mock_financials,
    get_mock_history,
    get_mock_price,
    get_mock_sector_data,
)


class MockMarketDataTests(unittest.TestCase):
    def test_history_is_deterministic_ordered_and_marked_synthetic(self):
        first = get_mock_history("AAPL", days=30)
        second = get_mock_history("AAPL", days=30)

        self.assertEqual(first, second)
        self.assertEqual(first["dataSource"], "synthetic_demo")
        self.assertGreater(len(first["history"]), 10)
        dates = [date.fromisoformat(point["date"]) for point in first["history"]]
        self.assertEqual(dates, sorted(dates))
        self.assertTrue(all(day.weekday() < 5 for day in dates))

    def test_financials_have_annual_and_quarterly_history(self):
        data = get_mock_financials("MSFT")

        self.assertEqual(data["dataSource"], "synthetic_demo")
        self.assertEqual(len(data["annual"]), 5)
        self.assertEqual(len(data["quarterly"]), 12)
        self.assertEqual(len(data["revenueSeries"]), 5)
        self.assertGreater(data["revenueCagr"], 0)
        self.assertGreater(data["profitCagr"], 0)

    def test_price_and_sector_shapes_support_existing_features(self):
        price = get_mock_price("AAPL")
        sector = get_mock_sector_data("Technology")

        self.assertEqual(price["dataSource"], "synthetic_demo")
        self.assertGreater(price["price"], 0)
        self.assertEqual(sector["dataSource"], "synthetic_demo")
        self.assertEqual(sector["sector"], "Technology")
        self.assertTrue(sector["stocks"])
        self.assertTrue(sector["industries"])

    def test_unknown_sector_returns_an_error(self):
        self.assertIn("error", get_mock_sector_data("Not a Sector"))


if __name__ == "__main__":
    unittest.main()
