"use client";

import React, { useEffect, useState } from "react";
import { Activity, AlertTriangle, Battery, Flame, Gauge, Play, Zap } from "lucide-react";
import { API_BASE, apiFetch, getToken } from "@/lib/api";
import { Button, Card, KpiCard, PageHeader, SeverityBadge } from "@/components/ui";

export default function LiveTelemetryPage() {
  const [snapshot, setSnapshot] = useState<any>(null);
  const [simulating, setSimulating] = useState(false);
  const [lastBanner, setLastBanner] = useState("");

  const loadSnapshot = () => {
    apiFetch("/api/events/live").then(setSnapshot).catch(() => {});
  };

  useEffect(() => {
    loadSnapshot();
    const timer = setInterval(loadSnapshot, 4000);
    return () => clearInterval(timer);
  }, []);

  const triggerSimulation = async (injectAnomaly: boolean, injectCriticalDtc: boolean) => {
    setSimulating(true);
    setLastBanner("");
    try {
      const res = await apiFetch("/api/events/simulate", {
        method: "POST",
        body: JSON.stringify({
          count: 10,
          inject_anomaly: injectAnomaly,
          inject_critical_dtc: injectCriticalDtc,
        }),
      });
      setLastBanner(
        `Streamed ${res.events_simulated} events into Bronze -> Silver -> Warehouse.${
          res.diagnostic_triggered?.service_case_id
            ? ` Critical DTC triggered Service Case ${res.diagnostic_triggered.service_case_id}!`
            : ""
        }`
      );
      loadSnapshot();
    } finally {
      setSimulating(false);
    }
  };

  if (!snapshot) return <div className="py-12 text-center text-sm text-slate-400">Connecting to Kafka telemetry stream...</div>;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Live Telemetry Stream"
        description="Real-time Kafka event ingestion, Bronze/Silver lake persistence, deduplication, and anomaly scoring."
        actions={
          <>
            <div className="flex items-center gap-2 rounded-full border border-emerald-500/30 bg-emerald-500/10 px-3 py-1 text-xs font-medium text-emerald-300">
              <span className="h-2 w-2 rounded-full bg-emerald-400 animate-ping" />
              LIVE STREAMING ({snapshot.events_per_second} evt/s)
            </div>
            <Button variant="secondary" disabled={simulating} onClick={() => triggerSimulation(false, false)}>
              <Play className="h-3.5 w-3.5" /> Stream 10 Nominal Events
            </Button>
            <Button variant="danger" disabled={simulating} onClick={() => triggerSimulation(true, true)}>
              <Zap className="h-3.5 w-3.5" /> Inject Fault + Critical DTC
            </Button>
          </>
        }
      />

      {lastBanner && (
        <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200">
          {lastBanner}
        </div>
      )}

      {/* Live KPIs */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-3 xl:grid-cols-6">
        <KpiCard label="Total Events" value={snapshot.incoming_event_count.toLocaleString()} icon={<Activity className="h-4 w-4" />} tone="cyan" />
        <KpiCard label="Events / Sec" value={snapshot.events_per_second} icon={<Zap className="h-4 w-4" />} tone="emerald" />
        <KpiCard label="Active Vehicles" value={snapshot.active_vehicles.toLocaleString()} icon={<Gauge className="h-4 w-4" />} tone="cyan" />
        <KpiCard label="Avg Temperature" value={`${snapshot.avg_temperature} °C`} icon={<Flame className="h-4 w-4" />} tone="amber" />
        <KpiCard label="Avg RPM / Battery" value={`${snapshot.avg_rpm} / ${snapshot.avg_battery}V`} icon={<Battery className="h-4 w-4" />} tone="emerald" />
        <KpiCard label="Abnormal Readings" value={snapshot.abnormal_readings_count.toLocaleString()} icon={<AlertTriangle className="h-4 w-4" />} tone="rose" />
      </div>

      {/* Stream Processor Metrics */}
      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Kafka Consumer & Stream Processor Guarantees</h2>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-4 lg:grid-cols-7 text-xs">
          {Object.entries(snapshot.stream_metrics || {}).map(([k, v]) => (
            <div key={k} className="rounded-lg border border-slate-800 bg-navy-950 p-3">
              <div className="text-[10px] uppercase text-slate-400">{k.replace(/_/g, " ")}</div>
              <div className="mt-1 text-lg font-semibold text-white tabular-nums">{String(v)}</div>
            </div>
          ))}
        </div>
      </Card>

      {/* Latest Incoming Events Table */}
      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Latest Persisted Telemetry Events</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">Event ID</th>
                <th className="py-2">Vehicle ID</th>
                <th className="py-2">Timestamp (UTC)</th>
                <th className="py-2">RPM</th>
                <th className="py-2">Temp (°C)</th>
                <th className="py-2">Battery (V)</th>
                <th className="py-2">Vibration (g)</th>
                <th className="py-2">Source</th>
                <th className="py-2">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {snapshot.latest_events.map((ev: any) => (
                <tr key={ev.event_id} className="hover:bg-slate-800/30">
                  <td className="py-2 font-mono text-slate-300">{ev.event_id}</td>
                  <td className="py-2 font-mono text-cyan-400">{ev.vehicle_id}</td>
                  <td className="py-2 text-slate-400">{ev.timestamp}</td>
                  <td className="py-2 tabular-nums text-white">{ev.rpm}</td>
                  <td className="py-2 tabular-nums text-white">{ev.temperature}</td>
                  <td className="py-2 tabular-nums text-white">{ev.battery}</td>
                  <td className="py-2 tabular-nums text-white">{ev.vibration}</td>
                  <td className="py-2 text-slate-400">{ev.ingestion_source}</td>
                  <td className="py-2">
                    <SeverityBadge level={ev.is_anomaly ? `Anomaly (${ev.abnormal_sensor || "multi"})` : "Healthy"} />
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
