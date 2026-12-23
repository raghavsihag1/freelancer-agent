"use client";

import { useEffect, useState } from "react";

const API = "http://127.0.0.1:8000";

type Message = {
  id: number;
  lead_id: number;
  kind: string;
  subject: string;
  body: string;
  status: string;
  business_name: string;
  lead_email: string | null;
};

type Lead = {
  id: number;
  business_name: string;
  segment: string | null;
  city: string | null;
  stage: string;
  audit_score: number | null;
};

export default function Home() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [leads, setLeads] = useState<Lead[]>([]);
  const [error, setError] = useState("");
  const [replies, setReplies] = useState<any[]>([]);

  const [form, setForm] = useState({
  business_name: "",
  segment: "",
  city: "",
  website: "",
  email: "",
});
const [busy, setBusy] = useState("");
const [approved, setApproved] = useState<Message[]>([]);
const [edits, setEdits] = useState<Record<number, { subject: string; body: string }>>({});

  async function load() {
    try {
     const [m, a, l, r] = await Promise.all([
  fetch(`${API}/messages?status=pending_approval`),
  fetch(`${API}/messages?status=approved`),
  fetch(`${API}/leads`),
  fetch(`${API}/replies`),
]);
setMessages(await m.json());
setApproved(await a.json());
setLeads(await l.json());
setReplies(await r.json());
      setError("");
    } catch {
      setError("Cannot reach backend. Is Uvicorn running on port 8000?");
    }
  }

  useEffect(() => {
    load();
  }, []);

  async function act(id: number, action: "approve" | "reject") {
    await fetch(`${API}/messages/${id}/${action}`, { method: "POST" });
    load();
  }
  

  async function saveEdit(m: Message) {
  const edit = edits[m.id] ?? { subject: m.subject, body: m.body };
  await fetch(`${API}/messages/${m.id}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(edit),
  });
  load();
}

async function cancelApproval(id: number) {
  await fetch(`${API}/messages/${id}/cancel-approval`, { method: "POST" });
  load();
}

  async function addLead() {
  if (!form.business_name.trim()) return;
  setBusy("Adding lead...");
  await fetch(`${API}/leads`, {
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
  setForm({ business_name: "", segment: "", city: "", website: "", email: "" });
  setBusy("");
  load();
}

async function leadAction(id: number, action: "audit" | "draft") {
  setBusy(action === "audit" ? "Auditing website..." : "Writing draft...");
  const res = await fetch(`${API}/leads/${id}/${action}`, { method: "POST" });
  if (!res.ok) {
    const data = await res.json().catch(() => ({}));
    setError(data.detail || `Could not ${action} lead ${id}.`);
  } else {
    setError("");
  }
  setBusy("");
  load();
}


  return (
    <main className="mx-auto max-w-4xl p-8">
      <h1 className="text-3xl font-bold">Freelancer Agent</h1>
      <p className="mt-1 text-gray-500">
        Approval queue and pipeline. Nothing sends without your approval.
      </p>

      {error && (
        <p className="mt-4 rounded bg-red-100 p-3 text-red-800">{error}</p>
      )}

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
              {m.business_name} · {m.kind} · to {m.lead_email ?? "no email"}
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
        {m.business_name} · {m.kind} · to {m.lead_email ?? "no email"}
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

<h2 className="mt-12 text-xl font-semibold">Replies ({replies.length})</h2>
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


      <h2 className="mt-12 text-xl font-semibold">Pipeline ({leads.length})</h2>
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
</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}