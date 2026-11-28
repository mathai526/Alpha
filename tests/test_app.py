import csv
import os
import tempfile
import unittest
from pathlib import Path


_test_dir = tempfile.TemporaryDirectory()
os.environ["ALPHA_CSV_FILE"] = str(Path(_test_dir.name) / "results.csv")

from app import app, get_stats  # noqa: E402


class AlphaAppTests(unittest.TestCase):
    def setUp(self):
        self.client = app.test_client()

    @staticmethod
    def prediction_form(**overrides):
        form = {
            "h_name": "Arsenal",
            "h_scored": "8",
            "h_conceded": "4",
            "h_btts": "3",
            "h_venue": "0.8",
            "h_form": "W,D,W,L,W",
            "a_name": "Chelsea",
            "a_scored": "6",
            "a_conceded": "7",
            "a_btts": "4",
            "a_venue": "0.75",
            "a_form": "L,W,D,L,W",
            "bankroll": "1000",
        }
        form.update(overrides)
        return form

    def test_home_page_and_health_check(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Build a prediction", response.data)
        self.assertEqual(self.client.get("/health").json, {"status": "ok"})

    def test_valid_prediction_returns_estimate(self):
        response = self.client.post("/predict", data=self.prediction_form())
        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Match outlook", response.data)
        self.assertIn(b"Arsenal vs Chelsea", response.data)

    def test_prediction_rejects_non_finite_inputs(self):
        response = self.client.post("/predict", data=self.prediction_form(h_venue="nan"))
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"venue BTTS rate", response.data)

        response = self.client.post("/predict", data=self.prediction_form(bankroll="inf"))
        self.assertEqual(response.status_code, 400)
        self.assertIn(b"Bankroll must be", response.data)

    def test_tracker_rejects_non_finite_numbers(self):
        response = self.client.post(
            "/add",
            data={
                "match": "Arsenal vs Chelsea",
                "pick": "BTTS — Yes",
                "odds": "nan",
                "stake": "10",
                "result": "WON",
                "profit": "7.50",
            },
        )
        self.assertEqual(response.status_code, 400)

    def test_tracker_metrics_ignore_malformed_settled_rows(self):
        response = self.client.post(
            "/add",
            data={
                "match": "Arsenal vs Chelsea",
                "pick": "BTTS — Yes",
                "odds": "1.75",
                "stake": "10",
                "result": "WON",
                "profit": "7.50",
            },
        )
        self.assertEqual(response.status_code, 303)

        with open(os.environ["ALPHA_CSV_FILE"], "a", newline="", encoding="utf-8") as file:
            csv.writer(file).writerow(
                ["2026-01-01", "Bad row", "Pick", "1.5", "nan", "LOST", "-5", "", ""]
            )

        _rows, win_rate, roi, settled, profit = get_stats()
        self.assertEqual((win_rate, roi, settled, profit), (100.0, 75.0, 1, 7.5))

    def test_oversized_request_returns_clear_error(self):
        response = self.client.post("/add", data={"match": "x" * (16 * 1024)})
        self.assertEqual(response.status_code, 413)
        self.assertIn(b"form is too large", response.data)


if __name__ == "__main__":
    unittest.main()
