# Freelancer Agent

Freelancer Agent is a local-first client-acquisition and business-enquiry system being built for a solo freelancer. It audits a business website, turns the findings into a personalised outreach draft, waits for human approval before sending, schedules follow-ups, classifies replies, and keeps every lead in a CRM pipeline.

The same engine also powers business enquiry demos. The clinic demo captures patient enquiries, and the coaching demo captures student admission enquiries. Each enquiry becomes a dashboard lead with an acknowledgement draft for approval.

The first user is the builder. The first offers are website and SEO services, plus enquiry automation for local businesses across India.

> **Status:** In development. The core workflow and both enquiry demos have been verified locally with test and fictional demo data. Manual WhatsApp demo outreach has begun. Automated WhatsApp sending is planned for the full client setup and is not connected yet. The system is not yet deployed for paying clients.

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
| Backend | Python, FastAPI, SQLite | CRM, website audits, draft generation, reply classification, metrics, safety rules |
| Automation | n8n | Scheduled sending, daily follow-up generation, IMAP reply checking |
| Dashboard | Next.js | Metrics, lead pipeline, audit/draft actions, editable drafts, approval queue, replies, archived leads |

Business logic lives in Python. n8n calls backend endpoints; it does not decide what a message should say.

The browser never receives the backend API key. Dashboard requests go through a Next.js server-side proxy, which adds the key before forwarding each request to FastAPI.

## Features

### Lead CRM

- Pipeline stages: `new`, `audited`, `contacted`, `replied`, `call_booked`, `proposal_sent`, `paid`, and `delivered`
- Manual lead creation through the dashboard
- CSV import with deduplication
- Archive and restore actions in the dashboard
- Archived leads are hidden from the default pipeline and shown in a separate collapsible section
- Replies belonging to archived leads are excluded from the dashboard reply list and metrics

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
- A rejection reason can be recorded from the dashboard
- No message is sent autonomously in v1

Rejection reasons are captured for future improvement. The agent does not yet learn automatically from rejected drafts or edits made before approval.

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

The lead stage is updated and, where appropriate, a response draft is created for human approval. Replies are shown in a collapsible dashboard section.

### Metrics

The backend exposes a `/metrics` endpoint, and the dashboard displays:

- Active leads
- Pending approvals
- Messages sent today
- Remaining daily send allowance
- Replies
- Average audit score

### Fictional demo data

The backend includes a demo-data seed containing clearly fictional businesses. It is intended for local testing and dashboard screenshots.

The seed creates pending and rejected drafts, sent-message history, and one reply. It deliberately creates no approved messages, so n8n cannot send demo email.

### Business enquiry demos

Two enquiry demos run on the same backend and dashboard:

- **Clinic demo** (`/clinic-demo`): patient name, phone/WhatsApp, treatment, and preferred day/time
- **Coaching demo** (`/coaching-demo`): student name, phone/WhatsApp, course, class/qualification, preferred batch timing, and demo-class interest

Each form creates a dashboard lead. Clinic and coaching rows show an **Acknowledgement** action instead of website-audit actions. Clicking it creates an acknowledgement draft in the approval queue, addressed to the patient's or student's phone number.

The demos prove enquiry capture, dashboard tracking, draft generation, and approval control. WhatsApp sending and reply handling are planned for the full client setup through the WhatsApp Business API and are not connected in the current demos.

Showcase branches:

- `demo/clinic`
- `demo/coaching`

`main` remains the integrated product branch.

## Safety controls

Outreach automation can cause harm when it is careless, so safety rules are part of the backend rather than dashboard-only checks.

- **Human approval:** nothing sends without approval in v1.
- **Opt-out enforcement:** opted-out leads cannot receive new drafts, approvals, follow-ups, or sends.
- **Closed-lead protection:** lost and archived leads are excluded from outreach paths.
- **Daily send cap:** the default limit is 20 messages per Asia/Kolkata day. It can be changed with `DAILY_SEND_LIMIT`; setting it to `0` pauses sending.
- **Ready-to-send queue:** n8n receives only approved messages that pass the send-cap and lead-status checks.
- **API-key authentication:** when `FREELANCER_API_KEY` is configured, backend endpoints require a matching `x-api-key` header. The `/health` endpoint remains public.
- **Server-side dashboard proxy:** the API key is read only by the Next.js server and is not exposed to browser code.
- **n8n Header Auth:** backend calls from n8n use a Header Auth credential stored in n8n's credential vault.
- **SSRF protection:** the audit engine fetches only public HTTP/HTTPS addresses. It validates resolved IP addresses and checks every redirect target before following it.
- **Redirect limit:** website fetching stops after five redirects.
- **Response-size limit:** audit responses larger than 2 MB are rejected.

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

### 2. Configure the backend

Create a virtual environment and install the backend dependencies:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r backend/requirements.txt
cp backend/.env.example backend/.env
```

Generate a private API key:

```bash
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Put the generated value in `backend/.env`:

```text
FREELANCER_API_KEY=your-generated-key
DAILY_SEND_LIMIT=20
```

Never commit `backend/.env` or share the real key.

Start the backend:

```bash
cd backend
source ../.venv/bin/activate
uvicorn main:app --reload --port 8000 --env-file .env
```

The health endpoint is available at:

```text
http://127.0.0.1:8000/health
```

When an API key is configured, protected endpoints return `401` unless the request includes the matching `x-api-key` header.

For local development only, leaving `FREELANCER_API_KEY` blank allows unauthenticated backend access. A deployed backend must set a strong key.

### 3. Configure and start the dashboard

Create `frontend/.env.local`:

