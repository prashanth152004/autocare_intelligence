"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  Activity,
  AlertTriangle,
  Building2,
  Car,
  DollarSign,
  Gauge,
  Package,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";
import { Button, Card, KpiCard, PageHeader } from "@/components/ui";

const RISK_COLORS: Record<string, string> = {
  Healthy: "#10B981",
  "Moderate Risk": "#06B6D4",
  "High Risk": "#F59E0B",
  Critical: "#F43F5E",
};

export default function OverviewPage() {
  const { filters } = useAuth();
  const [data, setData] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const params = new URLSearchParams();
    if (filters.model !== "all") params.set("model", filters.model);
    if (filters.dealerId !== "all") params.set("dealer_id", filters.dealerId);
    if (filters.dateRange === "30d") params.set("date_from", "2026-11-01");
    if (filters.dateRange === "90d") params.set("date_from", "2026-09-01");

    setLoading(true);
    apiFetch(`/api/dashboard?${params.toString()}`)
      .then(setData)
      .catch(() => {})
      .finally(() => setLoading(false));
  }, [filters]);

  if (loading || !data) {
    return <div className="py-12 text-center text-sm text-slate-400">Loading executive telemetry & warehouse KPIs...</div>;
  }

  const k = data.kpis;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Executive Fleet Overview"
        description="Real-time connected vehicle intelligence, predictive risk posture, warranty spend, and parts demand."
        actions={
          <>
            <Link href="/live-telemetry">
              <Button variant="secondary">
                <Activity className="h-3.5 w-3.5 text-emerald-400" /> Live Telemetry
              </Button>
            </Link>
            <Link href="/alerts">
              <Button>
                <ShieldAlert className="h-3.5 w-3.5" /> Alerts Center
              </Button>
            </Link>
          </>
        }
      />

      {/* 9 Executive KPI Cards */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-5">
        <KpiCard label="Total Vehicles" value={k.total_vehicles.toLocaleString()} subtitle={`${k.active_vehicles.toLocaleString()} active connected`} icon={<Car className="h-4 w-4" />} tone="cyan" />
        <KpiCard label="Avg Health Score" value={`${k.avg_health_score} / 100`} subtitle="ML fleet composite score" icon={<Gauge className="h-4 w-4" />} tone="emerald" />
        <KpiCard label="Vehicles at Risk" value={k.vehicles_at_risk.toLocaleString()} subtitle="High Risk + Critical tiers" icon={<AlertTriangle className="h-4 w-4" />} tone="amber" />
        <KpiCard label="Warranty Spend" value={`$${(k.total_warranty_cost / 1e6).toFixed(2)}M`} subtitle={`$${k.total_warranty_cost.toLocaleString()} total`} icon={<DollarSign className="h-4 w-4" />} tone="rose" />
        <KpiCard label="Critical Alerts" value={k.critical_alerts} subtitle="Active unacknowledged/open" icon={<ShieldAlert className="h-4 w-4" />} tone="rose" />
      </div>

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Active Vehicles" value={k.active_vehicles.toLocaleString()} subtitle={`${((k.active_vehicles / Math.max(1, k.total_vehicles)) * 100).toFixed(1)}% utilization`} icon={<Activity className="h-4 w-4" />} tone="emerald" />
        <KpiCard label="Authorized Dealers" value={k.total_dealers} subtitle="Regional & flagship hubs" icon={<Building2 className="h-4 w-4" />} tone="cyan" />
        <KpiCard label="Service Visits" value={k.total_service_visits.toLocaleString()} subtitle="Persisted service records" icon={<Wrench className="h-4 w-4" />} tone="slate" />
        <KpiCard label="Monthly Parts Demand" value={k.total_parts_demand.toLocaleString()} subtitle="Estimated unit demand" icon={<Package className="h-4 w-4" />} tone="amber" />
      </div>

      {/* Charts */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        <Card className="lg:col-span-2">
          <div className="mb-4 flex items-center justify-between">
            <div>
              <h2 className="text-sm font-semibold text-white">Service Cost vs Warranty Expenditure Trend</h2>
              <p className="text-xs text-slate-400">Monthly persisted warehouse totals (USD)</p>
            </div>
          </div>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <AreaChart data={data.monthly_trends}>
                <defs>
                  <linearGradient id="srvGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#06B6D4" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#06B6D4" stopOpacity={0} />
                  </linearGradient>
                  <linearGradient id="wrnGrad" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#F43F5E" stopOpacity={0.35} />
                    <stop offset="95%" stopColor="#F43F5E" stopOpacity={0} />
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="month" stroke="#64748B" fontSize={11} />
                <YAxis stroke="#64748B" fontSize={11} tickFormatter={(v) => `$${(v / 1000).toFixed(0)}k`} />
                <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
                <Area type="monotone" dataKey="service_cost" name="Service Cost ($)" stroke="#06B6D4" fill="url(#srvGrad)" />
                <Area type="monotone" dataKey="warranty_cost" name="Warranty Cost ($)" stroke="#F43F5E" fill="url(#wrnGrad)" />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <h2 className="text-sm font-semibold text-white">Fleet Risk Distribution</h2>
          <p className="mb-4 text-xs text-slate-400">ML Model A failure-risk classification</p>
          <div className="h-72">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.risk_distribution}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="tier" stroke="#64748B" fontSize={11} />
                <YAxis stroke="#64748B" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
                <Bar dataKey="count" name="Vehicles" radius={[6, 6, 0, 0]}>
                  {data.risk_distribution.map((entry: any) => (
                    <Cell key={entry.tier} fill={RISK_COLORS[entry.tier] || "#06B6D4"} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>
      </div>

      {/* Component Failures */}
      <Card>
        <div className="mb-4 flex items-center justify-between">
          <div>
            <h2 className="text-sm font-semibold text-white">Top Failing Components (Diagnostic Events)</h2>
            <p className="text-xs text-slate-400">Aggregated DTC fault counts across connected fleet</p>
          </div>
          <Link href="/diagnostics" className="text-xs text-cyan-400 hover:underline">
            Explore Diagnostics →
          </Link>
        </div>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.component_failures} layout="vertical" margin={{ left: 30 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
              <XAxis type="number" stroke="#64748B" fontSize={11} />
              <YAxis dataKey="component" type="category" width={160} stroke="#94A3B8" fontSize={11} />
              <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
              <Bar dataKey="count" name="Fault Events" fill="#06B6D4" radius={[0, 6, 6, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>
    </div>
  );
}
