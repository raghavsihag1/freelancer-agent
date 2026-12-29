"use client";
import { useState } from "react";

export default function ClinicDemo() {
  const [form, setForm] = useState({ name: "", phone: "", treatment: "Skin consultation", time: "" });
  const [done, setDone] = useState(false);
    async function submit(e: React.FormEvent) {
    e.preventDefault();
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
    if (res.ok) setDone(true);
    else alert("Could not save enquiry. Is backend running?");
    }
  if (done) return <main style={{maxWidth:480,margin:"60px auto",padding:24}}><h1>Thank you, {form.name}</h1><p>Your enquiry for {form.treatment} is received. Clinic will confirm shortly.</p></main>;
  return (
    <main style={{maxWidth:480,margin:"60px auto",padding:24}}>
      <h1>Book a consultation</h1>
      <p>Demo clinic enquiry form. Nothing sends without clinic approval.</p>
      <form onSubmit={submit} style={{display:"grid",gap:12}}>
        <input required placeholder="Your name" value={form.name} onChange={e=>setForm({...form,name:e.target.value})} style={{padding:12}} />
        <input required placeholder="Phone / WhatsApp" value={form.phone} onChange={e=>setForm({...form,phone:e.target.value})} style={{padding:12}} />
        <select value={form.treatment} onChange={e=>setForm({...form,treatment:e.target.value})} style={{padding:12}}>
          <option>Skin consultation</option><option>Acne treatment</option><option>Laser hair removal</option><option>Hair fall</option>
        </select>
        <input required placeholder="Preferred day/time" value={form.time} onChange={e=>setForm({...form,time:e.target.value})} style={{padding:12}} />
        <button style={{padding:12}}>Request appointment</button>
      </form>
    </main>
  );
}