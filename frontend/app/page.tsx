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

  async function load() {
    try {
      const [m, l] = await Promise.all([
        fetch(`${API}/messages?status=pending_approval`),
        fetch(`${API}/leads`),
      ]);
      setMessages(await m.json());
      setLeads(await l.json());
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

  return (
    <main className="mx-auto max-w-4xl p-8">
      <h1 className="text-3xl font-bold">Freelancer Agent</h1>
      <p className="mt-1 text-gray-500">
        Approval queue and pipeline. Nothing sends without your approval.
      </p>

      {error && (
        <p className="mt-4 rounded bg-red-100 p-3 text-red-800">{error}</p>
      )}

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
            <h3 className="mt-1 font-semibold">{m.subject}</h3>
            <pre className="mt-2 whitespace-pre-wrap text-sm">{m.body}</pre>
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
            </div>
          </article>
        ))}
      </div>

      <h2 className="mt-12 text-xl font-semibold">Pipeline ({leads.length})</h2>
      <div className="mt-4 overflow-x-auto">
        <table className="w-full text-left text-sm">
          <thead>
            <tr className="border-b">
              <th className="py-2">Business</th>
              <th>Segment</th>
              <th>City</th>
              <th>Stage</th>
              <th>Audit</th>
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
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </main>
  );
}