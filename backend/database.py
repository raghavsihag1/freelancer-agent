import sqlite3
from pathlib import Path

DB_PATH = Path(__file__).parent / "freelancer_agent.db"

STAGES = [
    "new", "audited", "contacted", "replied", "call_booked",
    "proposal_sent", "paid", "delivered", "lost", "opted_out",
]


def get_connection():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    conn = get_connection()
    conn.execute("""
        CREATE TABLE IF NOT EXISTS leads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            business_name TEXT NOT NULL,
            segment TEXT,
            city TEXT,
            website TEXT,
            email TEXT,
            phone TEXT,
            stage TEXT NOT NULL DEFAULT 'new',
            audit_score INTEGER,
            audit_notes TEXT,
            source TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
            sent_at TEXT,
            rejection_reason TEXT
        )
    """)
    conn.commit()

    
    conn.execute("""
    CREATE TABLE IF NOT EXISTS messages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lead_id INTEGER NOT NULL REFERENCES leads(id),
        kind TEXT NOT NULL DEFAULT 'outreach',
        subject TEXT,
        body TEXT NOT NULL,
        status TEXT NOT NULL DEFAULT 'pending_approval',
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
""")

    conn.execute(
    """
    CREATE TABLE IF NOT EXISTS replies (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        lead_id INTEGER NOT NULL REFERENCES leads(id),
        body TEXT NOT NULL,
        intent TEXT NOT NULL,
        created_at TEXT DEFAULT CURRENT_TIMESTAMP
    )
    """
)
    conn.execute(
    """
    CREATE TABLE IF NOT EXISTS discovered_leads (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        business_name TEXT NOT NULL,
        segment TEXT,
        city TEXT,
        website TEXT,
        email TEXT,
        phone TEXT,
        source TEXT,
        source_url TEXT,
        status TEXT NOT NULL DEFAULT 'pending_review'
            CHECK (status IN ('pending_review', 'approved', 'rejected', 'imported')),
        score INTEGER,
        notes TEXT,
        imported_lead_id INTEGER REFERENCES leads(id),
        created_at TEXT DEFAULT CURRENT_TIMESTAMP,
        updated_at TEXT DEFAULT CURRENT_TIMESTAMP,
        reviewed_at TEXT
    )
    """
)

    lead_columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(leads)").fetchall()
    ]
    if "archived_at" not in lead_columns:
        conn.execute("ALTER TABLE leads ADD COLUMN archived_at TEXT")

    message_columns = [
        row[1]
        for row in conn.execute("PRAGMA table_info(messages)").fetchall()
    ]
    if "sent_at" not in message_columns:
        conn.execute("ALTER TABLE messages ADD COLUMN sent_at TEXT")
    if "rejection_reason" not in message_columns:
        conn.execute(
        "ALTER TABLE messages ADD COLUMN rejection_reason TEXT"
    )   

    conn.commit()

    conn.close()