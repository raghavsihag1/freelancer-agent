"use client";

import { useState } from "react";

export default function ClinicDemo() {
  const [form, setForm] = useState({
    name: "",
    phone: "",
    treatment: "Skin consultation",
    time: "",
  });
  const [done, setDone] = useState(false);
  const [saving, setSaving] = useState(false);

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);

    const res = await fetch("/api/backend/leads", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        business_name: form.name,
        segment: form.treatment,
        phone: form.phone,
        source: `clinic-demo ${form.time}`,
      }),
    });

    setSaving(false);
    if (res.ok) setDone(true);
    else alert("Could not save enquiry. Is backend running?");
  }

  if (done) {
    return (
      <main className="min-h-screen bg-emerald-50 px-4 py-16">
        <section className="mx-auto max-w-md rounded-3xl bg-white p-8 text-center shadow-sm">
          <p className="text-sm font-semibold uppercase tracking-wide text-emerald-700">
            Enquiry received
          </p>
          <h1 className="mt-3 text-3xl font-bold text-gray-900">
            Thank you, {form.name}
          </h1>
          <p className="mt-4 text-gray-600">
            Your enquiry for {form.treatment} is saved. The clinic will
            confirm your preferred time shortly.
          </p>
        </section>
      </main>
    );
  }

  const inputClass =
    "w-full rounded-xl border border-gray-300 px-4 py-3 outline-none focus:border-emerald-600 focus:ring-2 focus:ring-emerald-100";

  return (
    <main className="min-h-screen bg-emerald-50 px-4 py-12">
      <section className="mx-auto max-w-md rounded-3xl bg-white p-8 shadow-sm">
        <p className="text-sm font-semibold uppercase tracking-wide text-emerald-700">
          Clinic demo
        </p>
        <h1 className="mt-2 text-3xl font-bold text-gray-900">
          Book a consultation
        </h1>
        <p className="mt-3 text-gray-600">
          Tell us what you need. Your enquiry goes straight to the clinic
          dashboard, and nothing sends without clinic approval.
        </p>

        <form onSubmit={submit} className="mt-8 grid gap-5">
          <label className="grid gap-2 text-sm font-medium text-gray-800">
            Your name
            <input
              required
              placeholder="Full name"
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              className={inputClass}
            />
          </label>

          <label className="grid gap-2 text-sm font-medium text-gray-800">
            Phone / WhatsApp
            <input
              required
              placeholder="98765 43210"
              value={form.phone}
              onChange={(e) => setForm({ ...form, phone: e.target.value })}
              className={inputClass}
            />
          </label>

          <label className="grid gap-2 text-sm font-medium text-gray-800">
            Treatment
            <select
              value={form.treatment}
              onChange={(e) =>
                setForm({ ...form, treatment: e.target.value })
              }
              className={inputClass}
            >
              <option>Skin consultation</option>
              <option>Acne treatment</option>
              <option>Laser hair removal</option>
              <option>Hair fall</option>
            </select>
          </label>

          <label className="grid gap-2 text-sm font-medium text-gray-800">
            Preferred day / time
            <input
              required
              placeholder="Tomorrow, 5 PM"
              value={form.time}
              onChange={(e) => setForm({ ...form, time: e.target.value })}
              className={inputClass}
            />
          </label>

          <button
            disabled={saving}
            className="rounded-xl bg-emerald-700 px-4 py-3 font-semibold text-white hover:bg-emerald-800 disabled:opacity-60"
          >
            {saving ? "Saving enquiry..." : "Request appointment"}
          </button>
        </form>
      </section>
    </main>
  );
}