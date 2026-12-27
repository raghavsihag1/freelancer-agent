import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main


class RateLimitTest(unittest.TestCase):
    def setUp(self):
        main.request_times.clear()
        self.client = TestClient(main.app)

    def test_requests_over_limit_return_429(self):
        with patch.dict(
            os.environ,
            {
                "FREELANCER_API_KEY": "",
                "RATE_LIMIT_PER_MINUTE": "2",
            },
        ):
            self.assertEqual(self.client.get("/leads").status_code, 200)
            self.assertEqual(self.client.get("/leads").status_code, 200)

            response = self.client.get("/leads")

            self.assertEqual(response.status_code, 429)
            self.assertIn("Retry-After", response.headers)

    def test_health_is_not_rate_limited(self):
        with patch.dict(
            os.environ,
            {
                "FREELANCER_API_KEY": "",
                "RATE_LIMIT_PER_MINUTE": "1",
            },
        ):
            for _ in range(3):
                self.assertEqual(
                    self.client.get("/health").status_code,
                    200,
                )


if __name__ == "__main__":
    unittest.main()