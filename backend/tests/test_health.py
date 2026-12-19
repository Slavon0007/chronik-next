import unittest
from datetime import date
from backend.health import source_health, publication_check, markdown_report

TODAY = date(2026, 12, 8)


def record(**overrides):
    row = {"slug": "calendar", "name": "Calendar", "url": "https://example.org/",
           "pages": 1, "extracted": 20, "invalid": 0, "upcoming": 15,
           "located": 15, "without_location": 0, "errors": [], "budget_reached": False}
    return row | overrides


class HealthTests(unittest.TestCase):
    def test_detects_silent_parser_failure_and_large_drop(self):
        baseline = {"summary": {"source_counts": {"calendar": 100}}}
        health = source_health([record(extracted=0, upcoming=0, located=0)], baseline, TODAY)
        self.assertIn("no_events_extracted", health["sources"][0]["flags"])
        self.assertIn("extraction_drop_over_60_percent", health["sources"][0]["flags"])
        self.assertEqual(health["status"], "degraded")
        self.assertIn("calendar", markdown_report(health))

    def test_failure_retains_last_success_and_diagnostics(self):
        baseline = {"summary": {"health": {"sources": [{"slug": "calendar", "extracted": 20,
                     "last_success_at": "2026-12-07T04:00:00+00:00"}]}}}
        row = source_health([record(errors=["HTTP 403"], without_location=2)], baseline, TODAY)["sources"][0]
        self.assertEqual(row["status"], "error")
        self.assertEqual(row["last_success_at"], "2026-12-07T04:00:00+00:00")
        self.assertIn("events_without_location", row["flags"])

    def test_publication_guard_ignores_natural_expiration(self):
        old = {"events": [{"end_date": "2026-12-06"}] * 100 + [{"end_date": "2027-01-01"}] * 30}
        self.assertFalse(publication_check([None] * 30, old, TODAY)["blocked"])
        self.assertTrue(publication_check([None] * 10, old, TODAY)["blocked"])
        self.assertFalse(publication_check([], {}, TODAY)["blocked"])
