"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AlertOctagon, DollarSign, ShieldAlert } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch } from "@/lib/api";
import { Button, Card, KpiCard, PageHeader, SeverityBadge } from "@/components/ui";

export default function WarrantyAnalyticsPage() {
  const [anomalyOnly, setAnomalyOnly] = useState(false);
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    apiFetch(`/api/warranty?anomaly_only=${anomalyOnly}`).then(setData).catch(() => {});
  }, [anomalyOnly]);

  if (!data) return <div className="py-12 text-center text-sm text-slate-400">Loading warranty claims & anomaly detection...</div>;

  const s = data.summary;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Warranty Cost & Anomaly Analytics"
        description="KPI 2 + Model D: Warranty expenditure by component & model, trend monitoring, and statistical/ML anomaly detection."
        actions={
          <Button variant={anomalyOnly ? "danger" : "secondary"} onClick={() => setAnomalyOnly((v) => !v)}>
            {anomalyOnly ? "Showing Anomalies Only" : "Filter Anomalous Claims"}
          </Button>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Total Claims" value={s.total_claims.toLocaleString()} icon={<ShieldAlert className="h-4 w-4" />} tone="cyan" />
        <KpiCard label="Total Warranty Spend" value={`$${(s.total_warranty_usd / 1e6).toFixed(2)}M`} subtitle={`Avg $${s.avg_claim_usd}/claim`} icon={<DollarSign className="h-4 w-4" />} tone="amber" />
        <KpiCard label="Anomalous Claims" value={s.anomalous_claims.toLocaleString()} subtitle="Model D flagged" icon={<AlertOctagon className="h-4 w-4" />} tone="rose" />
        <KpiCard label="Anomaly Exposure" value={`$${s.anomaly_spend_usd.toLocaleString()}`} icon={<DollarSign className="h-4 w-4" />} tone="rose" />
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-sm font-semibold text-white">Warranty Expenditure by Component</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_component} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis type="number" stroke="#64748B" fontSize={11} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                <YAxis dataKey="component" type="category" width={150} stroke="#94A3B8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
                <Bar dataKey="total_amount" name="Spend ($)" fill="#F43F5E" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 text-sm font-semibold text-white">Monthly Warranty Spend & Anomaly Spike</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.monthly_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="month" stroke="#64748B" fontSize={11} />
                <YAxis stroke="#64748B" fontSize={11} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
                <Line type="monotone" dataKey="amount" name="Warranty Spend ($)" stroke="#F59E0B" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">High-Cost & Anomalous Warranty Claims</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">Claim ID</th>
                <th className="py-2">Vehicle</th>
                <th className="py-2">Dealer</th>
                <th className="py-2">Component</th>
                <th className="py-2">Date</th>
                <th className="py-2">Amount</th>
                <th className="py-2">Anomaly Flag</th>
                <th className="py-2">Reason</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {data.high_cost_and_anomalies.map((c: any) => (
                <tr key={c.claim_id}>
                  <td className="py-2 font-mono text-slate-300">{c.claim_id}</td>
                  <td className="py-2 font-mono text-cyan-400">
                    <Link href={`/vehicles?id=${c.vehicle_id}`} className="hover:underline">{c.vehicle_id}</Link>
                  </td>
                  <td className="py-2 text-slate-300">{c.dealer_id}</td>
                  <td className="py-2 text-white">{c.component}</td>
                  <td className="py-2 text-slate-400">{c.claim_date}</td>
                  <td className="py-2 tabular-nums font-semibold text-amber-300">${c.amount.toLocaleString()}</td>
                  <td className="py-2"><SeverityBadge level={c.is_anomaly ? "Critical" : "Healthy"} /></td>
                  <td className="py-2 text-slate-400">{c.anomaly_reason || "Within baseline"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
