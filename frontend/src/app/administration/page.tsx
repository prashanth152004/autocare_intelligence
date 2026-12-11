"use client";

import React, { useEffect, useState } from "react";
import { Shield, UserPlus } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Button, Card, PageHeader, SeverityBadge } from "@/components/ui";

export default function AdministrationPage() {
  const { user } = useAuth();
  const [users, setUsers] = useState<any[]>([]);
  const [notifications, setNotifications] = useState<any[]>([]);
  const [form, setForm] = useState({
    username: "",
    email: "",
    full_name: "",
    password: "",
    role: "analyst",
    dealer_id: "",
  });
  const [msg, setMsg] = useState("");

  const loadData = () => {
    apiFetch("/api/admin/notifications").then((r) => setNotifications(r.items || [])).catch(() => {});
    if (user?.role === "admin") {
      apiFetch("/api/admin/users").then(setUsers).catch(() => {});
    }
  };

  useEffect(() => {
    loadData();
  }, [user]);

  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setMsg("");
    try {
      await apiFetch("/api/admin/users", {
        method: "POST",
        body: JSON.stringify({ ...form, dealer_id: form.dealer_id || null }),
      });
      setMsg(`Created user ${form.username}`);
      setForm({ username: "", email: "", full_name: "", password: "", role: "analyst", dealer_id: "" });
      loadData();
    } catch (err: any) {
      setMsg(err.message);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="User & Role Administration"
        description="RBAC user management (Admin only) and multi-channel notification delivery audit logs."
      />

      {user?.role !== "admin" ? (
        <Card className="border-amber-500/30">
          <div className="flex items-center gap-2 text-sm text-amber-300">
            <Shield className="h-4 w-4" />
            <span>User management requires the <strong>admin</strong> role. Current role: <strong>{user?.role}</strong>.</span>
          </div>
        </Card>
      ) : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <Card>
            <h2 className="mb-3 text-sm font-semibold text-white">Create Platform User</h2>
            <form onSubmit={handleCreateUser} className="space-y-3 text-xs">
              <input placeholder="Username" value={form.username} onChange={(e) => setForm({ ...form, username: e.target.value })} className="w-full rounded border border-slate-700 bg-navy-950 px-3 py-2 text-white" required />
              <input placeholder="Email" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} className="w-full rounded border border-slate-700 bg-navy-950 px-3 py-2 text-white" required />
              <input placeholder="Full Name" value={form.full_name} onChange={(e) => setForm({ ...form, full_name: e.target.value })} className="w-full rounded border border-slate-700 bg-navy-950 px-3 py-2 text-white" required />
              <input placeholder="Password (min 8 chars)" type="password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} className="w-full rounded border border-slate-700 bg-navy-950 px-3 py-2 text-white" required />
              <select value={form.role} onChange={(e) => setForm({ ...form, role: e.target.value })} className="w-full rounded border border-slate-700 bg-navy-950 px-3 py-2 text-white">
                <option value="admin">admin</option>
                <option value="dealer_manager">dealer_manager</option>
                <option value="service_engineer">service_engineer</option>
                <option value="analyst">analyst</option>
              </select>
              <input placeholder="Dealer ID (optional, e.g. DLR-001)" value={form.dealer_id} onChange={(e) => setForm({ ...form, dealer_id: e.target.value })} className="w-full rounded border border-slate-700 bg-navy-950 px-3 py-2 text-white" />
              {msg && <p className="text-cyan-300">{msg}</p>}
              <Button type="submit" className="w-full"><UserPlus className="h-3.5 w-3.5" /> Add User</Button>
            </form>
          </Card>

          <Card className="lg:col-span-2">
            <h2 className="mb-3 text-sm font-semibold text-white">Registered Users ({users.length})</h2>
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-800 text-slate-400">
                  <tr>
                    <th className="py-2">Username</th>
                    <th className="py-2">Full Name</th>
                    <th className="py-2">Role</th>
                    <th className="py-2">Dealer Scope</th>
                    <th className="py-2">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800/60">
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td className="py-2 font-mono text-cyan-400">{u.username}</td>
                      <td className="py-2 text-white">{u.full_name}</td>
                      <td className="py-2 text-slate-300">{u.role}</td>
                      <td className="py-2 text-slate-400">{u.dealer_id || "Global"}</td>
                      <td className="py-2"><SeverityBadge level={u.is_active ? "Healthy" : "Critical"} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Card>
        </div>
      )}

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Notification Delivery Audit Log (SMTP / Slack / Teams)</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">Channel</th>
                <th className="py-2">Alert ID</th>
                <th className="py-2">Status</th>
                <th className="py-2">Summary</th>
                <th className="py-2">Detail</th>
                <th className="py-2">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {notifications.map((n) => (
                <tr key={n.id}>
                  <td className="py-2 font-mono uppercase text-cyan-400">{n.channel}</td>
                  <td className="py-2 font-mono text-slate-300">{n.alert_id || "TEST"}</td>
                  <td className="py-2"><SeverityBadge level={n.status === "SENT" ? "Healthy" : "Medium"} /></td>
                  <td className="py-2 text-slate-300 max-w-sm truncate">{n.payload_summary}</td>
                  <td className="py-2 text-slate-400">{n.error_message || "Delivered"}</td>
                  <td className="py-2 text-slate-500">{n.sent_at}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
