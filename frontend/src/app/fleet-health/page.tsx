"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AlertTriangle, CheckCircle2, Gauge, ShieldAlert } from "lucide-react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Card, KpiCard, PageHeader, SeverityBadge } from "@/components/ui";

export default function FleetHealthPage() {
  const { filters } = useAuth();
  const [selectedTier, setSelectedTier] = useState<string>("all");
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    const params = new URLSearchParams();
    if (selectedTier !== "all") params.set("risk_category", selectedTier);
    if (filters.model !== "all") params.set("model", filters.model);
    apiFetch(`/api/fleet-health?${params.toString()}`).then(setData).catch(() => {});
  }, [selectedTier, filters.model]);

  if (!data) return <div className="py-12 text-center text-sm text-slate-400">Loading fleet health telemetry...</div>;

  const s = data.summary;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Fleet Health Monitoring"
        description="Click any health classification tier below to drill down into the underlying vehicles."
      />

      {/* Clickable Health Tiers */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <button onClick={() => setSelectedTier("all")} className="text-left">
          <KpiCard label="Total Fleet" value={s.total_fleet.toLocaleString()} subtitle="Click to show all" icon={<Gauge className="h-4 w-4" />} tone="cyan" />
        </button>
        <button onClick={() => setSelectedTier("Healthy")} className="text-left">
          <KpiCard label="Healthy" value={s.healthy.toLocaleString()} subtitle="Score ≥ 70" icon={<CheckCircle2 className="h-4 w-4" />} tone="emerald" />
        </button>
        <button onClick={() => setSelectedTier("Moderate Risk")} className="text-left">
          <KpiCard label="Moderate Risk" value={s.moderate_risk.toLocaleString()} subtitle="Monitor trend" icon={<Gauge className="h-4 w-4" />} tone="cyan" />
        </button>
        <button onClick={() => setSelectedTier("High Risk")} className="text-left">
          <KpiCard label="High Risk" value={s.high_risk.toLocaleString()} subtitle="Preventive service" icon={<AlertTriangle className="h-4 w-4" />} tone="amber" />
        </button>
        <button onClick={() => setSelectedTier("Critical")} className="text-left">
          <KpiCard label="Critical" value={s.critical.toLocaleString()} subtitle="Immediate action" icon={<ShieldAlert className="h-4 w-4" />} tone="rose" />
        </button>
      </div>

      {/* Model-wise & Dealer-wise Risk */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-sm font-semibold text-white">Model-Wise Risk Breakdown</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.model_wise_risk}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="model" stroke="#64748B" fontSize={11} />
                <YAxis stroke="#64748B" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
                <Legend />
                <Bar dataKey="Healthy" stackId="a" fill="#10B981" />
                <Bar dataKey="Moderate Risk" stackId="a" fill="#06B6D4" />
                <Bar dataKey="High Risk" stackId="a" fill="#F59E0B" />
                <Bar dataKey="Critical" stackId="a" fill="#F43F5E" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 text-sm font-semibold text-white">Top Dealers by At-Risk Vehicles</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.dealer_wise_risk}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="dealer_id" stroke="#64748B" fontSize={10} />
                <YAxis stroke="#64748B" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
                <Bar dataKey="at_risk_count" name="At-Risk Vehicles" fill="#F59E0B" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Drill-down Vehicles Table */}
      <Card>
        <div className="mb-3 flex items-center justify-between">
          <h2 className="text-sm font-semibold text-white">
            Vehicle Health Records — Filter: <span className="text-cyan-400">{selectedTier}</span>
          </h2>
          {selectedTier !== "all" && (
            <button onClick={() => setSelectedTier("all")} className="text-xs text-cyan-400 hover:underline">
              Clear filter
            </button>
          )}
        </div>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2.5">Vehicle ID</th>
                <th className="py-2.5">Model / Variant</th>
                <th className="py-2.5">Dealer</th>
                <th className="py-2.5">Health Score</th>
                <th className="py-2.5">Failure Prob</th>
                <th className="py-2.5">Risk Tier</th>
                <th className="py-2.5">Prone Component</th>
                <th className="py-2.5">Recommended Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {data.vehicles.map((v: any) => (
                <tr key={v.vehicle_id} className="hover:bg-slate-800/30">
                  <td className="py-2.5 font-mono font-medium text-cyan-400">
                    <Link href={`/vehicles?id=${v.vehicle_id}`} className="hover:underline">
                      {v.vehicle_id}
                    </Link>
                  </td>
                  <td className="py-2.5 text-white">{v.model} {v.variant}</td>
                  <td className="py-2.5 text-slate-300">{v.dealer_id}</td>
                  <td className="py-2.5 tabular-nums text-white">{v.health_score}</td>
                  <td className="py-2.5 tabular-nums text-amber-300">{(v.failure_probability * 100).toFixed(1)}%</td>
                  <td className="py-2.5"><SeverityBadge level={v.risk_category} /></td>
                  <td className="py-2.5 text-slate-300">{v.predicted_component}</td>
                  <td className="py-2.5 text-slate-400 max-w-xs truncate">{v.recommended_action}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
