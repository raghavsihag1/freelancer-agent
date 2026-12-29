"use client";

import { useState } from "react";

export default function CoachingDemoPage() {
  const [form, setForm] = useState({
    name: "",
    phone: "",
    course: "JEE",
    level: "Class 11",
    timing: "Morning batch",
    demo: "Yes",
  });
  const [saving, setSaving] = useState(false);
  const [done, setDone] = useState(false);
  const [error, setError] = useState("");

  async function submit(e: React.FormEvent) {
    e.preventDefault();
    setSaving(true);
    setError("");
    try {
      const res = await fetch("/api/backend/leads", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          business_name: form.name,
          segment: form.course,
          phone: form.phone,
          source: `coaching-demo ${form.level} ${form.timing} demo:${form.demo}`,
        }),
      });
      if (!res.ok) throw new Error("Could not save enquiry");
      setDone(true);
    } catch {
      setError("Something went wrong. Please try again.");
    } finally {
      setSaving(false);
    }
  }

  const inputClass =
    "w-full rounded-xl border border-slate-300 px-4 py-3 outline-none focus:border-indigo-500";
  const labelClass = "mb-1 block text-sm font-medium text-slate-700";

  return (
    <main className="flex min-h-screen items-center justify-center bg-slate-100 p-4">
      <section className="w-full max-w-md rounded-3xl bg-white p-6 shadow-lg">
        <p className="text-sm font-semibold uppercase tracking-wide text-indigo-600">
          Admission enquiry
        </p>
        <h1 className="mt-1 text-2xl font-bold text-slate-900">
          Book a free demo class
        </h1>
        <p className="mt-2 text-sm text-slate-600">
          Tell us your course and preferred batch. Our counsellor will confirm
          your demo class.
        </p>

        {done ? (
          <div className="mt-6 rounded-2xl bg-emerald-50 p-4 text-emerald-800">
            Thank you. Your enquiry has been received. We will contact you
            shortly.
          </div>
        ) : (
          <form onSubmit={submit} className="mt-6 space-y-4">
            <div>
              <label className={labelClass}>Student name</label>
              <input
                required
                className={inputClass}
                value={form.name}
                onChange={(e) => setForm({ ...form, name: e.target.value })}
                placeholder="Your name"
              />
            </div>
            <div>
              <label className={labelClass}>Phone / WhatsApp</label>
              <input
                required
                className={inputClass}
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                placeholder="98XXXXXXXX"
              />
            </div>
            <div>
              <label className={labelClass}>Course</label>
              <select
                className={inputClass}
                value={form.course}
                onChange={(e) => setForm({ ...form, course: e.target.value })}
              >
                <option>JEE</option>
                <option>NEET</option>
                <option>Government exams</option>
                <option>Spoken English</option>
                <option>Computer course</option>
              </select>
            </div>
            <div>
              <label className={labelClass}>Class / qualification</label>
              <select
                className={inputClass}
                value={form.level}
                onChange={(e) => setForm({ ...form, level: e.target.value })}
              >
                <option>Class 9</option>
                <option>Class 10</option>
                <option>Class 11</option>
                <option>Class 12</option>
                <option>Dropper</option>
                <option>Graduate</option>
              </select>
            </div>
            <div>
              <label className={labelClass}>Preferred batch timing</label>
              <select
                className={inputClass}
                value={form.timing}
                onChange={(e) => setForm({ ...form, timing: e.target.value })}
              >
                <option>Morning batch</option>
                <option>Afternoon batch</option>
                <option>Evening batch</option>
              </select>
            </div>
            <div>
              <label className={labelClass}>Interested in a free demo class?</label>
              <select
                className={inputClass}
                value={form.demo}
                onChange={(e) => setForm({ ...form, demo: e.target.value })}
              >
                <option>Yes</option>
                <option>No</option>
              </select>
            </div>
            {error && <p className="text-sm text-red-600">{error}</p>}
            <button
              disabled={saving}
              className="w-full rounded-xl bg-indigo-600 px-4 py-3 font-semibold text-white disabled:opacity-60"
            >
              {saving ? "Saving..." : "Request demo class"}
            </button>
          </form>
        )}
      </section>
    </main>
  );
}