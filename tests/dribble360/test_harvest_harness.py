"""
Unit tests for Dribble360 Elite Harvest Harness (Stage B)
Branch: epic66/dribble360-harvest
"""

import os
import sys
import time
import gzip
import tempfile
import hashlib
import unittest
from unittest.mock import patch, MagicMock

# Add project root to sys.path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

from scripts.dribble360.harvest import (
    mask_secrets,
    TokenBucketLimiter,
    HarvestLedger,
    save_raw_response,
    build_harvest_queue,
    DAILY_HARD_STOP,
    MIN_SLEEP_SEC,
    VENDOR_DAILY_LIMIT,
    SAFETY_CAP_RATIO,
)


class TestDribble360HarvestHarness(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_01_mask_secrets(self):
        """Test that API keys and bearer tokens are properly redacted."""
        raw_token = "drb_3a450402e86a11efa82242010a80004f"
        log_msg = f"Request failed with key {raw_token} using Bearer {raw_token}"
        masked = mask_secrets(log_msg)

        self.assertNotIn(raw_token, masked)
        self.assertIn("drb_***[REDACTED]***", masked)
        self.assertIn("Bearer ***[REDACTED]***", masked)

        # Normal text should remain untouched
        normal_msg = "Fetched 100 rows for ENG-PL 2024/2025"
        self.assertEqual(mask_secrets(normal_msg), normal_msg)

    def test_02_token_bucket_limiter(self):
        """Test that rate limiter enforces minimum sleep interval between calls."""
        interval = 0.1  # 100ms for fast unit testing
        limiter = TokenBucketLimiter(min_interval=interval)

        start = time.time()
        limiter.wait()
        limiter.wait()
        elapsed = time.time() - start

        self.assertGreaterEqual(elapsed, interval)

    def test_03_save_raw_response_and_sha256(self):
        """Test byte-exact raw gzip saving and sha256 verification."""
        test_payload = b'{"status": "ok", "count": 2, "rows": [{"id": 1}, {"id": 2}]}'
        expected_sha = hashlib.sha256(test_payload).hexdigest()

        # Patch RAW_DIR to temporary directory
        temp_raw_dir = os.path.join(self.temp_dir.name, "raw")
        with patch("scripts.dribble360.harvest.RAW_DIR", temp_raw_dir):
            file_path, sha_hash = save_raw_response(
                endpoint="team_matches",
                league="ENG-PL",
                season="2024/2025",
                page=0,
                raw_bytes=test_payload,
            )

            self.assertTrue(os.path.exists(file_path))
            self.assertEqual(sha_hash, expected_sha)
            self.assertTrue(file_path.endswith(".json.gz"))

            # Decompress and verify byte-for-byte exactness
            with gzip.open(file_path, "rb") as gz:
                decompressed = gz.read()
            self.assertEqual(decompressed, test_payload)

    def test_04_harvest_ledger_idempotence(self):
        """Test ledger request hashing, status recording, and idempotency."""
        db_path = os.path.join(self.temp_dir.name, "test_ledger.sqlite")
        ledger = HarvestLedger(db_path=db_path)

        url = "https://dribble360.com/api/v1/team_matches"
        params = {"limit": 1000, "season_id": "6pdwluctev9iebv00r4qqukno"}
        req_hash = HarvestLedger.compute_request_hash(url, params)

        # Initially should not be completed
        self.assertFalse(ledger.is_completed(req_hash))
        self.assertEqual(ledger.get_today_requests(), 0)

        # Record a 200 OK response
        ledger.record_request(
            req_hash=req_hash,
            endpoint="/team_matches",
            league="ENG-PL",
            season="2024/2025",
            page=0,
            url=f"{url}?limit=1000&season_id=6pdwluctev9iebv00r4qqukno",
            http_status=200,
            response_bytes=1024,
            row_count=20,
            raw_path="/fake/path.json.gz",
            raw_sha256="fake_sha256",
            remaining_quota=4999,
        )

        # Now should be completed and today count should be 1
        self.assertTrue(ledger.is_completed(req_hash))
        self.assertEqual(ledger.get_today_requests(), 1)

        # Total stored check
        stored = ledger.get_total_stored()
        self.assertEqual(stored["completed_requests"], 1)
        self.assertEqual(stored["total_rows"], 20)
        self.assertEqual(stored["total_bytes"], 1024)

    def test_05_daily_cap_constants_and_budget(self):
        """Test quota arithmetic meets the strict 85% safety boundary."""
        self.assertEqual(VENDOR_DAILY_LIMIT, 5000)
        self.assertEqual(SAFETY_CAP_RATIO, 0.85)
        self.assertEqual(DAILY_HARD_STOP, 4250)
        self.assertGreaterEqual(MIN_SLEEP_SEC, 2.0)

    def test_06_build_harvest_queue_priorities(self):
        """Test queue builder correctly partitions P0, P1, P3 tiers and parameters."""
        full_queue = build_harvest_queue(tier="ALL")
        p0_queue = build_harvest_queue(tier="P0")
        p1_queue = build_harvest_queue(tier="P1")
        p3_queue = build_harvest_queue(tier="P3")

        self.assertGreater(len(full_queue), 0)
        self.assertGreater(len(p0_queue), 0)
        self.assertGreater(len(p1_queue), 0)
        self.assertGreater(len(p3_queue), 0)

        # P0 should strictly contain /team_matches
        for item in p0_queue:
            self.assertEqual(item["tier"], "P0")
            self.assertEqual(item["endpoint"], "/team_matches")
            self.assertIn("limit", item["params"])

        # Filter by league test
        pl_queue = build_harvest_queue(tier="P0", target_league="ENG-PL")
        self.assertEqual(len(pl_queue), 6)  # 6 mapped seasons for ENG-PL
        for item in pl_queue:
            self.assertEqual(item["league"], "ENG-PL")

    def test_07_fail_closed_on_auth_error(self):
        """Test that runner halts immediately on HTTP 401/403 and records error."""
        import urllib.error
        from scripts.dribble360.harvest import run_harvest

        db_path = os.path.join(self.temp_dir.name, "auth_ledger.sqlite")
        with patch.dict(os.environ, {"DRIBBLE360_API_KEY": "drb_test_dummy_key"}), \
             patch("scripts.dribble360.harvest.LEDGER_DB_PATH", db_path), \
             patch("urllib.request.urlopen") as mock_url:
            
            # Setup mock to raise HTTPError 401
            mock_url.side_effect = urllib.error.HTTPError(
                url="https://dribble360.com/api/v1/team_matches",
                code=401,
                msg="Unauthorized",
                hdrs={},
                fp=None
            )

            # Running harvest should halt after 1 attempt without retries
            run_harvest(tier="P0", max_calls=5, target_league="ENG-PL", target_season="2024/2025")
            self.assertEqual(mock_url.call_count, 1)

            # Check error was logged in ledger
            ledger = HarvestLedger(db_path=db_path)
            today_calls = ledger.get_today_requests()
            self.assertEqual(today_calls, 1)

    def test_08_daily_cap_halt(self):
        """Test that runner halts immediately if daily limit (4250) has been reached."""
        from scripts.dribble360.harvest import run_harvest

        db_path = os.path.join(self.temp_dir.name, "cap_ledger.sqlite")
        with patch.dict(os.environ, {"DRIBBLE360_API_KEY": "drb_test_dummy_key"}), \
             patch("scripts.dribble360.harvest.LEDGER_DB_PATH", db_path), \
             patch.object(HarvestLedger, "get_today_requests", return_value=4250), \
             patch("urllib.request.urlopen") as mock_url:

            run_harvest(tier="P0", max_calls=10)
            mock_url.assert_not_called()


if __name__ == "__main__":
    unittest.main()
