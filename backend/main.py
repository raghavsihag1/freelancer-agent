from typing import Optional

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from database import STAGES, get_connection, init_db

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