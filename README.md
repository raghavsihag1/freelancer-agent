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

In development — working slices built and verified locally:

- [x] Lead CRM pipeline (SQLite): `new → audited → contacted → replied → call_booked → proposal_sent → paid → delivered`
- [x] Website audit engine: HTTPS, speed, title, meta description, H1, mobile viewport, and sitemap checks, scored out of 100
- [x] SSRF protection: only public HTTP/HTTPS URLs are fetched, and every redirect target is validated before it is followed
- [x] Outreach draft generator quoting the top audit failures
- [x] Human-approval queue: drafts wait for approval, only approved messages can be sent, and approval can be cancelled before sending
- [x] CSV lead import with deduplication
- [x] Follow-up generation: day-3 follow-up and day-7 breakup drafts enter the approval queue
- [x] Next.js dashboard: add lead, audit/draft actions, editable drafts, approval queue, approved list, replies view, pipeline table, archive action, and visible error reporting
- [x] Reply classification: interested, price, not now, not interested, opt-out, and unclear, with stage movement and response drafts for approval
- [x] Opt-out, lost-lead, and archived-lead enforcement across drafting, approval, follow-ups, and sending
- [x] Archive and restore support in the backend; archived leads are hidden from the default pipeline
- [x] Daily send cap: default 20 messages per Asia/Kolkata day, enforced through a ready-to-send endpoint
- [x] n8n scheduling: hourly sending of approved messages, daily follow-up generation, and IMAP reply checking

The complete loop has been verified with test data: lead creation, website audit, draft generation, human approval, email sending, reply matching, reply classification, and response-draft creation.

### Remaining

- [ ] Authentication for the backend, dashboard, and n8n before deployment
- [ ] Proposal generator and payment flow
- [ ] Lead discovery
- [ ] Metrics
- [ ] Automated tests and deployment setup
- [ ] Dedicated sending domain with SPF, DKIM, DMARC, warm-up, and unsubscribe handling before real outreach
- [ ] DNS-rebinding and response-size protections for website auditing
- [ ] Archived-leads view and restore action in the dashboard