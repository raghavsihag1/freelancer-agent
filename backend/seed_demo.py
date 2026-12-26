"""Seed fictional demo data for screenshots and local testing.

Safety:
- Every business, website, and email address below is fictional.
- Demo leads are marked with source="demo_seed".
- Re-running this script replaces only previous demo_seed data.
- No approved messages are created, so n8n cannot send demo email.
"""

from datetime import datetime, timedelta, timezone

from database import get_connection, init_db


DEMO_SOURCE = "demo_seed"


def insert_lead(conn, **lead):
    cursor = conn.execute(
        """
        INSERT INTO leads (
            business_name, segment, city, website, email, phone,
            stage, audit_score, audit_notes, source
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            lead["business_name"],
            lead.get("segment"),
            lead.get("city"),
            lead.get("website"),
            lead.get("email"),
            lead.get("phone"),
            lead["stage"],
            lead.get("audit_score"),
            lead.get("audit_notes"),
            DEMO_SOURCE,
        ),
    )
    return cursor.lastrowid


def insert_message(
    conn,
    lead_id,
    *,
    kind,
    subject,
    body,
    status,
    sent_at=None,
    rejection_reason=None,
):
    conn.execute(
        """
        INSERT INTO messages (
            lead_id, kind, subject, body, status, sent_at, rejection_reason
        )
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            lead_id,
            kind,
            subject,
            body,
            status,
            sent_at,
            rejection_reason,
        ),
    )


def seed_demo_data():
    init_db()
    conn = get_connection()

    try:
        old_demo_ids = [
            row[0]
            for row in conn.execute(
                "SELECT id FROM leads WHERE source = ?",
                (DEMO_SOURCE,),
            )
        ]

        for lead_id in old_demo_ids:
            conn.execute("DELETE FROM replies WHERE lead_id = ?", (lead_id,))
            conn.execute("DELETE FROM messages WHERE lead_id = ?", (lead_id,))

        conn.execute(
            "DELETE FROM leads WHERE source = ?",
            (DEMO_SOURCE,),
        )

        clinic_id = insert_lead(
            conn,
            business_name="Demo Dental Clinic",
            segment="Dental clinic",
            city="Chandigarh",
            website="https://example.com/demo-dental-clinic",
            email="hello@demo-dental-clinic.example.com",
            stage="audited",
            audit_score=62,
            audit_notes=(
                "Missing meta description; no clear appointment call to action; "
                "mobile viewport present."
            ),
        )

        gym_id = insert_lead(
            conn,
            business_name="Demo Fitness Studio",
            segment="Gym",
            city="Mohali",
            website="https://example.com/demo-fitness-studio",
            email="team@demo-fitness-studio.example.com",
            stage="new",
        )

        salon_id = insert_lead(
            conn,
            business_name="Demo Hair Salon",
            segment="Salon",
            city="Panchkula",
            website="https://example.com/demo-hair-salon",
            email="bookings@demo-hair-salon.example.com",
            stage="contacted",
            audit_score=74,
            audit_notes=(
                "Homepage loads over HTTPS; booking information is difficult "
                "to find on mobile."
            ),
        )

        cafe_id = insert_lead(
            conn,
            business_name="Demo Cafe",
            segment="Cafe",
            city="Zirakpur",
            website="https://example.com/demo-cafe",
            email="hello@demo-cafe.example.com",
            stage="replied",
            audit_score=58,
            audit_notes=(
                "Missing page title details; no sitemap found; menu is not "
                "easy to discover."
            ),
        )

        insert_message(
            conn,
            clinic_id,
            kind="outreach",
            subject="A quick website improvement for Demo Dental Clinic",
            body=(
                "Hi team,\n\n"
                "I reviewed your website and noticed that the homepage is "
                "missing a meta description and does not have a clear "
                "appointment call to action.\n\n"
                "I can help improve the website and local search visibility "
                "so patients can find and contact the clinic more easily.\n\n"
                "Would you like me to share the main improvements I found?\n\n"
                "Best,\nRaghav"
            ),
            status="pending_approval",
        )

        insert_message(
            conn,
            gym_id,
            kind="outreach",
            subject="Website idea for Demo Fitness Studio",
            body=(
                "Hi team, I had a few ideas for improving your website and "
                "making trial bookings easier to find."
            ),
            status="rejected",
            rejection_reason="Too generic; mention a specific website issue.",
        )

        sent_at = (
            datetime.now(timezone.utc) - timedelta(days=2)
        ).strftime("%Y-%m-%d %H:%M:%S")

        insert_message(
            conn,
            salon_id,
            kind="outreach",
            subject="Making bookings easier to find",
            body=(
                "Hi team,\n\n"
                "I noticed that booking information is difficult to find on "
                "the mobile version of your website. I can help make the "
                "booking journey clearer.\n\n"
                "Best,\nRaghav"
            ),
            status="sent",
            sent_at=sent_at,
        )

        insert_message(
            conn,
            cafe_id,
            kind="outreach",
            subject="A few website improvements for Demo Cafe",
            body=(
                "Hi team,\n\n"
                "I found a few website issues that may make the cafe harder "
                "to discover in local search.\n\n"
                "Best,\nRaghav"
            ),
            status="sent",
            sent_at=sent_at,
        )

        conn.execute(
            """
            INSERT INTO replies (lead_id, body, intent)
            VALUES (?, ?, ?)
            """,
            (
                cafe_id,
                "Thanks for reaching out. How much would this cost?",
                "price",
            ),
        )

        insert_message(
            conn,
            cafe_id,
            kind="reply",
            subject="Re: A few website improvements for Demo Cafe",
            body=(
                "Thanks for replying. The cost depends on the current website "
                "and the improvements needed. I can first share a short audit "
                "and a clear quote before you decide."
            ),
            status="pending_approval",
        )

        conn.commit()
        print("Seeded 4 fictional demo leads.")
        print("Created 2 pending drafts, 1 reply, and no approved messages.")
    finally:
        conn.close()


if __name__ == "__main__":
    seed_demo_data()