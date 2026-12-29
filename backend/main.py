from typing import Optional

import csv
import io
from fastapi import File, UploadFile
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

from drafts import generate_followup, generate_outreach

from database import STAGES, get_connection, init_db

import json

from audit import audit_website, safe_fetch
from discovery import (
    extract_contacts,
    find_duplicate,
    score_discovered_lead,
)
from replies import classify_reply, draft_reply_response

import re
import os
def daily_send_limit() -> int:
    try:
        return max(0, int(os.getenv("DAILY_SEND_LIMIT", "20")))
    except ValueError:
        return 20


def sent_today_count(conn) -> int:
    row = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM messages
        WHERE status = 'sent'
          AND date(
                COALESCE(sent_at, updated_at),
                '+5 hours',
                '+30 minutes'
              ) = date('now', '+5 hours', '+30 minutes')
        """
    ).fetchone()
    return row["count"]

app = FastAPI(title="Freelancer Agent API")

import secrets
import time
from collections import defaultdict, deque

from fastapi import Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

request_times = defaultdict(deque)


def rate_limit_per_minute() -> int:
    try:
        return max(
            0,
            int(os.getenv("RATE_LIMIT_PER_MINUTE", "120")),
        )
    except ValueError:
        return 120


@app.middleware("http")
async def rate_limit_requests(request: Request, call_next):
    limit = rate_limit_per_minute()

    if (
        limit == 0
        or request.method == "OPTIONS"
        or request.url.path == "/health"
    ):
        return await call_next(request)

    client_ip = request.client.host if request.client else "unknown"
    now = time.monotonic()
    window_start = now - 60
    times = request_times[client_ip]

    while times and times[0] <= window_start:
        times.popleft()

    if len(times) >= limit:
        retry_after = max(1, int(times[0] + 60 - now))
        return JSONResponse(
            status_code=429,
            content={"detail": "Too many requests"},
            headers={"Retry-After": str(retry_after)},
        )

    times.append(now)
    return await call_next(request)


@app.middleware("http")
async def require_api_key(request: Request, call_next):
    configured_key = os.getenv("FREELANCER_API_KEY", "").strip()

    # Local development remains usable until a key is configured.
    # Deployment must set FREELANCER_API_KEY.
    if (
        not configured_key
        or request.method == "OPTIONS"
        or request.url.path == "/health"
    ):
        return await call_next(request)

    supplied_key = request.headers.get("x-api-key", "")
    if not secrets.compare_digest(supplied_key, configured_key):
        return JSONResponse(
            status_code=401,
            content={"detail": "Invalid or missing API key"},
        )

    return await call_next(request)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],
    allow_methods=["*"],
    allow_headers=["*"],
)

init_db()


class LeadCreate(BaseModel):
    business_name: str
    segment: Optional[str] = None
    city: Optional[str] = None
    website: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    source: Optional[str] = None

class RejectMessage(BaseModel):
    reason: Optional[str] = None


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
def list_leads(stage: Optional[str] = None, include_archived: bool = False):
    if stage is not None and stage not in STAGES:
        raise HTTPException(status_code=400, detail=f"Unknown stage: {stage}")

    conditions = []
    params = []

    if not include_archived:
        conditions.append("archived_at IS NULL")
    if stage is not None:
        conditions.append("stage = ?")
        params.append(stage)

    where = f"WHERE {' AND '.join(conditions)}" if conditions else ""

    conn = get_connection()
    rows = conn.execute(
        f"SELECT * FROM leads {where} ORDER BY id DESC", params
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]

@app.post("/leads/{lead_id}/archive")
def archive_lead(lead_id: int):
    conn = get_connection()
    lead = conn.execute(
        "SELECT * FROM leads WHERE id = ?", (lead_id,)
    ).fetchone()

    if lead is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Lead not found")

    if lead["archived_at"] is not None:
        conn.close()
        return {
            "lead_id": lead_id,
            "archived": True,
            "already_archived": True,
            "cancelled_messages": 0,
        }

    cursor = conn.execute(
        """
        UPDATE messages
        SET status = 'cancelled', updated_at = CURRENT_TIMESTAMP
        WHERE lead_id = ?
          AND status IN ('pending_approval', 'approved')
        """,
        (lead_id,),
    )
    cancelled_messages = cursor.rowcount

    conn.execute(
        """
        UPDATE leads
        SET archived_at = CURRENT_TIMESTAMP,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (lead_id,),
    )
    conn.commit()
    conn.close()

    return {
        "lead_id": lead_id,
        "archived": True,
        "already_archived": False,
        "cancelled_messages": cancelled_messages,
    }


