"use client";

import React, { useEffect, useState } from "react";
import { TrendingUp } from "lucide-react";
import { Bar, BarChart, CartesianGrid, Legend, Line, LineChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch } from "@/lib/api";
import { Card, KpiCard, PageHeader } from "@/components/ui";

export default function ForecastingPage() {
  const [data, setData] = useState<any>(null);

  useEffect(() => {
    apiFetch("/api/forecasts").then(setData).catch(() => {});
  }, []);

  if (!data) return <div className="py-12 text-center text-sm text-slate-400">Loading time-series demand forecasts...</div>;

  const tm = data.metrics?.test_metrics || {};

  return (
    <div className="space-y-6">
      <PageHeader
        title="Service & Parts Demand Forecasting"
        description="Model C: Time-series Gradient Boosting demand forecasts across historical actuals and next 3-month projections."
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
        <KpiCard label="Forecast MAE" value={`${tm.mae ?? "—"} visits/mo`} subtitle="Chronological 4-mo holdout" icon={<TrendingUp className="h-4 w-4" />} tone="cyan" />
        <KpiCard label="Forecast RMSE" value={`${tm.rmse ?? "—"} visits/mo`} subtitle="Root mean squared error" icon={<TrendingUp className="h-4 w-4" />} tone="emerald" />
        <KpiCard label="Forecast MAPE" value={`${tm.mape_pct ?? "—"}%`} subtitle="Mean absolute percentage error" icon={<TrendingUp className="h-4 w-4" />} tone="amber" />
      </div>

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Actual vs Predicted Service Demand (+3 Month Forecast)</h2>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={data.timeline}>
              <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
              <XAxis dataKey="month" stroke="#64748B" fontSize={11} />
              <YAxis stroke="#64748B" fontSize={11} />
              <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
              <Legend />
              <Line type="monotone" dataKey="actual_visits" name="Actual Visits" stroke="#06B6D4" strokeWidth={2} />
              <Line type="monotone" dataKey="predicted_visits" name="Predicted / Forecast" stroke="#F59E0B" strokeWidth={2} strokeDasharray="5 5" />
            </LineChart>
          </ResponsiveContainer>
        </div>
      </Card>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-3 text-sm font-semibold text-white">Next 30-Day Demand Forecast by Vehicle Model</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.by_model}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis dataKey="model" stroke="#64748B" fontSize={11} />
                <YAxis stroke="#64748B" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
                <Bar dataKey="forecast_next_30d" name="Forecasted Visits (30d)" fill="#06B6D4" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </Card>

        <Card>
          <h2 className="mb-3 text-sm font-semibold text-white">Top Dealers — Forecasted 30-Day Service Demand</h2>
          <div className="max-h-64 overflow-y-auto">
            <table className="w-full text-left text-xs">
              <thead className="border-b border-slate-800 text-slate-400">
                <tr>
                  <th className="py-2">Dealer ID</th>
                  <th className="py-2">Trailing 90d Visits</th>
                  <th className="py-2">Avg Service Cost</th>
                  <th className="py-2">Forecast Next 30d</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800/60">
                {(data.by_dealer || []).map((d: any) => (
                  <tr key={d.dealer_id}>
                    <td className="py-2 font-mono text-cyan-400">{d.dealer_id}</td>
                    <td className="py-2 tabular-nums text-white">{d.recent_90d_visits}</td>
                    <td className="py-2 tabular-nums text-slate-300">${d.avg_cost}</td>
                    <td className="py-2 tabular-nums font-semibold text-amber-300">{d.forecast_next_30d} visits</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      </div>
    </div>
  );
}
