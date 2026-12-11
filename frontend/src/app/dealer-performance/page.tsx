"use client";

import React, { useEffect, useState } from "react";
import { Building2, Star } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch } from "@/lib/api";
import { Card, PageHeader, SeverityBadge } from "@/components/ui";

export default function DealerPerformancePage() {
  const [sortBy, setSortBy] = useState("total_services");
  const [data, setData] = useState<any>(null);
  const [selectedDealer, setSelectedDealer] = useState<any>(null);

  useEffect(() => {
    apiFetch(`/api/dealers?sort_by=${sortBy}&limit=50`).then(setData).catch(() => {});
  }, [sortBy]);

  const loadDealerDetail = (dealerId: string) => {
    apiFetch(`/api/dealers/${dealerId}`).then(setSelectedDealer).catch(() => {});
  };

  if (!data) return <div className="py-12 text-center text-sm text-slate-400">Loading dealer scorecard...</div>;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Dealer Performance & Ranking"
        description="KPI 4: Compare service throughput, turnaround time, repeat visit rate, and warranty exposure across 100 dealers."
        actions={
          <select
            value={sortBy}
            onChange={(e) => setSortBy(e.target.value)}
            className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-xs text-white"
          >
            <option value="total_services">Sort by Total Services</option>
            <option value="avg_turnaround_hours">Sort by Fastest Turnaround</option>
            <option value="repeat_rate_pct">Sort by Lowest Repeat Rate</option>
            <option value="warranty_cost_usd">Sort by Warranty Spend</option>
          </select>
        }
      />

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Top 15 Dealers — Service Volume</h2>
        <div className="h-64">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={data.items.slice(0, 15)}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
              <XAxis dataKey="dealer_id" stroke="#64748B" fontSize={10} />
              <YAxis stroke="#64748B" fontSize={11} />
              <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
              <Bar dataKey="total_services" name="Total Services" fill="#06B6D4" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </Card>

      {selectedDealer && (
        <Card className="border-cyan-500/30">
          <div className="flex items-center justify-between">
            <div>
              <h3 className="text-sm font-semibold text-white">
                {selectedDealer.dealer.dealer_name} ({selectedDealer.dealer.dealer_id})
              </h3>
              <p className="text-xs text-slate-400">
                {selectedDealer.dealer.region} • Tier: {selectedDealer.dealer.tier} • Bays: {selectedDealer.dealer.service_bays} • Assigned Vehicles: {selectedDealer.dealer.assigned_vehicles}
              </p>
            </div>
            <button onClick={() => setSelectedDealer(null)} className="text-xs text-slate-400 hover:text-white">
              Close Detail
            </button>
          </div>
          <div className="mt-4 grid grid-cols-1 gap-4 md:grid-cols-2 text-xs">
            <div>
              <div className="mb-2 font-semibold text-cyan-400">Recent Services</div>
              {selectedDealer.recent_services.slice(0, 5).map((s: any) => (
                <div key={s.service_id} className="flex justify-between border-b border-slate-800 py-1.5">
                  <span>{s.vehicle_id} — {s.component}</span>
                  <span className="text-slate-300">${s.cost} ({s.turnaround_hours}h)</span>
                </div>
              ))}
            </div>
            <div>
              <div className="mb-2 font-semibold text-amber-400">Parts Inventory Snapshot</div>
              {selectedDealer.inventory.slice(0, 5).map((p: any) => (
                <div key={p.part_id} className="flex justify-between border-b border-slate-800 py-1.5">
                  <span>{p.part_name}</span>
                  <span className={p.is_low_stock ? "text-rose-400 font-semibold" : "text-emerald-400"}>
                    {p.stock} / {p.reorder_threshold}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </Card>
      )}

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Dealer Scorecard (Click row to inspect)</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">Rank</th>
                <th className="py-2">Dealer</th>
                <th className="py-2">Region / Tier</th>
                <th className="py-2">Rating</th>
                <th className="py-2">Services</th>
                <th className="py-2">Avg Cost</th>
                <th className="py-2">Avg Turnaround</th>
                <th className="py-2">Repeat Rate</th>
                <th className="py-2">Warranty Spend</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {data.items.map((d: any) => (
                <tr key={d.dealer_id} onClick={() => loadDealerDetail(d.dealer_id)} className="cursor-pointer hover:bg-slate-800/40">
                  <td className="py-2 font-mono text-slate-400">#{d.rank}</td>
                  <td className="py-2 font-medium text-cyan-400">{d.dealer_id} — {d.dealer_name}</td>
                  <td className="py-2 text-slate-300">{d.city} ({d.tier})</td>
                  <td className="py-2 text-amber-300 flex items-center gap-1"><Star className="h-3 w-3" /> {d.rating}</td>
                  <td className="py-2 tabular-nums text-white">{d.total_services}</td>
                  <td className="py-2 tabular-nums text-slate-300">${d.avg_service_cost}</td>
                  <td className="py-2 tabular-nums text-slate-300">{d.avg_turnaround_hours}h</td>
                  <td className="py-2"><SeverityBadge level={d.repeat_rate_pct > 15 ? "High" : "Healthy"} /> {d.repeat_rate_pct}%</td>
                  <td className="py-2 tabular-nums text-rose-300">${d.warranty_cost_usd.toLocaleString()}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
