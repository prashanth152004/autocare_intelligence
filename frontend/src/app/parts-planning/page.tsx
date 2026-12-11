"use client";

import React, { useEffect, useState } from "react";
import { AlertTriangle, Boxes, Package, TrendingUp } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch } from "@/lib/api";
import { Button, Card, KpiCard, PageHeader, SeverityBadge } from "@/components/ui";

export default function PartsPlanningPage() {
  const [lowOnly, setLowOnly] = useState(false);
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    apiFetch(`/api/parts-risk?low_stock_only=${lowOnly}`).then(setData).catch(() => {});
  }, [lowOnly]);

  if (!data) return <div className="py-12 text-center text-sm text-slate-400">Loading spare parts inventory...</div>;

  const s = data.summary;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Spare Parts Inventory & Replenishment Planning"
        description="KPI 5: Dealer inventory levels, shortage risk detection, lead times, and automated reorder quantities."
        actions={
          <Button variant={lowOnly ? "danger" : "secondary"} onClick={() => setLowOnly((v) => !v)}>
            {lowOnly ? "Showing Low Stock Only" : "Filter Low Stock SKUs"}
          </Button>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Tracked Dealer SKUs" value={s.total_skus.toLocaleString()} icon={<Boxes className="h-4 w-4" />} tone="cyan" />
        <KpiCard label="Total Units in Stock" value={s.total_stock_units.toLocaleString()} icon={<Package className="h-4 w-4" />} tone="emerald" />
        <KpiCard label="Est. Monthly Demand" value={s.total_monthly_demand.toLocaleString()} icon={<TrendingUp className="h-4 w-4" />} tone="amber" />
        <KpiCard label="Low-Stock Alerts" value={s.low_stock_count} subtitle="Below reorder threshold" icon={<AlertTriangle className="h-4 w-4" />} tone="rose" />
      </div>

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Stock on Hand vs Monthly Demand by Component</h2>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.by_component}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
              <XAxis dataKey="component" stroke="#64748B" fontSize={10} />
              <YAxis stroke="#64748B" fontSize={11} />
              <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
              <Legend />
              <Bar dataKey="stock" name="Stock On Hand" fill="#10B981" />
              <Bar dataKey="demand" name="Est. Monthly Demand" fill="#F59E0B" />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Dealer Parts Shortage & Replenishment Schedule</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">Part ID</th>
                <th className="py-2">Part Name</th>
                <th className="py-2">Dealer</th>
                <th className="py-2">Stock</th>
                <th className="py-2">Reorder Threshold</th>
                <th className="py-2">Monthly Demand</th>
                <th className="py-2">Days Supply</th>
                <th className="py-2">Lead Time</th>
                <th className="py-2">Recommended Order</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {data.items.map((p: any) => (
                <tr key={p.part_id}>
                  <td className="py-2 font-mono text-slate-300">{p.part_id}</td>
                  <td className="py-2 text-white">{p.part_name}</td>
                  <td className="py-2 font-mono text-cyan-400">{p.dealer_id}</td>
                  <td className="py-2 tabular-nums font-semibold text-white">{p.stock}</td>
                  <td className="py-2 tabular-nums text-slate-400">{p.reorder_threshold}</td>
                  <td className="py-2 tabular-nums text-slate-300">{p.estimated_monthly_demand}</td>
                  <td className="py-2 tabular-nums text-slate-300">{p.days_of_supply}d</td>
                  <td className="py-2 tabular-nums text-slate-400">{p.lead_time}d</td>
                  <td className="py-2 tabular-nums font-semibold text-amber-300">
                    {p.recommended_order_qty > 0 ? `+${p.recommended_order_qty} units` : "—"}
                  </td>
                  <td className="py-2"><SeverityBadge level={p.is_low_stock ? "Critical" : "Healthy"} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
