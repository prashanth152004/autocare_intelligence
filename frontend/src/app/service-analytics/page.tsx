"use client";

import React, { useEffect, useState } from "react";
import { Clock, DollarSign, Repeat, Wrench } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Card, KpiCard, PageHeader } from "@/components/ui";

export default function ServiceAnalyticsPage() {
  const { filters } = useAuth();
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    const params = new URLSearchParams();
    if (filters.model !== "all") params.set("model", filters.model);
    apiFetch(`/api/service-analytics?${params.toString()}`).then(setData).catch(() => {});
  }, [filters.model]);

  if (!data) return <div className="py-12 text-center text-sm text-slate-400">Loading service analytics...</div>;

  const s = data.summary;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Service Frequency & Operations Analytics"
        description="KPI 1: Service visits over time, model-wise frequency, repeat service rate, and common service issues."
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <KpiCard label="Total Service Visits" value={s.total_visits.toLocaleString()} icon={<Wrench className="h-4 w-4" />} tone="cyan" />
        <KpiCard label="Avg Services / Vehicle" value={s.avg_services_per_vehicle} icon={<Wrench className="h-4 w-4" />} tone="emerald" />
        <KpiCard label="Avg Service Cost" value={`$${s.avg_service_cost}`} icon={<DollarSign className="h-4 w-4" />} tone="amber" />
        <KpiCard label="Repeat Service Rate" value={`${s.repeat_service_rate_pct}%`} icon={<Repeat className="h-4 w-4" />} tone="rose" />
        <KpiCard label="Avg Turnaround" value={`${s.avg_turnaround_hours} hrs`} icon={<Clock className="h-4 w-4" />} tone="cyan" />
      </div>

      <Card className="border-cyan-500/20">
        <div className="text-xs font-semibold uppercase tracking-wider text-cyan-400">Actionable Business Insight</div>
        <p className="mt-1 text-sm text-slate-200">{data.insight}</p>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-sm font-semibold text-white">Service Visits Over Time</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <LineChart data={data.monthly_trends}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="month" stroke="#64748B" fontSize={11} />
                <YAxis stroke="#64748B" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
                <Line type="monotone" dataKey="visits" name="Visits" stroke="#06B6D4" strokeWidth={2} />
                <Line type="monotone" dataKey="repeat_visits" name="Repeat Visits" stroke="#F43F5E" strokeWidth={2} />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 text-sm font-semibold text-white">Model-Wise Service Volume</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_model}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="model" stroke="#64748B" fontSize={11} />
                <YAxis stroke="#64748B" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
                <Bar dataKey="visits" name="Total Visits" fill="#06B6D4" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Most Common Service Issues</h2>
        <div className="grid grid-cols-1 gap-2 sm:grid-cols-2">
          {data.common_issues.map((item: any) => (
            <div key={item.issue} className="flex items-center justify-between rounded-lg border border-slate-800 bg-navy-950 px-3 py-2 text-xs">
              <span className="text-slate-200">{item.issue}</span>
              <span className="font-mono font-semibold text-cyan-400">{item.count.toLocaleString()}</span>
            </div>
          ))}
        </div>
      </Card>
    </div>
  );
}