@app.post("/leads/{lead_id}/restore")
def restore_lead(lead_id: int):
    conn = get_connection()
    lead = conn.execute(
        "SELECT * FROM leads WHERE id = ?", (lead_id,)
    ).fetchone()

    if lead is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Lead not found")

    if lead["archived_at"] is None:
        conn.close()
        return {"lead_id": lead_id, "archived": False, "already_active": True}

    conn.execute(
        """
        UPDATE leads
        SET archived_at = NULL,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (lead_id,),
    )
    conn.commit()
    conn.close()

    return {"lead_id": lead_id, "archived": False, "already_active": False}

@app.post("/leads/{lead_id}/audit")
def audit_lead(lead_id: int):
    conn = get_connection()
    lead = conn.execute("SELECT * FROM leads WHERE id = ?", (lead_id,)).fetchone()
    if lead is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Lead not found")

    if lead["archived_at"] is not None:
        conn.close()
        raise HTTPException(
        status_code=400,
        detail="Lead is archived. Restore it before auditing.",
    )
    
    result = audit_website(lead["website"])

    keep_stage = lead["stage"] in ("opted_out", "lost", "contacted", "replied")
    new_stage = lead["stage"] if keep_stage else "audited"
    conn.execute(
    "UPDATE leads SET audit_score = ?, audit_notes = ?, stage = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
    (result["score"], json.dumps(result["findings"]), new_stage, lead_id),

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

    if lead["archived_at"] is not None:
        conn.close()
        raise HTTPException(
        status_code=400,
        detail="Lead is archived. Restore it before drafting outreach.",
    )
    
    if lead["stage"] in ("opted_out", "lost"):
        conn.close()
        raise HTTPException(
        status_code=400,
        detail=f"Lead is {lead['stage']}. No further outreach allowed.",
    )

    if (lead["source"] or "").startswith("clinic-demo"):
        subject = "Thank you for your enquiry"
        body = (
            f"Hi {lead['business_name']}, thank you for your enquiry about "
            f"{lead['segment'] or 'your consultation'}. "
            "Our clinic team will confirm your preferred time shortly. "
            "Reply here if you have any question."
        )
        cursor = conn.execute(
            "INSERT INTO messages (lead_id, kind, subject, body) VALUES (?, 'clinic_ack', ?, ?)",
            (lead_id, subject, body),
        )
        conn.commit()
        message_id = cursor.lastrowid
        conn.close()
        return {"message_id": message_id, "status": "pending_approval", "subject": subject, "body": body}

    if (lead["source"] or "").startswith("coaching-demo"):
        subject = "Thank you for your admission enquiry"
        body = (
            f"Hi {lead['business_name']}, thank you for your enquiry about "
            f"{lead['segment'] or 'our course'}. "
            "Our counsellor will confirm your demo class and batch timing shortly. "
            "Reply here if you have any question."
        )
        cursor = conn.execute(
            "INSERT INTO messages (lead_id, kind, subject, body) VALUES (?, 'coaching_ack', ?, ?)",
            (lead_id, subject, body),
        )
        conn.commit()
        message_id = cursor.lastrowid
        conn.close()
        return {"message_id": message_id, "status": "pending_approval", "subject": subject, "body": body}
        
    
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
        SELECT messages.*, leads.business_name, leads.email AS lead_email, leads.phone AS lead_phone
        FROM messages JOIN leads ON leads.id = messages.lead_id
        WHERE messages.status = ?
        ORDER BY messages.id DESC
        """,
        (status,),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]

