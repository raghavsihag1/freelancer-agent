"use client";
import { useState } from "react";

export default function LoginPage() {
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  async function submit(e: React.FormEvent) {
    e.preventDefault();
    const res = await fetch("/api/login", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ password }),
    });
    if (res.ok) window.location.href = "/";
    else setError("Invalid password");
  }
  return (
    <main style={{ maxWidth: 360, margin: "80px auto", padding: 24 }}>
      <h1>Freelancer Agent</h1>
      <form onSubmit={submit}>
        <input type="password" value={password} onChange={(e) => setPassword(e.target.value)} placeholder="Dashboard password" style={{ width: "100%", padding: 12 }} />
        {error && <p>{error}</p>}
        <button style={{ width: "100%", padding: 12, marginTop: 12 }}>Login</button>
      </form>
    </main>
  );
}