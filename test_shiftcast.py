import io
import json
import unittest
from datetime import date
from unittest.mock import patch
from urllib.error import URLError

from brief import generate
from forecast import build, load_days, replay_rows


class ReplayTests(unittest.TestCase):
    def test_current_day_counts_do_not_change_its_features(self):
        counts, calendar = load_days()
        day = date(2012, 10, 2)
        before = [row[-2:] for row in replay_rows(counts, calendar) if row[0] == day]
        counts[day].clear()
        after = [row[-2:] for row in replay_rows(counts, calendar) if row[0] == day]
        self.assertEqual(len(after), 24)
        self.assertEqual(before, after)

    def test_helpers_score_only_observed_hours(self):
        result = build()
        test = [row for rows in result["days"].values() for row in rows]
        self.assertEqual(len(test), 92 * 24)
        observed = [row for row in test if row["actual"] is not None]
        self.assertEqual(len(observed), result["metrics"]["test_hours"])
        self.assertTrue(all(r["lower"] <= r["forecast"] <= r["upper"] for r in test))


class BriefTests(unittest.TestCase):
    rows = [{"hour": 8, "forecast": 400, "lower": 200, "upper": 600}]

    def test_model_can_order_evidence(self):
        message = {"message": {"content": '{"ids": ["uncertainty", "watch"]}'}}
        with patch("brief.urlopen", return_value=io.StringIO(json.dumps(message))) as request:
            result = generate(self.rows, 500, "Focus on uncertainty", "demo")
        self.assertEqual(result["source"], "LLM-selected evidence (demo)")
        self.assertEqual([row["id"] for row in result["evidence"]], ["uncertainty", "watch"])
        self.assertIn("Focus on uncertainty", request.call_args.args[0].data.decode())

    def test_unknown_evidence_drops_entire_model_response(self):
        message = {"message": {"content": '{"ids": ["peak", "invented"]}'}}
        with patch("brief.urlopen", return_value=io.StringIO(json.dumps(message))):
            result = generate(self.rows, 500, "Capacity", "demo")
        self.assertIn("fallback", result["source"])
        self.assertEqual([row["id"] for row in result["evidence"]], ["capacity", "peak", "watch"])

    def test_unavailable_service_returns_brief(self):
        with patch("brief.urlopen", side_effect=URLError("offline")):
            result = generate(self.rows, 500, "Capacity", "demo")
        self.assertIn("fallback", result["source"])
        self.assertEqual(len(result["evidence"]), 3)


if __name__ == "__main__":
    unittest.main()
