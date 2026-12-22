from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from drafts import generate_outreach

from database import STAGES, get_connection, init_db

import json

from audit import audit_website

app = FastAPI(title="Freelancer Agent API")
init_db()


class LeadCreate(BaseModel):
    business_name: str
    segment: Optional[str] = None
    city: Optional[str] = None
    website: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    source: Optional[str] = None


@app.get("/health")
def health():
    return {"status": "ok", "service": "freelancer-agent"}


@app.post("/leads")
def create_lead(lead: LeadCreate):
    conn = get_connection()
    cursor = conn.execute(
        """
        INSERT INTO leads (business_name, segment, city, website, email, phone, source)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (lead.business_name, lead.segment, lead.city, lead.website,
         lead.email, lead.phone, lead.source),
    )
    conn.commit()
    lead_id = cursor.lastrowid
    conn.close()
    return {"id": lead_id, "stage": "new"}


@app.get("/leads")
def list_leads(stage: Optional[str] = None):
    conn = get_connection()
    if stage is not None:
        if stage not in STAGES:
            conn.close()
            raise HTTPException(status_code=400, detail=f"Unknown stage: {stage}")
        rows = conn.execute(
            "SELECT * FROM leads WHERE stage = ? ORDER BY id DESC", (stage,)
        ).fetchall()
    else:
        rows = conn.execute("SELECT * FROM leads ORDER BY id DESC").fetchall()
    conn.close()
    return [dict(row) for row in rows]

@app.post("/leads/{lead_id}/audit")
def audit_lead(lead_id: int):
    conn = get_connection()
    lead = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    if lead is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Lead not found")

    result = audit_website(lead["website"])

    conn.execute(
        """
        UPDATE leads
        SET audit_score = ?, audit_notes = ?, stage = 'audited',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (result["score"], json.dumps(result["findings"]), lead_id),
    )
    conn.commit()
    conn.close()
    return {"lead_id": lead_id, "score": result["score"],
            "findings": result["findings"]}


@app.post("/leads/{lead_id}/draft")
def create_draft(lead_id: int):
    conn = get_connection()
    lead = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    if lead is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Lead not found")
    if not lead["audit_notes"]:
        conn.close()
        raise HTTPException(status_code=400,
                            detail="Lead has not been audited yet. Run audit first.")

    findings = json.loads(lead["audit_notes"])
    subject, body = generate_outreach(dict(lead), findings)

    cursor = conn.execute(
        "INSERT INTO messages (lead_id, kind, subject, body) VALUES (?, 'outreach', ?, ?)",
        (lead_id, subject, body),
    )
    conn.commit()
    message_id = cursor.lastrowid
    conn.close()
    return {"message_id": message_id, "status": "pending_approval",
            "subject": subject, "body": body}


@app.get("/messages")
def list_messages(status: str = "pending_approval"):
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT messages.*, leads.business_name
        FROM messages JOIN leads ON leads.id = messages.lead_id
        WHERE messages.status = ?
        ORDER BY messages.id DESC
        """,
        (status,),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


@app.post("/messages/{message_id}/approve")
def approve_message(message_id: int):
    return _set_message_status(message_id, "approved")


@app.post("/messages/{message_id}/reject")
def reject_message(message_id: int):
    return _set_message_status(message_id, "rejected")


def _set_message_status(message_id, new_status):
    conn = get_connection()
    message = conn.execute(
        "SELECT * FROM messages WHERE id = ?", (message_id,)
    ).fetchone()
    if message is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Message not found")
    if message["status"] != "pending_approval":
        conn.close()
        raise HTTPException(
            status_code=400,
            detail=f"Message is already {message['status']}, cannot change.",
        )
    conn.execute(
        "UPDATE messages SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (new_status, message_id),
    )
    conn.commit()
    conn.close()
    return {"message_id": message_id, "status": new_status}