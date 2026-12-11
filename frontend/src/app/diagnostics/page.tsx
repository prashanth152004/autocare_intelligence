"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, Wrench } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch } from "@/lib/api";
import { Card, KpiCard, PageHeader, SeverityBadge } from "@/components/ui";

export default function DiagnosticsPage() {
  const [severity, setSeverity] = useState("all");
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    apiFetch(`/api/diagnostics?severity=${severity}`).then(setData).catch(() => {});
  }, [severity]);

  if (!data) return <div className="py-12 text-center text-sm text-slate-400">Loading diagnostic trouble codes...</div>;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Vehicle Diagnostics & Service Cases"
        description="OBD/DTC fault code distribution, component failure severity, and Rule 4 automated service cases."
        actions={
          <select
            value={severity}
            onChange={(e) => setSeverity(e.target.value)}
            className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-xs text-white"
          >
            <option value="all">All Severities</option>
            <option value="Critical">Critical</option>
            <option value="High">High</option>
            <option value="Medium">Medium</option>
            <option value="Low">Low</option>
          </select>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Total Diagnostics" value={data.total_diagnostics.toLocaleString()} icon={<AlertTriangle className="h-4 w-4" />} tone="cyan" />
        {(data.severity_distribution || []).slice(0, 3).map((s: any) => (
          <KpiCard
            key={s.severity}
            label={`${s.severity} Faults`}
            value={s.count.toLocaleString()}
            icon={<Wrench className="h-4 w-4" />}
            tone={s.severity === "Critical" ? "rose" : s.severity === "High" ? "amber" : "cyan"}
          />
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-sm font-semibold text-white">Component Failure Frequency</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.component_failures} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis type="number" stroke="#64748B" fontSize={11} />
                <YAxis dataKey="component" type="category" width={150} stroke="#94A3B8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
                <Bar dataKey="count" fill="#F59E0B" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 text-sm font-semibold text-white">Auto-Created Service Cases (Rule 4)</h2>
          <div className="max-h-64 space-y-2 overflow-y-auto">
            {data.service_cases.map((c: any) => (
              <div key={c.case_id} className="rounded-lg border border-slate-800 bg-navy-950 p-3 text-xs">
                <div className="flex items-center justify-between">
                  <span className="font-mono font-semibold text-cyan-400">
                    {c.case_id} • <Link href={`/vehicles?id=${c.vehicle_id}`} className="hover:underline">{c.vehicle_id}</Link>
                  </span>
                  <SeverityBadge level={c.priority} />
                </div>
                <p className="mt-1 text-slate-300">{c.recommended_action}</p>
                <div className="mt-1 text-[11px] text-slate-500">Dealer: {c.dealer_id} | Status: {c.status}</div>
              </div>
            ))}
          </div>
        </Card>
      </div>

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Recent Diagnostic Events</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">Diagnostic ID</th>
                <th className="py-2">Vehicle</th>
                <th className="py-2">DTC Code</th>
                <th className="py-2">Component</th>
                <th className="py-2">Severity</th>
                <th className="py-2">Description</th>
                <th className="py-2">Timestamp</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {data.recent_events.map((e: any) => (
                <tr key={e.diagnostic_id}>
                  <td className="py-2 font-mono text-slate-300">{e.diagnostic_id}</td>
                  <td className="py-2 font-mono text-cyan-400">
                    <Link href={`/vehicles?id=${e.vehicle_id}`} className="hover:underline">{e.vehicle_id}</Link>
                  </td>
                  <td className="py-2 font-mono text-white">{e.code}</td>
                  <td className="py-2 text-slate-300">{e.component}</td>
                  <td className="py-2"><SeverityBadge level={e.severity} /></td>
                  <td className="py-2 text-slate-400">{e.description}</td>
                  <td className="py-2 text-slate-500">{e.timestamp}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
