"use client";

import React, { Suspense, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { Car, Search, ShieldCheck, Wrench } from "lucide-react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { apiFetch } from "@/lib/api";
import { Button, Card, KpiCard, PageHeader, SeverityBadge } from "@/components/ui";

function Vehicle360Inner() {
  const searchParams = useSearchParams();
  const initialId = searchParams.get("id") || "VEH-00001";
  const initialSearch = searchParams.get("search") || "";

  const [selectedId, setSelectedId] = useState(initialId);
  const [searchInput, setSearchInput] = useState(initialSearch);
  const [vehiclesList, setVehiclesList] = useState<any[]>([]);
  const [detail, setDetail] = useState<any>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const q = searchInput ? `&search=${encodeURIComponent(searchInput)}` : "";
    apiFetch(`/api/vehicles?page=1&page_size=20${q}`)
      .then((res) => {
        setVehiclesList(res.items || []);
        if (searchInput && res.items?.length > 0) {
          setSelectedId(res.items[0].vehicle_id);
        }
      })
      .catch(() => {});
  }, [searchInput]);

  useEffect(() => {
    setLoading(true);
    apiFetch(`/api/vehicles/${selectedId}/health`)
      .then(setDetail)
      .catch(() => setDetail(null))
      .finally(() => setLoading(false));
  }, [selectedId]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Vehicle 360 Intelligence"
        description="Individual vehicle digital twin: sensor trends, ML failure prediction, diagnostics, service, and warranty timeline."
        actions={
          <div className="flex items-center gap-2">
            <div className="relative">
              <Search className="absolute left-2.5 top-2 h-3.5 w-3.5 text-slate-400" />
              <input
                type="text"
                value={searchInput}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Filter vehicle ID / VIN..."
                className="rounded-lg border border-slate-700 bg-navy-950 py-1.5 pl-8 pr-3 text-xs text-white focus:border-cyan-500 focus:outline-none"
              />
            </div>
            <select
              value={selectedId}
              onChange={(e) => setSelectedId(e.target.value)}
              className="rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-xs text-white"
            >
              {vehiclesList.map((v) => (
                <option key={v.vehicle_id} value={v.vehicle_id}>
                  {v.vehicle_id} — {v.model} ({v.risk_category})
                </option>
              ))}
            </select>
          </div>
        }
      />

      {loading || !detail ? (
        <Card>
          <p className="text-sm text-slate-400">Loading Vehicle 360 profile for {selectedId}...</p>
        </Card>
      ) : (
        <>
          {/* Vehicle Metadata & ML Health */}
          <div className="grid grid-cols-1 gap-4 md:grid-cols-2 xl:grid-cols-4">
            <KpiCard
              label="Vehicle & Model"
              value={`${detail.vehicle.vehicle_id}`}
              subtitle={`${detail.vehicle.model} ${detail.vehicle.variant} (${detail.vehicle.powertrain})`}
              icon={<Car className="h-4 w-4" />}
              tone="cyan"
            />
            <KpiCard
              label="Health Score"
              value={`${detail.health.health_score} / 100`}
              subtitle={`Risk Tier: ${detail.health.risk_category}`}
              icon={<ShieldCheck className="h-4 w-4" />}
              tone={detail.health.risk_category === "Critical" ? "rose" : detail.health.risk_category === "Healthy" ? "emerald" : "amber"}
            />
            <KpiCard
              label="Predicted Failure Prob"
              value={`${(detail.health.failure_probability * 100).toFixed(1)}%`}
              subtitle={`Target Component: ${detail.health.predicted_component}`}
              icon={<Wrench className="h-4 w-4" />}
              tone={detail.health.failure_probability >= 0.65 ? "rose" : "cyan"}
            />
            <KpiCard
              label="Age & Odometer"
              value={`${detail.vehicle.vehicle_age_years} yrs`}
              subtitle={`${detail.vehicle.odometer_km.toLocaleString()} km | ${detail.vehicle.dealer_id}`}
              tone="slate"
            />
          </div>

          {/* Maintenance Recommendation & Feature Drivers */}
          <Card className="border-cyan-500/20 bg-navy-900">
            <div className="flex flex-wrap items-center justify-between gap-4">
              <div>
                <div className="text-xs font-semibold uppercase tracking-wider text-cyan-400">
                  AI Maintenance Recommendation
                </div>
                <p className="mt-1 text-sm font-medium text-white">{detail.health.recommended_action}</p>
                <div className="mt-2 flex flex-wrap gap-2">
                  {(detail.health.contributing_features || []).map((f: string) => (
                    <span key={f} className="rounded bg-slate-800 px-2.5 py-0.5 text-xs text-slate-300">
                      {f}
                    </span>
                  ))}
                </div>
              </div>
              <SeverityBadge level={detail.health.risk_category} />
            </div>
          </Card>

          {/* 4 Sensor Trend Charts */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            {[
              { key: "temperature", title: "Temperature Trend (°C)", color: "#F43F5E" },
              { key: "rpm", title: "Engine / Motor RPM Trend", color: "#06B6D4" },
              { key: "battery", title: "Battery Voltage Trend (V)", color: "#10B981" },
              { key: "vibration", title: "Chassis / Powertrain Vibration (g)", color: "#F59E0B" },
            ].map((chart) => (
              <Card key={chart.key}>
                <h3 className="mb-3 text-sm font-semibold text-white">{chart.title}</h3>
                <div className="h-52">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={detail.telemetry_trends}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                      <XAxis dataKey="timestamp" stroke="#64748B" fontSize={10} />
                      <YAxis stroke="#64748B" fontSize={10} />
                      <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
                      <Line type="monotone" dataKey={chart.key} stroke={chart.color} strokeWidth={2} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </Card>
            ))}
          </div>

          {/* Unified Chronological Timeline + Service & Diagnostic History */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
            <Card>
              <h3 className="mb-3 text-sm font-semibold text-white">Unified Vehicle Event Timeline</h3>
              <div className="max-h-80 space-y-2.5 overflow-y-auto pr-1">
                {detail.timeline.map((ev: any, idx: number) => (
                  <div key={idx} className="rounded-lg border border-slate-800 bg-navy-950 p-3 text-xs">
                    <div className="flex items-center justify-between">
                      <span className="font-semibold text-white">{ev.event_type}: {ev.title}</span>
                      <SeverityBadge level={ev.severity} />
                    </div>
                    <p className="mt-1 text-slate-400">{ev.detail}</p>
                    <div className="mt-1 text-[10px] text-slate-500">{ev.timestamp}</div>
                  </div>
                ))}
              </div>
            </Card>

            <Card>
              <h3 className="mb-3 text-sm font-semibold text-white">
                Service ({detail.service_history.length}) & Warranty ({detail.warranty_history.length}) History
              </h3>
              <div className="max-h-80 overflow-y-auto">
                <table className="w-full text-left text-xs">
                  <thead className="border-b border-slate-800 text-slate-400">
                    <tr>
                      <th className="py-2">Date</th>
                      <th className="py-2">Type / Issue</th>
                      <th className="py-2">Component</th>
                      <th className="py-2 text-right">Amount</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-800/60">
                    {detail.service_history.map((s: any) => (
                      <tr key={s.service_id}>
                        <td className="py-2 text-slate-400">{s.visit_date}</td>
                        <td className="py-2 text-white">{s.issue}</td>
                        <td className="py-2 text-slate-300">{s.component}</td>
                        <td className="py-2 text-right tabular-nums text-cyan-300">${s.cost.toFixed(2)}</td>
                      </tr>
                    ))}
                    {detail.warranty_history.map((w: any) => (
                      <tr key={w.claim_id}>
                        <td className="py-2 text-slate-400">{w.claim_date}</td>
                        <td className="py-2 text-amber-300">Warranty ({w.status})</td>
                        <td className="py-2 text-slate-300">{w.component}</td>
                        <td className="py-2 text-right tabular-nums text-amber-300">${w.amount.toFixed(2)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </Card>
          </div>
        </>
      )}
    </div>
  );
}

export default function Vehicle360Page() {
  return (
    <Suspense fallback={<div className="text-sm text-slate-400">Loading Vehicle 360...</div>}>
      <Vehicle360Inner />
    </Suspense>
  );
}
