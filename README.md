# Freelancer Agent

Freelancer Agent is a local-first client-acquisition system being built for a solo freelancer. It audits a business website, turns the findings into a personalised outreach draft, waits for human approval before sending, schedules follow-ups, classifies replies, and keeps every lead in a CRM pipeline.

The first user is the builder. The first offer is website and SEO services for businesses across India.

> **Status:** In development. The complete workflow has been verified locally with test data. It is not yet deployed or used for real outreach.

![Freelancer Agent dashboard](docs/dashboard.png)

## Why this project exists

Freelancers spend a large part of their time finding prospects, checking whether a business needs help, writing outreach, remembering follow-ups, and sorting replies. Freelancer Agent automates the repetitive parts while keeping a human in control of every message that leaves the system.

The goal is not to send more email blindly. The goal is to find businesses with a real website problem, explain that problem clearly, and make the next step easy for both sides.

## How it works

```text
Lead added or imported
        |
        v
Website audit
        |
        v
Personalised outreach draft
        |
        v
Human review and approval
        |
        v
Scheduled sending through n8n
        |
        v
Follow-ups and reply classification
        |
        v
Response draft for human approval
```

## Architecture

| Part | Technology | Responsibility |
| --- | --- | --- |
| Backend | Python, FastAPI, SQLite | CRM, website audits, draft generation, reply classification, safety rules |
| Automation | n8n | Scheduled sending, daily follow-up generation, IMAP reply checking |
| Dashboard | Next.js | Lead pipeline, audit/draft actions, editable drafts, approval queue, replies |

Business logic lives in Python. n8n calls backend endpoints; it does not decide what a message should say.

## Features

### Lead CRM

- Pipeline stages: `new`, `audited`, `contacted`, `replied`, `call_booked`, `proposal_sent`, `paid`, and `delivered`
- Manual lead creation through the dashboard
- CSV import with deduplication
- Archive and restore actions in the dashboard
- Archived leads are hidden from the default pipeline and shown in a separate collapsible section
- Replies are also shown in a collapsible dashboard section

### Website audit

The audit engine checks a business homepage for:

- HTTPS
- Reachability and response speed
- Page title
- Meta description
- Main heading
- Mobile viewport
- Sitemap

Each check produces a human-readable finding, and the website receives a score out of 100. The strongest findings are used in the outreach draft.

### Human-approved outreach

- Drafts are generated from audit findings
- Every draft starts as `pending_approval`
- Drafts can be edited before approval
- Approval can be cancelled before sending
- Rejected drafts are not sent
- An optional rejection reason can be recorded from the dashboard
- No message is sent autonomously in v1

Rejection reasons are currently captured for future improvement; the agent does not yet learn from them automatically.

### Follow-ups

- A first follow-up is generated around day 3
- A breakup follow-up is generated around day 7
- Follow-ups enter the same human-approval queue as first messages

### Reply handling

Incoming replies are matched to leads and classified as:

- Interested
- Price
- Not now
- Not interested
- Opt-out
- Unclear

The lead stage is updated and, where appropriate, a response draft is created for human approval.

### Metrics and demo data

- `GET /metrics` reports active and archived leads, pipeline stages, message statuses, reply intents, audit scores, and daily send-cap usage
- The dashboard displays the main metrics as summary cards
- `backend/seed_demo.py` creates four clearly fictional demo leads for local testing and screenshots
- The demo seed creates no approved messages, so demo data cannot be sent by n8n

### Automated tests

The backend includes 14 `unittest` tests covering SSRF protection, redirect validation, response-size limits, daily send-cap parsing, send-cap enforcement, and excluded lead states.

Run them with:

```bash
cd backend
python3 -m unittest -v test_audit test_send_cap test_replies

## Local setup

### Prerequisites

- Python 3
- Node.js and npm
- n8n

### 1. Clone the repository

```bash
git clone https://github.com/raghavsihag1/freelancer-agent.git
cd freelancer-agent
```

### 2. Start the backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
uvicorn main:app --reload --port 8000
```

The API documentation is available at:

```text
http://127.0.0.1:8000/docs
```

Optional send-cap configuration:

Copy the example environment file from inside `backend/`:

```bash
cp .env.example .env
```

Edit `.env` if needed, then start the backend with:

```bash
uvicorn main:app --reload --port 8000 --env-file .env
```

Never commit `.env`. Email credentials belong in n8n, not in this file.

### 3. Start the dashboard

In a second terminal:

```bash
cd freelancer-agent/frontend
npm install
npm run dev
```

Open:

```text
http://localhost:3000
```

### 4. Configure n8n

Start n8n:

```bash
n8n
```

Import the workflow JSON files from the `n8n/` directory, then configure your own SMTP and IMAP credentials inside n8n. Credentials must stay in n8n's credential store and must never be committed to this repository.

The workflows are:

- **Send approved messages:** runs hourly and requests messages from `/messages/ready-to-send`
- **Daily follow-ups:** generates due follow-up drafts once a day
- **Reply check:** receives mail through IMAP and posts it to `/replies/inbound`

Use test addresses first. Do not publish the sending workflow until the approved queue contains only messages you intend to send.

## Project structure

```text
freelancer-agent/
├── backend/      FastAPI application, SQLite access, audit engine
├── frontend/     Next.js dashboard
├── n8n/          Exported automation workflows
├── docs/         Project notes and specification
├── LICENSE
└── README.md
```
## Current status

Built and verified locally:

- [x] Lead CRM pipeline
- [x] Website audit engine
- [x] SSRF, redirect-target, and response-size protection
- [x] Outreach draft generation
- [x] Human-approval queue
- [x] Rejection-reason capture in the database, API, and dashboard
- [x] CSV import with deduplication
- [x] Follow-up generation
- [x] Next.js dashboard with metrics cards
- [x] Collapsible replies and archived-leads sections
- [x] Archive and restore actions in the dashboard
- [x] Reply classification
- [x] Opt-out, lost-lead, and archived-lead enforcement
- [x] Daily send cap
- [x] Backend environment example
- [x] Fictional demo-data seed
- [x] Metrics endpoint
- [x] 14 automated backend tests
- [x] n8n scheduling for sending, follow-ups, and reply checking

The complete loop has been tested with test data: lead creation, audit, draft generation, approval, sending, reply matching, classification, and response-draft creation.

## Roadmap

- [ ] Authentication for the backend, dashboard, and n8n before deployment
- [ ] Lead discovery
- [ ] Proposal generator and payment flow
- [ ] Learn from rejection reasons and edits made before approval
- [ ] More automated tests
- [ ] Deployment setup
- [ ] DNS-rebinding protection for website auditing
- [ ] Dedicated sending domain with SPF, DKIM, DMARC, warm-up, and unsubscribe handling before real outreach

## Limitations

- Lead discovery is not built yet; leads are currently added manually or imported from CSV.
- Authentication is not built yet, so the system should remain local.
- SQLite is suitable for the current single-user version, not a multi-user deployment.
- Real outreach requires a dedicated sending domain and proper email authentication.
- Reply classification is rules-first and will need improvement as real reply patterns are collected.
- Rejection reasons are captured, but the agent does not yet use them to improve future drafts automatically.
- DNS-rebinding protection for website auditing is not complete yet.

## Licence

This project is available under the [MIT License](LICENSE).