@app.get("/messages/send-cap-status")
def send_cap_status():
    conn = get_connection()
    limit = daily_send_limit()
    sent_today = sent_today_count(conn)
    approved_waiting = conn.execute(
        """
        SELECT COUNT(*) AS count
        FROM messages
        JOIN leads ON leads.id = messages.lead_id
        WHERE messages.status = 'approved'
          AND leads.archived_at IS NULL
          AND leads.stage NOT IN ('opted_out', 'lost')
          AND leads.email IS NOT NULL
          AND TRIM(leads.email) != ''
        """
    ).fetchone()["count"]
    conn.close()

    return {
        "daily_send_limit": limit,
        "sent_today": sent_today,
        "remaining_today": max(limit - sent_today, 0),
        "approved_waiting": approved_waiting,
        "timezone": "Asia/Kolkata",
    }


@app.get("/messages/ready-to-send")
def ready_to_send():
    conn = get_connection()
    remaining = max(daily_send_limit() - sent_today_count(conn), 0)

    if remaining == 0:
        conn.close()
        return []

    rows = conn.execute(
        """
        SELECT messages.*, leads.business_name, leads.email AS lead_email, leads.phone AS lead_phone
        FROM messages
        JOIN leads ON leads.id = messages.lead_id
        WHERE messages.status = 'approved'
          AND leads.archived_at IS NULL
          AND leads.stage NOT IN ('opted_out', 'lost')
          AND leads.email IS NOT NULL
          AND TRIM(leads.email) != ''
        ORDER BY messages.updated_at ASC, messages.id ASC
        LIMIT ?
        """,
        (remaining,),
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]

@app.post("/messages/{message_id}/approve")
def approve_message(message_id: int):
    return _set_message_status(message_id, "approved")


@app.post("/messages/{message_id}/reject")
def reject_message(
    message_id: int,
    payload: Optional[RejectMessage] = None,
):
    reason = payload.reason.strip() if payload and payload.reason else None

    if reason and len(reason) > 500:
        raise HTTPException(
            status_code=400,
            detail="Rejection reason must be 500 characters or fewer.",
        )

    return _set_message_status(
        message_id,
        "rejected",
        rejection_reason=reason,
    )


def _set_message_status(message_id, new_status, rejection_reason=None):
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
    if new_status == "approved":
        lead = conn.execute(
            "SELECT stage, archived_at FROM leads WHERE id = ?",
            (message["lead_id"],),
        ).fetchone()

        if lead and lead["archived_at"] is not None:
            conn.close()
            raise HTTPException(
            status_code=400,
            detail="Lead is archived. Cannot approve outreach.",
    )
        if lead and lead["stage"] in ("opted_out", "lost"):
            conn.close()
            raise HTTPException(
                status_code=400,
                detail=f"Lead is {lead['stage']}. Cannot approve outreach.",
            )
    conn.execute(
        """
        UPDATE messages
        SET status = ?,
            rejection_reason = CASE
                WHEN ? = 'rejected' THEN ?
                ELSE rejection_reason
            END,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
    (new_status, new_status, rejection_reason, message_id),
    )
    conn.commit()
    conn.close()
    return {
        "message_id": message_id,
        "status": new_status,
        "rejection_reason": rejection_reason,
    }

@app.post("/leads/import")
async def import_leads(file: UploadFile = File(...)):
    if not file.filename.endswith(".csv"):
        raise HTTPException(status_code=400, detail="Only .csv files are accepted.")

    content = (await file.read()).decode("utf-8-sig")
    reader = csv.DictReader(io.StringIO(content))

    if reader.fieldnames is None or "business_name" not in reader.fieldnames:
        raise HTTPException(
            status_code=400,
            detail="CSV must have a header row including business_name.",
        )

    conn = get_connection()
    imported, skipped, errors = 0, 0, []

    for line_number, row in enumerate(reader, start=2):
        name = (row.get("business_name") or "").strip()
        if not name:
            errors.append(f"Line {line_number}: missing business_name")
            continue

        email = (row.get("email") or "").strip() or None
        website = (row.get("website") or "").strip() or None

        duplicate = None
        if email:
            duplicate = conn.execute(
                "SELECT id FROM leads WHERE email = ?", (email,)
            ).fetchone()
        if duplicate is None and website:
            duplicate = conn.execute(
                "SELECT id FROM leads WHERE website = ?", (website,)
            ).fetchone()
        if duplicate is not None:
            skipped += 1
            continue



        conn.execute(
            """
            INSERT INTO leads (business_name, segment, city, website, email, phone, source)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (
                name,
                (row.get("segment") or "").strip() or None,
                (row.get("city") or "").strip() or None,
                website,
                email,
                (row.get("phone") or "").strip() or None,
                (row.get("source") or "").strip() or "csv-import",
            ),
        )
        imported += 1

    conn.commit()
    conn.close()
    return {"imported": imported, "skipped_duplicates": skipped, "errors": errors}


