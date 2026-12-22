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

In development. MVP: lead import, audit engine, draft generator with
approval queue, email follow-ups, reply classification, CRM pipeline.