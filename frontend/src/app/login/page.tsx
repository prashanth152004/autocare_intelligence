"use client";

import React, { useState } from "react";
import { BarChart3, Lock, ShieldCheck, UserCheck } from "lucide-react";
import { useAuth } from "@/context/AuthContext";
import { Button, Card } from "@/components/ui";

const DEMO_ACCOUNTS = [
  { label: "Admin", user: "admin", pass: "Admin@AutoCare2026", desc: "Full access, users & pipelines" },
  { label: "Dealer Manager", user: "dealer_mgr", pass: "Dealer@AutoCare2026", desc: "DLR-001 ops & inventory" },
  { label: "Service Engineer", user: "engineer", pass: "Engineer@AutoCare2026", desc: "Diagnostics, ML & service cases" },
  { label: "Lead Analyst", user: "analyst", pass: "Analyst@AutoCare2026", desc: "BI, forecasting & data quality" },
];

export default function LoginPage() {
  const { login } = useAuth();
  const [username, setUsername] = useState("admin");
  const [password, setPassword] = useState("Admin@AutoCare2026");
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await login(username, password);
    } catch (err: any) {
      setError(err.message || "Authentication failed");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="flex min-h-screen items-center justify-center bg-navy-950 px-4">
      <div className="w-full max-w-md space-y-6">
        <div className="text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-xl border border-cyan-500/30 bg-cyan-500/15">
            <BarChart3 className="h-6 w-6 text-cyan-400" />
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-white">AutoCare Intelligence</h1>
          <p className="mt-1 text-sm text-slate-400">
            Connected Vehicle & Predictive Maintenance Platform
          </p>
        </div>

        <Card>
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">Username</label>
              <input
                type="text"
                value={username}
                onChange={(e) => setUsername(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
                required
              />
            </div>
            <div>
              <label className="mb-1.5 block text-xs font-medium text-slate-300">Password</label>
              <input
                type="password"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full rounded-lg border border-slate-700 bg-navy-950 px-3 py-2 text-sm text-white focus:border-cyan-500 focus:outline-none"
                required
              />
            </div>
            {error && (
              <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 px-3 py-2 text-xs text-rose-300">
                {error}
              </div>
            )}
            <Button type="submit" disabled={submitting} className="w-full py-2.5 text-sm">
              <Lock className="h-4 w-4" />
              {submitting ? "Signing in..." : "Sign In to Platform"}
            </Button>
          </form>

          <div className="mt-6 border-t border-slate-800 pt-4">
            <div className="mb-2.5 flex items-center gap-1.5 text-xs font-medium text-slate-400">
              <ShieldCheck className="h-3.5 w-3.5 text-cyan-400" />
              <span>Demo RBAC Accounts (Click to populate)</span>
            </div>
            <div className="grid grid-cols-2 gap-2">
              {DEMO_ACCOUNTS.map((acc) => (
                <button
                  key={acc.user}
                  type="button"
                  onClick={() => {
                    setUsername(acc.user);
                    setPassword(acc.pass);
                  }}
                  className="rounded-lg border border-slate-800 bg-navy-950 p-2 text-left transition-colors hover:border-cyan-500/40"
                >
                  <div className="flex items-center gap-1.5 text-xs font-semibold text-white">
                    <UserCheck className="h-3.5 w-3.5 text-cyan-400" />
                    {acc.label}
                  </div>
                  <div className="mt-0.5 text-[10px] text-slate-400">{acc.desc}</div>
                </button>
              ))}
            </div>
          </div>
        </Card>
      </div>
    </div>
  );
}