@app.post("/followups/generate")
def generate_followups():
    conn = get_connection()
    leads = conn.execute(
        "SELECT * FROM leads WHERE stage = 'contacted' AND archived_at IS NULL"
    ).fetchall()

    created = []
    for lead in leads:
        sent = conn.execute(
            """
            SELECT * FROM messages
            WHERE lead_id = ? AND status = 'sent'
            ORDER BY id DESC
            """,
            (lead["id"],),
        ).fetchall()
        if not sent:
            continue

        kinds_sent = [m["kind"] for m in sent]
        last_sent_at = sent[0]["updated_at"]

        age_days = conn.execute(
            "SELECT julianday('now') - julianday(?)", (last_sent_at,)
        ).fetchone()[0]

        if "followup_2" in kinds_sent:
            continue
        if "followup_1" in kinds_sent and age_days >= 4:
            attempt, kind = 2, "followup_2"
        elif "followup_1" not in kinds_sent and age_days >= 3:
            attempt, kind = 1, "followup_1"
        else:
            continue

        existing = conn.execute(
            """
            SELECT id FROM messages
            WHERE lead_id = ? AND kind = ?
              AND status IN ('pending_approval', 'approved')
            """,
            (lead["id"], kind),
        ).fetchone()
        if existing:
            continue

        subject, body = generate_followup(dict(lead), attempt)
        cursor = conn.execute(
            "INSERT INTO messages (lead_id, kind, subject, body) VALUES (?, ?, ?, ?)",
            (lead["id"], kind, subject, body),
        )
        created.append({"lead_id": lead["id"], "kind": kind,
                        "message_id": cursor.lastrowid})

    conn.commit()
    conn.close()
    return {"followups_created": len(created), "details": created}

