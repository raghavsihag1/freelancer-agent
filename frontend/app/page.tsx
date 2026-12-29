"use client";

import { useEffect, useState } from "react";

const API = "/api/backend";

type Message = {
  id: number;
  lead_id: number;
  kind: string;
  subject: string;
  body: string;
  status: string;
  business_name: string;
  lead_email: string | null;
  lead_phone: string | null;
};

type Lead = {
  id: number;
  business_name: string;
  segment: string | null;
  city: string | null;
  stage: string;
  audit_score: number | null;
  source: string | null;
  archived_at: string | null;
};

type DiscoveredLead = {
  id: number;
  business_name: string;
  segment: string | null;
  city: string | null;
  website: string | null;
  email: string | null;
  phone: string | null;
  status: string;
  score: number | null;
};


type Metrics = {
  leads: {
    active: number;
    archived: number;
    by_stage: Record<string, number>;
  };
  messages: {
    by_status: Record<string, number>;
  };
  replies: {
    total: number;
    by_intent: Record<string, number>;
  };
  audits: {
    completed: number;
    average_score: number | null;
  };
  send_cap: {
    daily_limit: number;
    sent_today: number;
    remaining_today: number;
    timezone: string;
  };
};

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [approved, setApproved] = useState<Message[]>([]);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [archivedLeads, setArchivedLeads] = useState<Lead[]>([]);
  const [metrics, setMetrics] = useState<Metrics | null>(null);
  const [replies, setReplies] = useState<any[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState("");
  const [edits, setEdits] = useState<
    Record<number, { subject: string; body: string }>
  >({});
  const [rejectionReasons, setRejectionReasons] = useState<
  Record<number, string>
  >({});
  const [form, setForm] = useState({
    business_name: "",
    segment: "",
    city: "",
    website: "",
    email: "",
  });

  const [discoveredLeads, setDiscoveredLeads] = useState<
  DiscoveredLead[]
  >([]);
  const [discoveryForm, setDiscoveryForm] = useState({
    business_name: "",
    segment: "",
    city: "",
    website: "",
  });

  async function load() {
    try {
        const [
                m,
                a,
                l,
                r,
                archived,
                metricsResponse,
                pendingDiscovery,
                approvedDiscovery,
              ] = await Promise.all([
                fetch(`${API}/messages?status=pending_approval`),
                fetch(`${API}/messages?status=approved`),
                fetch(`${API}/leads`),
                fetch(`${API}/replies`),
                fetch(`${API}/leads?include_archived=true`),
                fetch(`${API}/metrics`),
                fetch(`${API}/discovery?status=pending_review`),
                fetch(`${API}/discovery?status=approved`),
              ]);
          setMessages(await m.json());
          setApproved(await a.json());
          setLeads(await l.json());
          setReplies(await r.json());
          setMetrics(await metricsResponse.json());
          setDiscoveredLeads([
            ...(await pendingDiscovery.json()),
            ...(await approvedDiscovery.json()),
          ]);

      const allLeads: Lead[] = await archived.json();
      setArchivedLeads(
        allLeads.filter((lead) => lead.archived_at !== null)
      );
    } catch {
      setError("Cannot reach backend. Is Uvicorn running on port 8000?");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function checkError(res: Response, action: string) {
    if (!res.ok) {
      const data = await res.json().catch(() => ({}));
      setError(data.detail || `${action} failed`);
      return false;
    }
    return true;
  }

  async function act(id: number, action: "approve" | "reject") {
  setError("");

  const res = await fetch(`${API}/messages/${id}/${action}`, {
    method: "POST",
    headers:
      action === "reject"
        ? { "Content-Type": "application/json" }
        : undefined,
    body:
      action === "reject"
        ? JSON.stringify({
            reason: rejectionReasons[id]?.trim() || null,
          })
        : undefined,
  });

  const ok = await checkError(res, action);

  if (ok && action === "reject") {
    setRejectionReasons((current) => {
      const next = { ...current };
      delete next[id];
      return next;
    });
  }

  load();
}

  async function saveEdit(m: Message) {
    setError("");
    const edit = edits[m.id] ?? { subject: m.subject, body: m.body };
    const res = await fetch(`${API}/messages/${m.id}`, {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(edit),
    });
    await checkError(res, "save edits");
    load();
  }

  async function cancelApproval(id: number) {
    setError("");
    const res = await fetch(`${API}/messages/${id}/cancel-approval`, {
      method: "POST",
    });
    await checkError(res, "cancel approval");
    load();
  }

  async function addLead() {
    if (!form.business_name.trim()) return;
    setError("");
    setBusy("Adding lead...");
    const res = await fetch(`${API}/leads`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        business_name: form.business_name,
        segment: form.segment || null,
        city: form.city || null,
        website: form.website || null,
        email: form.email || null,
        phone: null,
        source: "dashboard",
      }),
    });
    if (await checkError(res, "add lead")) {
      setForm({
        business_name: "",
        segment: "",
        city: "",
        website: "",
        email: "",
      });
    }
    setBusy("");
    load();
  }

  async function leadAction(id: number, action: "audit" | "draft") {
    setBusy(`${action} ${id}`);
    setError("");
    const res = await fetch(`${API}/leads/${id}/${action}`, {
      method: "POST",
    });
    await checkError(res, action);
    setBusy("");
    load();
  }

  async function archiveLead(lead: Lead) {
  const confirmed = window.confirm(
    `Archive ${lead.business_name}? It will disappear from the pipeline, and any pending or approved messages for it will be cancelled.`
  );
  if (!confirmed) return;

  setError("");

  try {
    const res = await fetch(`${API}/leads/${lead.id}/archive`, {
      method: "POST",
    });
    const data = await res.json().catch(() => null);

    if (!res.ok) {
      setError(data?.detail || "Could not archive this lead.");
      return;
    }

    await load();
  } catch {
    setError("Cannot reach backend. Is Uvicorn running on port 8000?");
  }
}

  async function restoreLead(lead: Lead) {
  setError("");

  try {
    const res = await fetch(`${API}/leads/${lead.id}/restore`, {
      method: "POST",
    });

    if (await checkError(res, "restore")) {
      await load();
    }
  } catch {
    setError("Cannot reach backend. Is Uvicorn running on port 8000?");
  }
}

