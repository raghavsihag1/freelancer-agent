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
