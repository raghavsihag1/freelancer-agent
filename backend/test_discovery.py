import sqlite3
import unittest

from discovery import (
    extract_contacts,
    find_duplicate,
    normalize_phone,
    normalize_website,
    score_discovered_lead,
)


class DiscoveryExtractionTests(unittest.TestCase):
    def test_extracts_email_phone_and_contact_link(self):
        contacts = extract_contacts(
            """
            <a href="mailto:hello@democlinic.in">Email</a>
            <p>+91 98765 43210</p>
            <a href="/contact-us">Contact</a>
            """,
            "https://democlinic.in",
        )

        self.assertEqual(contacts["emails"], ["hello@democlinic.in"])
        self.assertEqual(contacts["phones"], ["9876543210"])
        self.assertEqual(
            contacts["contact_links"],
            ["https://democlinic.in/contact-us"],
        )

    def test_ignores_placeholder_email(self):
        contacts = extract_contacts(
            "<p>name@example.com</p>",
            "https://democlinic.in",
        )
        self.assertEqual(contacts["emails"], [])


class DiscoveryNormalizationTests(unittest.TestCase):
    def test_normalizes_website(self):
        self.assertEqual(
            normalize_website("https://www.DemoClinic.in/"),
            "democlinic.in",
        )

    def test_normalizes_phone(self):
        self.assertEqual(
            normalize_phone("+91 98765 43210"),
            "9876543210",
        )


class DiscoveryDeduplicationTests(unittest.TestCase):
    def setUp(self):
        self.conn = sqlite3.connect(":memory:")
        self.conn.row_factory = sqlite3.Row

        for table in ("discovered_leads", "leads"):
            self.conn.execute(
                f"""
                CREATE TABLE {table} (
                    id INTEGER,
                    business_name TEXT,
                    city TEXT,
                    website TEXT,
                    email TEXT,
                    phone TEXT
                )
                """
            )

        self.conn.execute(
            """
            INSERT INTO leads
            VALUES (
                1,
                'Demo Clinic',
                'Zirakpur',
                'https://www.democlinic.in/',
                'hello@democlinic.in',
                '9876543210'
            )
            """
        )

    def tearDown(self):
        self.conn.close()

    def test_detects_duplicate_website(self):
        duplicate = find_duplicate(
            self.conn,
            {"website": "democlinic.in"},
        )
        self.assertEqual(duplicate["reason"], "website")

    def test_unrelated_business_is_not_duplicate(self):
        duplicate = find_duplicate(
            self.conn,
            {
                "business_name": "Other Clinic",
                "city": "Mohali",
                "website": "https://otherclinic.in",
            },
        )
        self.assertIsNone(duplicate)


class DiscoveryScoringTests(unittest.TestCase):
    def test_scores_contactable_business(self):
        result = score_discovered_lead(
            {
                "email": "hello@democlinic.in",
                "phone": "9876543210",
                "website": "https://democlinic.in",
                "segment": "clinic",
                "city": "Zirakpur",
            },
            audit_score=40,
        )
        self.assertEqual(result["score"], 84)


if __name__ == "__main__":
    unittest.main()