```text
FREELANCER_API_KEY=your-generated-key
FREELANCER_BACKEND_URL=http://127.0.0.1:8000
```

Use the same API key as the backend. Never rename it to a `NEXT_PUBLIC_` variable, because that would expose it to the browser. Never commit `frontend/.env.local`.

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

Import the workflow JSON files from the `n8n/` directory, then configure your own SMTP and IMAP credentials inside n8n.

Create a **Header Auth** credential for backend requests:

- Header name: `x-api-key`
- Header value: the same generated API key used by the backend and dashboard server

Select that credential on every HTTP Request node that calls the backend. Credentials must stay in n8n's credential store and must never be committed to this repository.

The workflows are:

- **Send approved messages:** runs hourly and requests messages from `/messages/ready-to-send`
- **Daily follow-ups:** generates due follow-up drafts once a day
- **Reply check:** receives mail through IMAP and posts it to `/replies/inbound`

Use test addresses first. Do not publish the sending workflow until the approved queue contains only messages you intend to send.

### 5. Optional demo data

To populate the dashboard with fictional demo businesses:

```bash
cd backend
source ../.venv/bin/activate
python3 seed_demo.py
```

Re-running the seed replaces only records created by the demo seed. It creates no approved messages.

## Tests

Run the backend test suite:

```bash
cd backend
source ../.venv/bin/activate
python3 -m unittest -v test_audit test_send_cap test_replies test_auth test_discovery test_rate_limit
```

The suite currently contains 28 tests covering:

- SSRF and redirect-target validation
- Audit response-size limits
- Daily send-cap behaviour
- Archived-lead reply filtering
- API-key authentication
- Lead-discovery contact extraction, normalisation, deduplication, and scoring
- Per-IP rate limiting


## Project structure

```text
freelancer-agent/
├── backend/      FastAPI application, SQLite access, audit engine, tests, demo seed
├── frontend/     Next.js dashboard and server-side backend proxy
├── n8n/          Exported automation workflows
├── docs/         Dashboard screenshot and project documentation
├── LICENSE
└── README.md
```

## Current status

Built and verified locally:

- [x] Lead CRM pipeline
- [x] Website audit engine
- [x] SSRF, redirect-target, and response-size protections
- [x] Outreach draft generation
- [x] Human-approval queue
- [x] Rejection-reason capture in the database, API, and dashboard
- [x] CSV import with deduplication
- [x] Follow-up generation
- [x] Next.js dashboard
- [x] Metrics endpoint and dashboard cards
- [x] Collapsible replies and archived-leads sections
- [x] Archive and restore actions
- [x] Reply classification
- [x] Opt-out, lost-lead, and archived-lead enforcement
- [x] Daily send cap
- [x] Backend API-key authentication
- [x] Authenticated dashboard proxy
- [x] n8n Header Auth for backend requests
- [x] Fictional demo-data seed with no approved messages
- [x] 28 automated backend tests
- [x] n8n scheduling for sending, follow-ups, and reply checking
- [x] Lead discovery: public contact extraction from business websites,
  dedupe against discovered and CRM leads, 0-100 review scoring,
  pending-review queue, approved-only CRM import
- [x] Per-IP rate limiting (default 120 requests/minute, configurable
  with RATE_LIMIT_PER_MINUTE; /health exempt)
- [x] Single-user dashboard password login and logout
- [x] Clinic enquiry demo with acknowledgement draft generation
- [x] Coaching enquiry demo with acknowledgement draft generation
- [x] Phone-number display in the message approval queue for clinic and coaching enquiries
- [x] Manual WhatsApp demo outreach to local clinics

The complete loop has been tested locally with test data: lead creation, audit, draft generation, approval, sending, reply matching, classification, and response-draft creation.

The clinic and coaching demos have been tested locally with fictional enquiries: form submission, dashboard lead creation, acknowledgement draft generation, and approval-queue display.

## Roadmap

- [ ] WhatsApp Business API integration for approved acknowledgement and follow-up sending
- [ ] WhatsApp reply, delivery-status, and opt-out webhook handling
- [ ] Clinic 24-hour and 72-hour follow-up drafts
- [ ] Coaching demo-class reminder and admission follow-up drafts
- [ ] Salon enquiry demo
- [ ] Coaching institute outreach with demo proof
- [ ] Learn from rejection reasons and edits made before approval
- [ ] Proposal generator and payment flow
- [ ] DNS-rebinding protection for website auditing
- [ ] Deployment setup
- [ ] Dedicated sending domain with SPF, DKIM, DMARC, warm-up, and unsubscribe handling before automated email outreach
- [ ] More automated tests

## Limitations

- Discovered leads never enter the CRM automatically; each one waits in the pending-review queue until it is approved for import.
- Dashboard password login is single-user. Public deployment still needs tested access control, strong unique secrets, and deployment hardening.
- If no API key is configured, the backend allows local unauthenticated access. Deployment must set `FREELANCER_API_KEY`.
- Clinic and coaching demos capture enquiries and create acknowledgement drafts, but WhatsApp sending and reply handling are not connected yet.
- Clinic and coaching follow-up drafts are planned for the full setup and are not built in the current demos.
- Rejection reasons are captured, but the agent does not yet learn automatically from them.
- SQLite is suitable for the current single-user version, not a multi-user deployment.
- Automated email outreach requires a dedicated sending domain and proper email authentication.
- Reply classification is rules-first and will need improvement as real reply patterns are collected.
- DNS-rebinding protection for audit fetching is not complete.


## Licence

This project is available under the [MIT License](LICENSE).
