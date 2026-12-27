"""Extract public contact details from business website HTML."""

import html as html_lib
import re
from urllib.parse import urljoin, urlparse


EMAIL_PATTERN = re.compile(
    r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"
)
PHONE_PATTERN = re.compile(
    r"(?<!\d)(?:\+91[\s-]?)?[6-9]\d{4}[\s-]?\d{5}(?!\d)"
)
HREF_PATTERN = re.compile(
    r"""href\s*=\s*["']([^"']+)["']""",
    re.IGNORECASE,
)

IGNORED_EMAIL_PARTS = (
    "example.com",
    "example.org",
    "example.net",
    "your-email",
    "youremail",
    "name@",
    "email@",
)


def _clean_email(value):
    return value.strip().strip(".,;:()[]{}<>\"'").lower()


def _clean_phone(value):
    digits = re.sub(r"\D", "", value)
    if len(digits) == 12 and digits.startswith("91"):
        digits = digits[2:]
    return digits


def extract_contacts(page_html, base_url):
    """Return sorted public emails, Indian mobile numbers, and contact links."""
    text = html_lib.unescape(page_html or "")

    emails = {
        _clean_email(match)
        for match in EMAIL_PATTERN.findall(text)
    }
    emails = {
        email
        for email in emails
        if not any(part in email for part in IGNORED_EMAIL_PARTS)
    }

    phones = {
        _clean_phone(match)
        for match in PHONE_PATTERN.findall(text)
    }
    phones = {phone for phone in phones if len(phone) == 10}

    contact_links = set()
    base_host = urlparse(base_url).netloc.lower()

    for href in HREF_PATTERN.findall(text):
        href = html_lib.unescape(href).strip()
        lowered = href.lower()

        if lowered.startswith(("mailto:", "tel:", "javascript:", "#")):
            continue
        if "contact" not in lowered:
            continue

        absolute_url = urljoin(base_url, href)
        parsed = urlparse(absolute_url)

        if parsed.scheme not in ("http", "https"):
            continue
        if parsed.netloc.lower() != base_host:
            continue

        contact_links.add(absolute_url.split("#", 1)[0])

    return {
        "emails": sorted(emails),
        "phones": sorted(phones),
        "contact_links": sorted(contact_links),
    }



def normalize_email(value):
    return _clean_email(value) if value else ""


def normalize_phone(value):
    return _clean_phone(value) if value else ""


def normalize_website(value):
    if not value:
        return ""

    website = value.strip().lower()
    if "://" not in website:
        website = "https://" + website

    parsed = urlparse(website)
    host = parsed.netloc.removeprefix("www.")
    path = parsed.path.rstrip("/")
    return host + path


def normalize_business_name(value):
    if not value:
        return ""
    return re.sub(r"[^a-z0-9]+", "", value.lower())


def find_duplicate(conn, candidate, exclude_discovered_id=None):
    """Check discovered leads and CRM leads for an existing business."""
    candidate_email = normalize_email(candidate.get("email"))
    candidate_phone = normalize_phone(candidate.get("phone"))
    candidate_website = normalize_website(candidate.get("website"))
    candidate_name = normalize_business_name(candidate.get("business_name"))
    candidate_city = (candidate.get("city") or "").strip().lower()

    for table in ("discovered_leads", "leads"):
        rows = conn.execute(
            f"""
            SELECT id, business_name, city, website, email, phone
            FROM {table}
            """
        ).fetchall()

        for row in rows:
            if (
                table == "discovered_leads"
                and exclude_discovered_id is not None
                and row["id"] == exclude_discovered_id
            ):
                continue
            if candidate_email and normalize_email(row["email"]) == candidate_email:
                return {"table": table, "id": row["id"], "reason": "email"}

            if candidate_phone and normalize_phone(row["phone"]) == candidate_phone:
                return {"table": table, "id": row["id"], "reason": "phone"}

            if candidate_website and normalize_website(row["website"]) == candidate_website:
                return {"table": table, "id": row["id"], "reason": "website"}

            same_name = (
                candidate_name
                and normalize_business_name(row["business_name"]) == candidate_name
            )
            same_city = (
                candidate_city
                and (row["city"] or "").strip().lower() == candidate_city
            )
            if same_name and same_city:
                return {
                    "table": table,
                    "id": row["id"],
                    "reason": "business_name_and_city",
                }

    return None




def score_discovered_lead(candidate, audit_score=None):
    """Score a discovered business from 0 to 100 for review priority."""
    score = 0
    reasons = []

    if candidate.get("email"):
        score += 25
        reasons.append("public email found")

    if candidate.get("phone"):
        score += 15
        reasons.append("public phone found")

    if candidate.get("website"):
        score += 10
        reasons.append("website found")
    else:
        score += 25
        reasons.append("no website found")

    if candidate.get("segment"):
        score += 5
        reasons.append("segment known")

    if candidate.get("city"):
        score += 5
        reasons.append("city known")

    if audit_score is not None:
        bounded_audit = max(0, min(100, audit_score))
        opportunity_points = round((100 - bounded_audit) * 0.4)
        score += opportunity_points
        reasons.append(
            f"website audit score {bounded_audit}/100"
        )

    return {
        "score": min(score, 100),
        "reasons": reasons,
    }