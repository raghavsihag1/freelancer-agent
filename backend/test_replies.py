import tempfile
import unittest
from pathlib import Path

import database
import main


class ArchivedRepliesTest(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.original_db_path = database.DB_PATH
        database.DB_PATH = Path(self.temp_dir.name) / "test.db"
        database.init_db()

        conn = database.get_connection()
        active_id = conn.execute(
            """
            INSERT INTO leads (business_name, stage)
            VALUES ('Active Demo', 'replied')
            """
        ).lastrowid
        archived_id = conn.execute(
            """
            INSERT INTO leads (
                business_name,
                stage,
                archived_at
            )
            VALUES (
                'Archived Demo',
                'opted_out',
                CURRENT_TIMESTAMP
            )
            """
        ).lastrowid

        conn.executemany(
            """
            INSERT INTO replies (lead_id, body, intent)
            VALUES (?, ?, ?)
            """,
            [
                (active_id, "How much does it cost?", "price"),
                (archived_id, "Please stop contacting me.", "opt_out"),
            ],
        )
        conn.commit()
        conn.close()

    def tearDown(self):
        database.DB_PATH = self.original_db_path
        self.temp_dir.cleanup()

    def test_archived_replies_are_hidden(self):
        replies = main.list_replies()

        self.assertEqual(len(replies), 1)
        self.assertEqual(replies[0]["business_name"], "Active Demo")
        self.assertEqual(replies[0]["intent"], "price")

    def test_metrics_exclude_archived_replies(self):
        result = main.metrics()

        self.assertEqual(result["replies"]["total"], 1)
        self.assertEqual(
            result["replies"]["by_intent"],
            {"price": 1},
        )


if __name__ == "__main__":
    unittest.main()