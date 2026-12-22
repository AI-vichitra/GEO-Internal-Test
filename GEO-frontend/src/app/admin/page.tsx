"use client";

import { useEffect, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { ArrowLeft, RefreshCw, Search, ShieldCheck } from "lucide-react";
import { Header } from "@/components/header";
import { useAuth } from "@/contexts/AuthContext";

const base = process.env.NEXT_PUBLIC_API_URL || "https://api.optimiseurbrand.tech";
const labels = {
  total: "Total users", active: "Active", deactivated: "Deactivated",
  paid: "Paid", free: "Free", today: "New today (UTC)",
};
type Stats = Record<keyof typeof labels, number> & { test_mode?: boolean };
type Account = {
  id: string; email: string; role: string; is_active: boolean;
  created_at: string; last_login: string | null;
  subscription_plan: string | null; subscription_end: string | null; subscription_status: string;
};
const button = "rounded-lg border bg-white px-3 py-2 text-sm font-medium hover:bg-slate-50 disabled:opacity-40";
const date = (value: string | null) => value ? new Date(value).toLocaleDateString() : "—";

export default function AdminPage() {
  const { isLoading, isAdmin, token, userId, adminStatus } = useAuth();
  const router = useRouter();
  useEffect(() => {
    if (!isLoading && !token) router.replace("/login");
  }, [isLoading, token, router]);

  if (isLoading || !token) return <p className="p-8">Checking access…</p>;
  if (!isAdmin) {
    const reason = adminStatus === "disabled"
      ? "The server has not been configured for administration. Contact the site owner to finish setup."
      : adminStatus === "user"
        ? "This account does not have the admin role. Sign in with an administrator account."
        : "We couldn’t verify your access. Refresh this page to try again.";
    return (
      <main className="mx-auto max-w-lg px-6 py-24">
        <h1 className="text-2xl font-bold">Admin access unavailable</h1>
        <p className="my-4 text-slate-600">{reason} No paid subscription is required for admin access.</p>
        <Link className="text-teal-700 underline" href="/">Back to home</Link>
      </main>
    );
  }
  return <Directory key={userId} token={token} userId={userId} />;
}

function Directory({ token, userId }: { token: string; userId: string }) {
  const cache = useQueryClient();
  const { refreshUser } = useAuth();
  const [search, setSearch] = useState("");
  const [q, setQ] = useState("");
  const [active, setActive] = useState("");
  const [page, setPage] = useState(1);
  useEffect(() => {
    const timer = setTimeout(() => { setQ(search.trim()); setPage(1); }, 300);
    return () => clearTimeout(timer);
  }, [search]);

  async function request<T,>(path: string, change?: boolean): Promise<T> {
    const response = await fetch(base + "/api/admin/" + path, {
      method: change === undefined ? "GET" : "PATCH",
      headers: { Authorization: "Bearer " + token, "Content-Type": "application/json" },
      body: change === undefined ? undefined : JSON.stringify({ is_active: change }),
      cache: "no-store",
    });
    if (response.status === 401 || response.status === 403) await refreshUser();
    if (!response.ok) {
      const data = await response.json().catch(() => ({}));
      throw new Error(typeof data.detail === "string" ? data.detail : "Unable to load account data.");
    }
    return response.json();
  }

  const options = { retry: false, gcTime: 0, staleTime: 0 };
  const key = ["admin", userId];
  const stats = useQuery({ ...options, queryKey: [...key, "stats"], queryFn: () => request<Stats>("stats") });
  const params = new URLSearchParams({ q, page: String(page) });
  if (active) params.set("active", active);
  const list = useQuery({
    ...options, queryKey: [...key, "users", q, active, page],
    queryFn: () => request<{ users: Account[]; total: number }>("users?" + params),
  });
  const refresh = () => cache.invalidateQueries({ queryKey: key });
  const change = useMutation({
    mutationFn: (user: Account) => request("users/" + user.id + "/status", !user.is_active),
    onSuccess: async () => {
      if (active && page > 1 && list.data?.users.length === 1) setPage(page - 1);
      await refresh();
    },
  });
  const error = change.error || stats.error || list.error;
  const pages = Math.max(1, Math.ceil((list.data?.total || 0) / 20));

  return (
    <div className="min-h-screen bg-slate-50 text-slate-900">
      <Header />
      <main className="mx-auto max-w-7xl px-5 py-8">
        <Link href="/" className="inline-flex items-center gap-2 text-sm text-slate-600">
          <ArrowLeft size={16} /> Home
        </Link>
        <div className="my-6 flex items-center justify-between">
          <h1 className="text-3xl font-bold tracking-tight">Admin panel</h1>
          <button className={button} onClick={() => { change.reset(); refresh(); }} disabled={change.isPending}>
            <RefreshCw className="mr-2 inline" size={15} />Refresh
          </button>
        </div>
        {stats.data?.test_mode && (
          <p className="mb-5 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-sm text-amber-950">
            <strong>Local test mode.</strong> These are sample accounts. Changes reset when the backend restarts.
          </p>
        )}
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-6">
          {Object.entries(labels).map(([id, label]) => (
            <div key={id} className="rounded-xl border bg-white p-4 shadow-sm">
              <p className="text-sm text-slate-600">{label}</p>
              <p className={"mt-2 text-3xl font-semibold " + (id === "active" ? "text-teal-700" : id === "deactivated" ? "text-rose-700" : "")}>
                {stats.data?.[id]?.toLocaleString() ?? "—"}
              </p>
            </div>
          ))}
        </div>
        <p className="mt-3 text-sm text-slate-500">Active accounts can sign in. Subscription status is tracked separately.</p>
        {error && <p role="alert" className="mt-4 rounded-lg bg-rose-50 p-4 text-rose-800">{error.message}</p>}
        <section className="mt-7 rounded-xl border bg-white shadow-sm">
          <div className="flex flex-wrap items-center gap-3 p-5">
            <h2 className="mr-auto text-xl font-semibold">Users {list.data && "(" + list.data.total + ")"}</h2>
            <label className="flex items-center gap-2 rounded-lg border px-3 py-2">
              <Search size={16} className="text-slate-400" />
              <input aria-label="Search by email" className="w-44 text-sm" placeholder="Search by email" type="search"
                maxLength={254} value={search} onChange={e => setSearch(e.target.value)} />
            </label>
            <select aria-label="Account status" className={button} value={active}
              onChange={e => { setActive(e.target.value); setPage(1); }}>
              <option value="">All statuses</option><option value="true">Active</option><option value="false">Deactivated</option>
            </select>
          </div>
          <div className="overflow-x-auto">
            <table className="w-full whitespace-nowrap text-left text-sm">
              <thead className="bg-slate-50 text-slate-600">
                <tr>{["Email", "Plan", "Registered", "Last login", "Status", "Action"].map(h =>
                  <th key={h} className="px-5 py-3 font-medium">{h}</th>)}</tr>
              </thead>
              <tbody>
                {list.data?.users.map(user => {
                  const paid = user.subscription_status === "active" && Date.parse(user.subscription_end) > Date.now();
                  const action = user.is_active ? "Deactivate" : "Activate";
                  return (
                    <tr key={user.id} className="border-t [&>td]:px-5 [&>td]:py-4">
                      <td className="font-medium">{user.email}</td>
                      <td>{paid ? user.subscription_plan || "Paid" : "Free"}</td>
                      <td>{date(user.created_at)}</td><td title={user.last_login || "No recorded login"}>{date(user.last_login)}</td>
                      <td><span className={"rounded-full px-3 py-1 text-xs font-medium " + (user.is_active ? "bg-teal-50 text-teal-800" : "bg-rose-50 text-rose-800")}>
                        {user.is_active ? "Active" : "Deactivated"}
                      </span></td>
                      <td>{user.role === "admin" ? <span><ShieldCheck className="inline" size={16} /> Admin</span> :
                        <button className={button} disabled={change.isPending} onClick={() => {
                          if (window.confirm(action + " " + user.email + "?")) change.mutate(user);
                        }}>{action}</button>}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
          {list.isLoading && <p className="p-6 text-center">Loading users…</p>}
          {list.data?.total === 0 && <p className="p-6 text-center">No matching accounts.</p>}
          <div className="flex items-center justify-end gap-3 border-t p-4 text-sm">
            <button className={button} disabled={page === 1} onClick={() => setPage(page - 1)}>Previous</button>
            Page {page} of {pages}
            <button className={button} disabled={page >= pages} onClick={() => setPage(page + 1)}>Next</button>
          </div>
        </section>
      </main>
    </div>
  );
}
