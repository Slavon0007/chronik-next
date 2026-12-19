from __future__ import annotations

import json
import unittest
from pathlib import Path

from backend.pipeline import main

FIXTURES = Path(__file__).resolve().parent.parent / "fixtures"


class PipelineTests(unittest.TestCase):
    def test_offline_pipeline_writes_json(self) -> None:
        output = Path(__file__).resolve().parent / ".tmp-events.json"
        try:
            code = main(
                [
                    "--offline",
                    "--no-ai",
                    "--no-geocode",
                    # Keep the fixture current regardless of the actual run date.
                    "--today",
                    "2026-12-05",
                    "--fixture-dir",
                    str(FIXTURES),
                    "--sources",
                    "burg-ronneburg",
                    "--out",
                    str(output),
                ]
            )
            self.assertEqual(code, 0)
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(payload["count"], 1)
            event = payload["events"][0]
            self.assertEqual(event["title"], "Ronneburger Burgweihnacht")
            self.assertEqual(event["category"], "markt")
            self.assertAlmostEqual(event["lat"], 50.2177, places=2)
            self.assertTrue(event["dedupe_key"])
        finally:
            output.unlink(missing_ok=True)

    def test_expired_fixture_is_not_published(self) -> None:
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            output = Path(directory) / "events.json"
            code = main([
                "--offline", "--no-ai", "--no-geocode",
                "--fixture-dir", str(FIXTURES), "--sources", "burg-ronneburg",
                "--today", "2026-12-07", "--out", str(output),
            ])
            self.assertEqual(code, 0)
            payload = json.loads(output.read_text(encoding="utf-8"))
            self.assertEqual(payload["count"], 0)
            self.assertEqual(payload["events"], [])

    def test_requested_invalid_baseline_blocks_publication_without_network(self):
        from tempfile import TemporaryDirectory
        with TemporaryDirectory() as directory:
            root = Path(directory)
            output, report = root / "events.json", root / "health.json"
            code = main(["--offline", "--no-ai", "--sources", "burg-ronneburg",
                         "--baseline", str(root / "missing.json"), "--health-out", str(report),
                         "--out", str(output)])
            self.assertEqual(code, 1)
            self.assertFalse(output.exists())
            self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["reason"], "baseline_unavailable")


if __name__ == "__main__":
    unittest.main()
