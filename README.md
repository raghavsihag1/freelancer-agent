# Freelancer Agent

An AI agent that finds clients for a freelancer: discovers businesses with
weak web presence, audits them, drafts personalised outreach for human
approval, follows up, handles replies, and brings the freelancer in to
close the deal and take payment.

First user: me. First offer: website + SEO for businesses across India.

## Architecture

- `backend/` — Python + FastAPI: the brain (audit, drafting, classification)
- `n8n/` — automation workflows: the hands (follow-ups, reminders, sending)
- `frontend/` — Next.js dashboard: the face (approval queue, CRM, metrics)
- `docs/` — project spec and notes

Rule: logic lives in Python only. n8n calls Python endpoints; it never
decides what to say. Every send needs human approval in v1.

## Status

## Status

In development — first working slices built and verified locally:

- [x] Lead CRM pipeline (SQLite): `new → audited → contacted → replied → call_booked → proposal_sent → paid → delivered`
- [x] Website audit engine: HTTPS, speed, title, meta description, H1, mobile viewport, sitemap — scored out of 100, with an SSRF guard
- [x] Outreach draft generator quoting the top audit failures
- [x] Human-approval queue: drafts wait for approval, and only approved messages can be marked sent
- [x] CSV lead import with deduplication (re-importing the same file imports zero)
- [x] Follow-up generation: day-3 follow-up and day-7 breakup draft into the approval queue
- [x] n8n workflow: reads approved messages, sends via SMTP, reports mark-sent back to the backend (test sends only; dedicated sending domain pending before real outreach)
- [ ] Reply classification and call booking
- [ ] Lead discovery
- [ ] Next.js dashboard