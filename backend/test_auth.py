import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

import main


class ApiKeyAuthenticationTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(main.app)

    def test_health_stays_public_when_key_is_configured(self):
        with patch.dict(os.environ, {"FREELANCER_API_KEY": "test-secret"}):
            response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)

    def test_protected_endpoint_rejects_missing_key(self):
        with patch.dict(os.environ, {"FREELANCER_API_KEY": "test-secret"}):
            response = self.client.get("/metrics")

        self.assertEqual(response.status_code, 401)

    def test_protected_endpoint_rejects_wrong_key(self):
        with patch.dict(os.environ, {"FREELANCER_API_KEY": "test-secret"}):
            response = self.client.get(
                "/metrics",
                headers={"x-api-key": "wrong-secret"},
            )

        self.assertEqual(response.status_code, 401)

    def test_protected_endpoint_accepts_correct_key(self):
        with patch.dict(os.environ, {"FREELANCER_API_KEY": "test-secret"}):
            response = self.client.get(
                "/metrics",
                headers={"x-api-key": "test-secret"},
            )

        self.assertEqual(response.status_code, 200)

    def test_local_development_works_without_configured_key(self):
        with patch.dict(os.environ, {}, clear=True):
            response = self.client.get("/metrics")

        self.assertEqual(response.status_code, 200)


if __name__ == "__main__":
    unittest.main()