@app.post("/messages/{message_id}/mark-sent")
def mark_sent(message_id: int):
    conn = get_connection()
    message = conn.execute(
        "SELECT * FROM messages WHERE id = ?", (message_id,)
    ).fetchone()
    if message is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Message not found")
    if message["status"] != "approved":
        conn.close()
        raise HTTPException(
            status_code=400,
            detail=f"Only approved messages can be sent. This one is {message['status']}.",
        )
    conn.execute(
         """
        UPDATE messages
        SET status = 'sent',
            sent_at = CURRENT_TIMESTAMP,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
    (message_id,),
    )
    conn.execute(
        """
        UPDATE leads
        SET stage = 'contacted',
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        AND archived_at IS NULL
        AND stage NOT IN ('opted_out', 'lost')
        """,
    (message["lead_id"],),
    )
    lead = conn.execute(
        "SELECT stage FROM leads WHERE id = ?",
        (message["lead_id"],),
    ).fetchone()
    conn.commit()
    conn.close()
    return {
        "message_id": message_id,
        "status": "sent",
        "lead_stage": lead["stage"] if lead else None,
    }

class MessageEdit(BaseModel):
    subject: str
    body: str


@app.patch("/messages/{message_id}")
def edit_message(message_id: int, edit: MessageEdit):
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
            detail="Only drafts pending approval can be edited.",
        )
    conn.execute(
        "UPDATE messages SET subject = ?, body = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (edit.subject, edit.body, message_id),
    )
    conn.commit()
    conn.close()
    return {"message_id": message_id, "status": "pending_approval"}


@app.post("/messages/{message_id}/cancel-approval")
def cancel_approval(message_id: int):
    conn = get_connection()
    message = conn.execute(
        "SELECT * FROM messages WHERE id = ?", (message_id,)
    ).fetchone()
    if message is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Message not found")
    if message["status"] != "approved":
        conn.close()
        raise HTTPException(
            status_code=400,
            detail=f"Only approved messages can be cancelled. This one is {message['status']}.",
        )
    conn.execute(
        "UPDATE messages SET status = 'pending_approval', updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (message_id,),
    )
    conn.commit()
    conn.close()
    return {"message_id": message_id, "status": "pending_approval"}




class ReplyCreate(BaseModel):
    body: str


@app.post("/leads/{lead_id}/reply")
def record_reply(lead_id: int, reply: ReplyCreate):
    conn = get_connection()
    lead = conn.execute(
        "SELECT * FROM leads WHERE id = ?", (lead_id,)
    ).fetchone()
    if lead is None:
        conn.close()
        raise HTTPException(status_code=404, detail="Lead not found")

    intent = classify_reply(reply.body)
    conn.execute(
        "INSERT INTO replies (lead_id, body, intent) VALUES (?, ?, ?)",
        (lead_id, reply.body, intent),
    )

    stage = {
        "opt_out": "opted_out",
        "not_interested": "lost",
    }.get(intent, "replied")
    conn.execute(
        "UPDATE leads SET stage = ?, updated_at = CURRENT_TIMESTAMP WHERE id = ?",
        (stage, lead_id),
    )

    draft_id = None
    if intent not in ("opt_out", "not_interested"):
        subject, body = draft_reply_response(dict(lead), intent)
        cursor = conn.execute(
            "INSERT INTO messages (lead_id, kind, subject, body) VALUES (?, 'reply_response', ?, ?)",
            (lead_id, subject, body),
        )
        draft_id = cursor.lastrowid

    conn.commit()
    conn.close()
    return {"lead_id": lead_id, "intent": intent, "stage": stage,
            "draft_message_id": draft_id}


@app.get("/replies")
def list_replies():
    conn = get_connection()
    rows = conn.execute(
        """
        SELECT replies.*, leads.business_name
        FROM replies
        JOIN leads ON leads.id = replies.lead_id
        WHERE leads.archived_at IS NULL
        ORDER BY replies.id DESC
        """
    ).fetchall()
    conn.close()
    return [dict(row) for row in rows]


class InboundReply(BaseModel):
    email: str
    body: str




@app.post("/replies/inbound")
def inbound_reply(reply: InboundReply):
    match = re.search(r"[\w.+-]+@[\w-]+\.[\w.]+", reply.email)
    email = match.group(0).lower() if match else reply.email.lower()
    conn = get_connection()
    lead = conn.execute(
        "SELECT * FROM leads WHERE lower(email) = ?", (email,)
    ).fetchone()
    if lead is None:
        conn.close()
        return {"matched": False, "email": email}
    conn.close()
    result = record_reply(lead["id"], ReplyCreate(body=reply.body))
    return {"matched": True, **result}



@app.get("/metrics")
def metrics():
    conn = get_connection()

    def grouped_counts(query):
        return {
            row[0]: row[1]
            for row in conn.execute(query).fetchall()
        }

    active_leads = conn.execute(
        "SELECT COUNT(*) FROM leads WHERE archived_at IS NULL"
    ).fetchone()[0]

    archived_leads = conn.execute(
        "SELECT COUNT(*) FROM leads WHERE archived_at IS NOT NULL"
    ).fetchone()[0]

    leads_by_stage = grouped_counts(
        """
        SELECT stage, COUNT(*)
        FROM leads
        WHERE archived_at IS NULL
        GROUP BY stage
        ORDER BY stage
        """
    )

    messages_by_status = grouped_counts(
        """
        SELECT status, COUNT(*)
        FROM messages
        GROUP BY status
        ORDER BY status
        """
    )

    replies_by_intent = grouped_counts(
        """
        SELECT replies.intent, COUNT(*)
        FROM replies
        JOIN leads ON leads.id = replies.lead_id
        WHERE leads.archived_at IS NULL
        GROUP BY replies.intent
        ORDER BY replies.intent
        """
    )

    audit_row = conn.execute(
        """
        SELECT COUNT(audit_score), AVG(audit_score)
        FROM leads
        WHERE archived_at IS NULL
        """
    ).fetchone()

    limit = daily_send_limit()
    sent_today = sent_today_count(conn)

    conn.close()

    return {
        "leads": {
            "active": active_leads,
            "archived": archived_leads,
            "by_stage": leads_by_stage,
        },
        "messages": {
            "by_status": messages_by_status,
        },
        "replies": {
            "total": sum(replies_by_intent.values()),
            "by_intent": replies_by_intent,
        },
        "audits": {
            "completed": audit_row[0],
            "average_score": (
                round(audit_row[1], 1)
                if audit_row[1] is not None
                else None
            ),
        },
        "send_cap": {
            "daily_limit": limit,
            "sent_today": sent_today,
            "remaining_today": max(limit - sent_today, 0),
            "timezone": "Asia/Kolkata",
        },
    }



class DiscoveryWebsiteCreate(BaseModel):
    business_name: str
    website: str
    segment: Optional[str] = None
    city: Optional[str] = None
    source: Optional[str] = "website"


@app.post("/discovery/from-website")
def discover_from_website(payload: DiscoveryWebsiteCreate):
    business_name = payload.business_name.strip()
    website = payload.website.strip()

    if not business_name or not website:
        raise HTTPException(
            status_code=400,
            detail="business_name and website are required",
        )

    if "://" not in website:
        website = "https://" + website

    try:
        response = safe_fetch("GET", website, timeout=10)
    except Exception as error:
        raise HTTPException(
            status_code=400,
            detail=f"Could not fetch website: {error}",
        )

    if response.status_code >= 400:
        raise HTTPException(
            status_code=400,
            detail=f"Website returned HTTP {response.status_code}",
        )

    final_url = str(response.url)
    contacts = extract_contacts(response.text, final_url)

    if not contacts["emails"] and not contacts["phones"]:
        for contact_link in contacts["contact_links"][:2]:
            try:
                contact_response = safe_fetch(
                    "GET",
                    contact_link,
                    timeout=10,
                )
            except Exception:
                continue

            if contact_response.status_code >= 400:
                continue

            more_contacts = extract_contacts(
                contact_response.text,
                str(contact_response.url),
            )
            contacts["emails"] = sorted(
                set(contacts["emails"]) | set(more_contacts["emails"])
            )
            contacts["phones"] = sorted(
                set(contacts["phones"]) | set(more_contacts["phones"])
            )

            if contacts["emails"] or contacts["phones"]:
                break

    candidate = {
        "business_name": business_name,
        "segment": payload.segment,
        "city": payload.city,
        "website": final_url,
        "email": contacts["emails"][0] if contacts["emails"] else None,
        "phone": contacts["phones"][0] if contacts["phones"] else None,
    }

    try:
        audit_result = audit_website(final_url)
        audit_score = audit_result.get("score")
    except Exception:
        audit_score = None

    scoring = score_discovered_lead(candidate, audit_score=audit_score)

    conn = get_connection()
    duplicate = find_duplicate(conn, candidate)

    if duplicate:
        conn.close()
        return {
            "created": False,
            "duplicate": duplicate,
            "contacts": contacts,
        }

    cursor = conn.execute(
    """
    INSERT INTO discovered_leads (
        business_name, segment, city, website, email, phone,
        source, source_url, status, score, notes
    )
    VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'pending_review', ?, ?)
    """,
    (
        candidate["business_name"],
        candidate["segment"],
        candidate["city"],
        candidate["website"],
        candidate["email"],
        candidate["phone"],
        payload.source or "website",
        final_url,
        scoring["score"],
        json.dumps(
            {
                "contacts": contacts,
                "scoring": scoring,
            }
        ),
    ),
)
    conn.commit()
    discovered_id = cursor.lastrowid
    conn.close()

    return {
    "created": True,
    "discovered_lead_id": discovered_id,
    "status": "pending_review",
    "candidate": candidate,
    "contacts": contacts,
    "scoring": scoring,
}



@app.get("/discovery")
def list_discovered_leads(status: str = "pending_review"):
    allowed_statuses = {
        "pending_review",
        "approved",
        "rejected",
        "imported",
    }
    if status not in allowed_statuses:
        raise HTTPException(
            status_code=400,
            detail="Invalid discovery status",
        )

    conn = get_connection()
    rows = conn.execute(
        """
        SELECT *
        FROM discovered_leads
        WHERE status = ?
        ORDER BY COALESCE(score, 0) DESC, created_at ASC, id ASC
        """,
        (status,),
    ).fetchall()
    conn.close()

    return [dict(row) for row in rows]


def _review_discovered_lead(discovered_lead_id, new_status):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM discovered_leads WHERE id = ?",
        (discovered_lead_id,),
    ).fetchone()

    if row is None:
        conn.close()
        raise HTTPException(
            status_code=404,
            detail="Discovered lead not found",
        )

    if row["status"] != "pending_review":
        conn.close()
        raise HTTPException(
            status_code=400,
            detail=f"Discovered lead is already {row['status']}",
        )

    conn.execute(
        """
        UPDATE discovered_leads
        SET status = ?,
            reviewed_at = CURRENT_TIMESTAMP,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (new_status, discovered_lead_id),
    )
    conn.commit()

    updated = conn.execute(
        "SELECT * FROM discovered_leads WHERE id = ?",
        (discovered_lead_id,),
    ).fetchone()
    conn.close()

    return dict(updated)