async function discoverWebsite() {
  if (
    !discoveryForm.business_name.trim() ||
    !discoveryForm.website.trim()
  ) {
    return;
  }

  setError("");
  setBusy("Discovering website...");

  const res = await fetch(`${API}/discovery/from-website`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      business_name: discoveryForm.business_name,
      segment: discoveryForm.segment || null,
      city: discoveryForm.city || null,
      website: discoveryForm.website,
      source: "dashboard",
    }),
  });

  const data = await res.json().catch(() => null);

  if (!res.ok) {
    setError(data?.detail || "Discovery failed");
  } else if (!data?.created) {
    setError(
      `Duplicate found in ${data.duplicate.table} ` +
        `(${data.duplicate.reason}).`
    );
  } else {
    setDiscoveryForm({
      business_name: "",
      segment: "",
      city: "",
      website: "",
    });
  }

  setBusy("");
  load();
}

async function discoveryAction(
  id: number,
  action: "approve" | "reject" | "import"
) {
  setError("");
  const res = await fetch(`${API}/discovery/${id}/${action}`, {
    method: "POST",
  });
  const data = await res.json().catch(() => null);

  if (!res.ok) {
    setError(data?.detail || `Discovery ${action} failed`);
  } else if (action === "import" && !data?.imported) {
    setError(
      `Duplicate found in ${data.duplicate.table} ` +
        `(${data.duplicate.reason}).`
    );
  }

  load();
}

  return (
    <main className="mx-auto max-w-4xl p-8">
      <h1 className="text-3xl font-bold">Freelancer Agent</h1>
      <p className="mt-1 text-gray-500">
        Approval queue and pipeline. Nothing sends without your approval.
      </p>

      <button
        onClick={async () => {
          await fetch("/api/logout", { method: "POST" });
          window.location.href = "/login";
        }}
        className="mt-4 rounded bg-gray-900 px-4 py-2 text-white"
      >
        Logout
      </button>

      {error && (
        <p className="mt-4 rounded bg-red-100 px-4 py-2 text-red-800">
          {error}
        </p>
      )}

      {metrics && (
        <section className="mt-8 grid grid-cols-2 gap-3 md:grid-cols-3">
          {[
            ["Active leads", metrics.leads.active],
            [
              "Pending approval",
              metrics.messages.by_status.pending_approval ?? 0,
            ],
            [
              "Sent today",
              `${metrics.send_cap.sent_today} / ${metrics.send_cap.daily_limit}`,
            ],
            ["Remaining today", metrics.send_cap.remaining_today],
            ["Replies", metrics.replies.total],
            [
              "Average audit score",
              metrics.audits.average_score ?? "—",
            ],
          ].map(([label, value]) => (
            <article key={label} className="rounded border p-4">
              <p className="text-sm text-gray-500">{label}</p>
              <p className="mt-1 text-2xl font-bold">{value}</p>
            </article>
          ))}
        </section>
      )}

      <h2 className="mt-10 text-xl font-semibold">
  Discover from website
</h2>
<div className="mt-3 grid grid-cols-2 gap-3">
  {(
    [
      ["business_name", "Business name *"],
      ["segment", "Segment (clinic, gym...)"],
      ["city", "City"],
      ["website", "Website *"],
    ] as const
  ).map(([key, label]) => (
    <input
      key={key}
      value={discoveryForm[key]}
      onChange={(e) =>
        setDiscoveryForm({
          ...discoveryForm,
          [key]: e.target.value,
        })
      }
      placeholder={label}
      className="rounded border p-2"
    />
  ))}
  <button
    onClick={discoverWebsite}
    className="rounded bg-black px-4 py-2 text-white"
  >
    Extract contacts
  </button>
</div>

<h2 className="mt-10 text-xl font-semibold">
  Discovery review ({discoveredLeads.length})
</h2>
{discoveredLeads.length === 0 && (
  <p className="mt-2 text-gray-500">
    No discovered businesses waiting.
  </p>
)}
<div className="mt-4 space-y-4">
  {discoveredLeads.map((d) => (
    <article key={d.id} className="rounded border p-4">
      <p className="font-semibold">
        {d.business_name} · score {d.score ?? "—"} · {d.status}
      </p>
      <p className="mt-1 text-sm text-gray-500">
        {[d.segment, d.city, d.website, d.email, d.phone]
          .filter(Boolean)
          .join(" · ")}
      </p>
      <div className="mt-3 flex gap-2">
        {d.status === "pending_review" && (
          <>
            <button
              onClick={() => discoveryAction(d.id, "approve")}
              className="rounded bg-green-600 px-3 py-1 text-white"
            >
              Approve
            </button>
            <button
              onClick={() => discoveryAction(d.id, "reject")}
              className="rounded bg-red-600 px-3 py-1 text-white"
            >
              Reject
            </button>
          </>
        )}
        {d.status === "approved" && (
          <button
            onClick={() => discoveryAction(d.id, "import")}
            className="rounded bg-black px-3 py-1 text-white"
          >
            Import into CRM
          </button>
        )}
      </div>
    </article>
  ))}
</div>

      <h2 className="mt-10 text-xl font-semibold">Add lead</h2>
      <div className="mt-3 grid grid-cols-2 gap-3">
        {(
          [
            ["business_name", "Business name *"],
            ["segment", "Segment (dentist, gym...)"],
            ["city", "City"],
            ["website", "Website (blank if none)"],
            ["email", "Email"],
          ] as const
        ).map(([key, label]) => (
          <input
            key={key}
            value={form[key]}
            onChange={(e) => setForm({ ...form, [key]: e.target.value })}
            placeholder={label}
            className="rounded border p-2"
          />
        ))}
        <button
          onClick={addLead}
          className="rounded bg-black px-4 py-2 text-white"
        >
          Add lead
        </button>
      </div>
      {busy && <p className="mt-3 text-gray-500">{busy}</p>}

      <h2 className="mt-10 text-xl font-semibold">
        Pending approval ({messages.length})
      </h2>
      {messages.length === 0 && (
        <p className="mt-2 text-gray-500">No drafts waiting. Queue clear.</p>
      )}
      <div className="mt-4 space-y-4">
        {messages.map((m) => (
          <article key={m.id} className="rounded border p-4">
            <p className="text-sm text-gray-500">
              {m.business_name} · {m.kind} · to {m.lead_email || m.lead_phone || "no contact"}
            </p>
            <input
              value={edits[m.id]?.subject ?? m.subject}
              onChange={(e) =>
                setEdits({
                  ...edits,
                  [m.id]: {
                    subject: e.target.value,
                    body: edits[m.id]?.body ?? m.body,
                  },
                })
              }
              className="mt-1 w-full rounded border p-2 font-semibold"
            />
            <textarea
              value={edits[m.id]?.body ?? m.body}
              onChange={(e) =>
                setEdits({
                  ...edits,
                  [m.id]: {
                    subject: edits[m.id]?.subject ?? m.subject,
                    body: e.target.value,
                  },
                })
              }
              rows={10}
              className="mt-2 w-full rounded border p-2 text-sm"
            />
            <input
              value={rejectionReasons[m.id] ?? ""}
              onChange={(e) =>
                setRejectionReasons({
                  ...rejectionReasons,
                  [m.id]: e.target.value,
                  })
                }
              maxLength={500}
              placeholder="Why reject this draft? Example: too generic, wrong tone, weak opening"
              className="mt-3 w-full rounded border p-2 text-sm"
            />
            <div className="mt-4 flex gap-3">
              <button
                onClick={() => act(m.id, "approve")}
                className="rounded bg-green-600 px-4 py-2 text-white"
              >
                Approve
              </button>
              <button
                onClick={() => act(m.id, "reject")}
                className="rounded bg-red-600 px-4 py-2 text-white"
              >
                Reject
              </button>
              <button
                onClick={() => saveEdit(m)}
                className="rounded border px-4 py-2"
              >
                Save edits
              </button>
            </div>
          </article>
        ))}
      </div>

      <h2 className="mt-12 text-xl font-semibold">
        Approved, waiting to send ({approved.length})
      </h2>
      {approved.length === 0 && (
        <p className="mt-2 text-gray-500">Nothing approved right now.</p>
      )}
      <div className="mt-4 space-y-4">
        {approved.map((m) => (
          <article key={m.id} className="rounded border p-4">
            <p className="text-sm text-gray-500">
              {m.business_name} · {m.kind} · to {m.lead_email || m.lead_phone || "no contact"}
            </p>
            <h3 className="mt-1 font-semibold">{m.subject}</h3>
            <button
              onClick={() => cancelApproval(m.id)}
              className="mt-3 rounded border px-4 py-2"
            >
              Cancel approval
            </button>
          </article>
        ))}
      </div>

     <details className="mt-12">
  <summary className="cursor-pointer text-xl font-semibold">
    Replies ({replies.length})
  </summary>

  {replies.length === 0 && (
    <p className="mt-2 text-gray-500">No replies yet.</p>
  )}

  <div className="mt-4 space-y-3">
    {replies.map((r) => (
      <article key={r.id} className="rounded border p-3">
        <p className="text-sm text-gray-500">
          {r.business_name} · intent: <strong>{r.intent}</strong>
        </p>
        <p className="mt-1 text-sm">{r.body}</p>
      </article>
    ))}
  </div>
</details>

      <h2 className="mt-12 text-xl font-semibold">
        Pipeline ({leads.length})
      </h2>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full text-left text-sm [&_td]:pr-4 [&_th]:pr-4">
          <thead>
            <tr className="border-b">
              <th className="py-2">Business</th>
              <th>Segment</th>
              <th>City</th>
              <th>Stage</th>
              <th>Audit</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {leads.map((l) => (
              <tr key={l.id} className="border-b">
                <td className="py-2">{l.business_name}</td>
                <td>{l.segment ?? "-"}</td>
                <td>{l.city ?? "-"}</td>
                <td>{l.stage}</td>
                <td>{l.audit_score ?? "-"}</td>
                <td className="space-x-2 py-2">
                  {l.source?.startsWith("clinic-demo") || l.source?.startsWith("coaching-demo") ? (
                    <button
                      onClick={() => leadAction(l.id, "draft")}
                      className="rounded border px-2 py-1"
                    >
                      Acknowledgement
                    </button>
                  ) : (
                    <>
                      <button
                        onClick={() => leadAction(l.id, "audit")}
                        className="rounded border px-2 py-1"
                      >
                        Audit
                      </button>
                      <button
                        onClick={() => leadAction(l.id, "draft")}
                        className="rounded border px-2 py-1"
                      >
                        Draft
                      </button>
                    </>
                  )}

                  <button
                    onClick={() => archiveLead(l)}
                    className="ml-2 text-red-600 hover:underline"
                  >
                    Archive
                  </button>
                </td>

              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <details className="mt-12">
        <summary className="cursor-pointer text-xl font-semibold">
          Archived leads ({archivedLeads.length})
        </summary>

        {archivedLeads.length === 0 && (
          <p className="mt-2 text-gray-500">No archived leads.</p>
        )}

     <div className="mt-4 space-y-3">
      {archivedLeads.map((lead) => (
        <article key={lead.id} className="rounded border p-3">
          <p className="font-medium">{lead.business_name}</p>
          <p className="mt-1 text-sm text-gray-500">
            Stage: {lead.stage} · Archived: {lead.archived_at}
          </p>
          <button
            onClick={() => restoreLead(lead)}
            className="mt-3 rounded border px-2 py-1 text-sm"
          >
            Restore
          </button>
        </article>
      ))}
    </div>
    </details>
  </main>
  );
}