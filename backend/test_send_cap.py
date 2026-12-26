import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import database
import main


class DailySendLimitTests(unittest.TestCase):
    def test_limit_parsing(self):
        cases = (
            ({}, 20),
            ({"DAILY_SEND_LIMIT": "2"}, 2),
            ({"DAILY_SEND_LIMIT": "0"}, 0),
            ({"DAILY_SEND_LIMIT": "-5"}, 0),
            ({"DAILY_SEND_LIMIT": "invalid"}, 20),
        )

        for environment, expected in cases:
            with self.subTest(environment=environment):
                with patch.dict(os.environ, environment, clear=True):
                    self.assertEqual(main.daily_send_limit(), expected)


class SendCapDatabaseTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "test.db"
        database.init_db()

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def add_lead(
        self,
        business_name,
        email="owner@example.com",
        stage="new",
        archived_at=None,
    ):
        conn = database.get_connection()
        cursor = conn.execute(
            """
            INSERT INTO leads (
                business_name,
                email,
                stage,
                archived_at
            )
            VALUES (?, ?, ?, ?)
            """,
            (business_name, email, stage, archived_at),
        )
        conn.commit()
        lead_id = cursor.lastrowid
        conn.close()
        return lead_id

    def add_message(
        self,
        lead_id,
        status="approved",
        sent_at_sql=None,
    ):
        conn = database.get_connection()

        if sent_at_sql is None:
            cursor = conn.execute(
                """
                INSERT INTO messages (lead_id, subject, body, status)
                VALUES (?, 'Test subject', 'Test body', ?)
                """,
                (lead_id, status),
            )
        else:
            cursor = conn.execute(
                f"""
                INSERT INTO messages (
                    lead_id,
                    subject,
                    body,
                    status,
                    sent_at
                )
                VALUES (
                    ?,
                    'Test subject',
                    'Test body',
                    ?,
                    {sent_at_sql}
                )
                """,
                (lead_id, status),
            )

        conn.commit()
        message_id = cursor.lastrowid
        conn.close()
        return message_id

    def test_ready_to_send_respects_remaining_limit(self):
        sent_lead = self.add_lead("Already Sent")
        self.add_message(
            sent_lead,
            status="sent",
            sent_at_sql="datetime('now')",
        )

        approved_ids = []
        for number in range(3):
            lead_id = self.add_lead(f"Approved {number}")
            approved_ids.append(self.add_message(lead_id))

        with patch.dict(
            os.environ,
            {"DAILY_SEND_LIMIT": "3"},
            clear=True,
        ):
            ready = main.ready_to_send()
            status = main.send_cap_status()

        self.assertEqual(
            [message["id"] for message in ready],
            approved_ids[:2],
        )
        self.assertEqual(status["sent_today"], 1)
        self.assertEqual(status["remaining_today"], 2)
        self.assertEqual(status["approved_waiting"], 3)

    def test_zero_limit_pauses_sending(self):
        lead_id = self.add_lead("Paused Lead")
        self.add_message(lead_id)

        with patch.dict(
            os.environ,
            {"DAILY_SEND_LIMIT": "0"},
            clear=True,
        ):
            self.assertEqual(main.ready_to_send(), [])
            status = main.send_cap_status()

        self.assertEqual(status["remaining_today"], 0)
        self.assertEqual(status["approved_waiting"], 1)

    def test_unsafe_or_unreachable_leads_are_excluded(self):
        valid_lead = self.add_lead("Valid Lead")
        valid_message = self.add_message(valid_lead)

        excluded_leads = (
            self.add_lead(
                "Archived Lead",
                archived_at="2026-12-26 10:00:00",
            ),
            self.add_lead("Opted Out Lead", stage="opted_out"),
            self.add_lead("Lost Lead", stage="lost"),
            self.add_lead("No Email Lead", email=None),
            self.add_lead("Blank Email Lead", email="   "),
        )

        for lead_id in excluded_leads:
            self.add_message(lead_id)

        with patch.dict(
            os.environ,
            {"DAILY_SEND_LIMIT": "20"},
            clear=True,
        ):
            ready = main.ready_to_send()
            status = main.send_cap_status()

        self.assertEqual(
            [message["id"] for message in ready],
            [valid_message],
        )
        self.assertEqual(status["approved_waiting"], 1)

    def test_yesterdays_send_does_not_use_todays_limit(self):
        sent_lead = self.add_lead("Sent Yesterday")
        self.add_message(
            sent_lead,
            status="sent",
            sent_at_sql="datetime('now', '-1 day')",
        )

        approved_lead = self.add_lead("Approved Today")
        approved_message = self.add_message(approved_lead)

        with patch.dict(
            os.environ,
            {"DAILY_SEND_LIMIT": "1"},
            clear=True,
        ):
            ready = main.ready_to_send()
            status = main.send_cap_status()

        self.assertEqual(
            [message["id"] for message in ready],
            [approved_message],
        )
        self.assertEqual(status["sent_today"], 0)
        self.assertEqual(status["remaining_today"], 1)


if __name__ == "__main__":
    unittest.main()