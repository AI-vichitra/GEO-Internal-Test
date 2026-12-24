"use client";
import { useState } from "react";
import { useRouter } from "next/navigation";

export default function AdminLogin() {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const router = useRouter();
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError("");
    try {
      const r = await fetch("/api/admin/login", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ username, password }) });
      if (!r.ok) throw new Error("Sign-in failed. Check your credentials or contact the administrator.");
      const result = await r.json(); sessionStorage.setItem("geo_admin_token", result.token); router.replace("/admin");
    } catch (err) { setError(err instanceof Error ? err.message : "Unable to sign in"); } finally { setBusy(false); }
  }
  return <main className="admin-login"><form onSubmit={submit} className="admin-card"><div className="admin-brand-mark">C<span>.</span></div><h1>Welcome back</h1><p className="admin-login-copy">Sign in to your GEO Control workspace.</p><label>Username<input required autoComplete="username" value={username} onChange={e => setUsername(e.target.value)} /></label><label>Password<input required type="password" autoComplete="current-password" value={password} onChange={e => setPassword(e.target.value)} /></label>{error && <p className="admin-login-error" role="alert">{error}</p>}<button disabled={busy}>{busy ? "Signing in…" : "Sign in"}</button></form></main>;
}
