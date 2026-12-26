import socket
import unittest
from unittest.mock import patch

import httpx

import audit


def dns_result(*ip_addresses):
    return [
        (
            socket.AF_INET,
            socket.SOCK_STREAM,
            6,
            "",
            (ip_address, 0),
        )
        for ip_address in ip_addresses
    ]


class SafeUrlTests(unittest.TestCase):
    def test_public_ip_is_allowed(self):
        with patch.object(
            audit.socket,
            "getaddrinfo",
            return_value=dns_result("93.184.216.34"),
        ):
            self.assertTrue(audit.is_safe_url("https://example.com"))

    def test_private_and_loopback_ips_are_blocked(self):
        unsafe_ips = (
            "127.0.0.1",
            "10.0.0.5",
            "192.168.1.10",
            "169.254.169.254",
        )

        for ip_address in unsafe_ips:
            with self.subTest(ip_address=ip_address):
                with patch.object(
                    audit.socket,
                    "getaddrinfo",
                    return_value=dns_result(ip_address),
                ):
                    self.assertFalse(
                        audit.is_safe_url("https://example.com")
                    )

    def test_mixed_public_and_private_dns_is_blocked(self):
        with patch.object(
            audit.socket,
            "getaddrinfo",
            return_value=dns_result("93.184.216.34", "127.0.0.1"),
        ):
            self.assertFalse(audit.is_safe_url("https://example.com"))

    def test_unsafe_url_shapes_are_blocked(self):
        unsafe_urls = (
            "ftp://example.com",
            "https://user:password@example.com",
            "https://example.com:8443",
            "https://",
        )

        for url in unsafe_urls:
            with self.subTest(url=url):
                self.assertFalse(audit.is_safe_url(url))


class SafeFetchTests(unittest.TestCase):
    def test_redirect_to_private_address_is_blocked(self):
        request = httpx.Request("GET", "https://example.com")
        redirect = httpx.Response(
            302,
            headers={"location": "http://127.0.0.1:8000/leads"},
            content=b"",
            request=request,
        )

        with patch.object(
            audit,
            "is_safe_url",
            side_effect=[True, False],
        ), patch.object(audit.httpx, "stream") as mock_stream:
            mock_stream.return_value.__enter__.return_value = redirect

            with self.assertRaisesRegex(ValueError, "Blocked unsafe URL"):
                audit.safe_fetch(
                    "GET",
                    "https://example.com",
                    timeout=10,
                )

        self.assertEqual(mock_stream.call_count, 1)

    def test_oversized_response_is_blocked(self):
        request = httpx.Request("GET", "https://example.com")
        response = httpx.Response(
            200,
            headers={"content-type": "text/html"},
            content=b"0123456789",
            request=request,
        )

        with patch.object(
            audit,
            "is_safe_url",
            return_value=True,
        ), patch.object(audit.httpx, "stream") as mock_stream:
            mock_stream.return_value.__enter__.return_value = response

            with self.assertRaisesRegex(ValueError, "Response too large"):
                audit.safe_fetch(
                    "GET",
                    "https://example.com",
                    timeout=10,
                    max_response_bytes=5,
                )

    def test_small_response_is_returned(self):
        request = httpx.Request("GET", "https://example.com")
        response = httpx.Response(
            200,
            headers={"content-type": "text/html"},
            content=b"hello",
            request=request,
        )

        with patch.object(
            audit,
            "is_safe_url",
            return_value=True,
        ), patch.object(audit.httpx, "stream") as mock_stream:
            mock_stream.return_value.__enter__.return_value = response

            result = audit.safe_fetch(
                "GET",
                "https://example.com",
                timeout=10,
            )

        self.assertEqual(result.status_code, 200)
        self.assertEqual(result.content, b"hello")
        self.assertEqual(str(result.url), "https://example.com")


if __name__ == "__main__":
    unittest.main()