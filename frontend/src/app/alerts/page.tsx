"use client";

import React, { useEffect, useState } from "react";
import { Bell, CheckCircle, Play, Send, ShieldAlert, UserPlus } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Button, Card, KpiCard, PageHeader, SeverityBadge } from "@/components/ui";

export default function AlertsPage() {
  const [statusFilter, setStatusFilter] = useState("all");
  const [data, setData] = useState<any>(null);
  const [historyModal, setHistoryModal] = useState<{ alertId: string; history: any[] } | null>(null);
  const [banner, setBanner] = useState("");

  const loadAlerts = () => {
    apiFetch(`/api/alerts?status=${statusFilter}&limit=100`).then(setData).catch(() => {});
  };

  useEffect(() => {
    loadAlerts();
  }, [statusFilter]);

  const evaluateRules = async () => {
    const res = await apiFetch("/api/alerts/evaluate", { method: "POST" });
    setBanner(`Decision engine evaluated 4 rules: ${res.summary.total_alerts_created} new alerts created.`);
    loadAlerts();
  };

  const testNotification = async () => {
    const res = await apiFetch("/api/alerts/test-notification", { method: "POST" });
    const summary = res.results.map((r: any) => `${r.channel}: ${r.status}`).join(" | ");
    setBanner(`Notification test dispatched — ${summary}`);
  };

  const actOnAlert = async (alertId: string, action: "acknowledge" | "resolve" | "assign") => {
    const body = action === "assign" ? { owner: "service_engineer", notes: "Assigned via Alert Center" } : {};
    await apiFetch(`/api/alerts/${alertId}/${action}`, { method: "POST", body: JSON.stringify(body) });
    loadAlerts();
  };

  const viewHistory = async (alertId: string) => {
    const res = await apiFetch(`/api/alerts/${alertId}/history`);
    setHistoryModal({ alertId, history: res.history || [] });
  };

  if (!data) return <div className="py-12 text-center text-sm text-slate-400">Loading alerts & decision engine...</div>;

  const c = data.counts;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Alerts & Business Decision Automation"
        description="4 automated decision rules (Failure Risk, Warranty Spike, Parts Shortage, Critical DTC Service Case) with audit trail."
        actions={
          <>
            <Button variant="secondary" onClick={testNotification}>
              <Send className="h-3.5 w-3.5" /> Test Notifications
            </Button>
            <Button onClick={evaluateRules}>
              <Play className="h-3.5 w-3.5" /> Run Decision Engine
            </Button>
          </>
        }
      />

      {banner && (
        <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200">
          {banner}
        </div>
      )}

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Open Alerts" value={c.open} icon={<Bell className="h-4 w-4" />} tone="amber" />
        <KpiCard label="Acknowledged" value={c.acknowledged} icon={<CheckCircle className="h-4 w-4" />} tone="cyan" />
        <KpiCard label="Resolved" value={c.resolved} icon={<CheckCircle className="h-4 w-4" />} tone="emerald" />
        <KpiCard label="Critical Active" value={c.critical_active} icon={<ShieldAlert className="h-4 w-4" />} tone="rose" />
      </div>

      {historyModal && (
        <Card className="border-cyan-500/30">
          <div className="mb-3 flex items-center justify-between">
            <h3 className="text-sm font-semibold text-white">Audit History — {historyModal.alertId}</h3>
            <button onClick={() => setHistoryModal(null)} className="text-xs text-slate-400 hover:text-white">Close</button>
          </div>
          <div className="space-y-2">
            {historyModal.history.map((h: any) => (
              <div key={h.id} className="flex items-center justify-between rounded border border-slate-800 bg-navy-950 px-3 py-2 text-xs">
                <div>
                  <span className="font-semibold text-cyan-400">{h.action}</span> by <span className="text-white">{h.actor}</span> —{" "}
                  <span className="text-slate-400">{h.notes}</span>
                </div>
                <span className="text-[11px] text-slate-500">{h.created_at}</span>
              </div>
            ))}
          </div>
        </Card>
      )}

      <Card>
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">Persisted Alerts Queue</h2>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-xs text-white"
          >
            <option value="all">All Statuses</option>
            <option value="Open">Open</option>
            <option value="Acknowledged">Acknowledged</option>
            <option value="Assigned">Assigned</option>
            <option value="Resolved">Resolved</option>
          </select>
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">Alert ID</th>
                <th className="py-2">Rule</th>
                <th className="py-2">Severity</th>
                <th className="py-2">Status</th>
                <th className="py-2">Reference</th>
                <th className="py-2">Trigger Reason</th>
                <th className="py-2">Owner</th>
                <th className="py-2 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {data.items.map((a: any) => (
                <tr key={a.alert_id}>
                  <td className="py-2.5 font-mono text-cyan-400">{a.alert_id}</td>
                  <td className="py-2.5 text-slate-300">{a.rule_name}</td>
                  <td className="py-2.5"><SeverityBadge level={a.severity} /></td>
                  <td className="py-2.5"><SeverityBadge level={a.status} /></td>
                  <td className="py-2.5 font-mono text-slate-300">{a.vehicle_id || a.dealer_id || a.component || "Fleet"}</td>
                  <td className="py-2.5 max-w-md text-slate-300">{a.trigger_reason}</td>
                  <td className="py-2.5 text-slate-400">{a.owner || "—"}</td>
                  <td className="py-2.5 text-right">
                    <div className="flex justify-end gap-1.5">
                      {a.status === "Open" && (
                        <button onClick={() => actOnAlert(a.alert_id, "acknowledge")} className="rounded bg-cyan-500/20 px-2 py-1 text-[11px] text-cyan-300 hover:bg-cyan-500/30">
                          Ack
                        </button>
                      )}
                      {a.status !== "Resolved" && (
                        <>
                          <button onClick={() => actOnAlert(a.alert_id, "assign")} className="rounded bg-slate-800 px-2 py-1 text-[11px] text-slate-200 hover:bg-slate-700">
                            <UserPlus className="inline h-3 w-3" />
                          </button>
                          <button onClick={() => actOnAlert(a.alert_id, "resolve")} className="rounded bg-emerald-500/20 px-2 py-1 text-[11px] text-emerald-300 hover:bg-emerald-500/30">
                            Resolve
                          </button>
                        </>
                      )}
                      <button onClick={() => viewHistory(a.alert_id)} className="rounded bg-slate-800 px-2 py-1 text-[11px] text-slate-300 hover:bg-slate-700">
                        History
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