@app.post("/discovery/{discovered_lead_id}/approve")
def approve_discovered_lead(discovered_lead_id: int):
    return _review_discovered_lead(
        discovered_lead_id,
        "approved",
    )


@app.post("/discovery/{discovered_lead_id}/reject")
def reject_discovered_lead(discovered_lead_id: int):
    return _review_discovered_lead(
        discovered_lead_id,
        "rejected",
    )



@app.post("/discovery/{discovered_lead_id}/import")
def import_discovered_lead(discovered_lead_id: int):
    conn = get_connection()
    row = conn.execute(
        "SELECT * FROM discovered_leads WHERE id = ?",
        (discovered_lead_id,),
    ).fetchone()

    if row is None:
        conn.close()
        raise HTTPException(
            status_code=404,
            detail="Discovered lead not found",
        )

    if row["status"] != "approved":
        conn.close()
        raise HTTPException(
            status_code=400,
            detail=(
                "Only approved discoveries can be imported; "
                f"this one is {row['status']}"
            ),
        )

    candidate = {
        "business_name": row["business_name"],
        "segment": row["segment"],
        "city": row["city"],
        "website": row["website"],
        "email": row["email"],
        "phone": row["phone"],
    }

    duplicate = find_duplicate(
        conn,
        candidate,
        exclude_discovered_id=discovered_lead_id,
    )
    if duplicate:
        conn.close()
        return {
            "imported": False,
            "duplicate": duplicate,
        }

    cursor = conn.execute(
        """
        INSERT INTO leads (
            business_name, segment, city, website, email, phone,
            stage, source
        )
        VALUES (?, ?, ?, ?, ?, ?, 'new', 'discovery')
        """,
        (
            candidate["business_name"],
            candidate["segment"],
            candidate["city"],
            candidate["website"],
            candidate["email"],
            candidate["phone"],
        ),
    )
    lead_id = cursor.lastrowid

    conn.execute(
        """
        UPDATE discovered_leads
        SET status = 'imported',
            imported_lead_id = ?,
            updated_at = CURRENT_TIMESTAMP
        WHERE id = ?
        """,
        (lead_id, discovered_lead_id),
    )
    conn.commit()
    conn.close()

    return {
        "imported": True,
        "lead_id": lead_id,
        "discovered_lead_id": discovered_lead_id,
        "stage": "new",
    }