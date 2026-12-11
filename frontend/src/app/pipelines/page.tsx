"use client";

import React, { useEffect, useState } from "react";
import { Play, Workflow } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Button, Card, PageHeader, SeverityBadge } from "@/components/ui";

export default function PipelinesPage() {
  const [data, setData] = useState<any>(null);
  const [running, setRunning] = useState(false);
  const [banner, setBanner] = useState("");

  const loadPipelines = () => {
    apiFetch("/api/pipelines").then(setData).catch(() => {});
  };

  useEffect(() => {
    loadPipelines();
  }, []);

  const triggerRun = async () => {
    setRunning(true);
    setBanner("");
    try {
      const res = await apiFetch("/api/pipelines/run", { method: "POST" });
      setBanner(`Pipeline completed! DQ Score: ${res.data_quality_pct}% | Alerts evaluated.`);
      loadPipelines();
    } catch (e: any) {
      setBanner(`Pipeline trigger error: ${e.message}`);
    } finally {
      setRunning(false);
    }
  };

  if (!data) return <div className="py-12 text-center text-sm text-slate-400">Loading Airflow DAGs & pipeline runs...</div>;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Airflow Orchestration & Pipeline Monitoring"
        description="Scheduled Bronze/Silver/Warehouse ingestion, dbt transformations, ML training, and DQ execution history."
        actions={
          <Button onClick={triggerRun} disabled={running}>
            <Play className="h-3.5 w-3.5" /> {running ? "Executing Pipeline..." : "Trigger End-to-End Run"}
          </Button>
        }
      />

      {banner && (
        <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 px-4 py-2.5 text-xs text-cyan-200">
          {banner}
        </div>
      )}

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Configured Airflow DAGs ({data.dags.length})</h2>
        <div className="grid grid-cols-1 gap-3 md:grid-cols-2 lg:grid-cols-3">
          {data.dags.map((d: any) => (
            <div key={d.dag_id} className="rounded-lg border border-slate-800 bg-navy-950 p-3 text-xs">
              <div className="flex items-center justify-between">
                <span className="flex items-center gap-1.5 font-mono font-semibold text-cyan-400">
                  <Workflow className="h-3.5 w-3.5" /> {d.dag_id}
                </span>
                <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[10px] text-slate-300">{d.schedule}</span>
              </div>
              <p className="mt-1.5 text-slate-400">{d.description}</p>
            </div>
          ))}
        </div>
      </Card>

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Recent Pipeline Execution History</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">DAG ID</th>
                <th className="py-2">Run ID</th>
                <th className="py-2">Status</th>
                <th className="py-2">Records</th>
                <th className="py-2">Duration</th>
                <th className="py-2">Started At</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {data.recent_runs.map((r: any) => (
                <tr key={r.id}>
                  <td className="py-2 font-mono text-cyan-400">{r.dag_id}</td>
                  <td className="py-2 font-mono text-slate-300">{r.run_id}</td>
                  <td className="py-2"><SeverityBadge level={r.status === "SUCCESS" ? "Healthy" : "Critical"} /></td>
                  <td className="py-2 tabular-nums text-white">{r.records_processed.toLocaleString()}</td>
                  <td className="py-2 tabular-nums text-slate-300">{r.duration_seconds}s</td>
                  <td className="py-2 text-slate-400">{r.started_at}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
