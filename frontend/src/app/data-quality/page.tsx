"use client";

import React, { useEffect, useState } from "react";
import { CheckCircle2, Play, ShieldCheck, XCircle } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { Button, Card, KpiCard, PageHeader, SeverityBadge } from "@/components/ui";

export default function DataQualityPage() {
  const [data, setData] = useState<any>(null);
  const [running, setRunning] = useState(false);

  const loadDQ = () => {
    apiFetch("/api/data-quality").then(setData).catch(() => {});
  };

  useEffect(() => {
    loadDQ();
  }, []);

  const runNow = async () => {
    setRunning(true);
    try {
      const res = await apiFetch("/api/data-quality/run", { method: "POST" });
      setData(res);
    } finally {
      setRunning(false);
    }
  };

  if (!data) return <div className="py-12 text-center text-sm text-slate-400">Loading data quality checks...</div>;

  return (
    <div className="space-y-6">
      <PageHeader
        title="Data Quality & Observability"
        description="Automated assertions for nulls, duplicates, referential integrity, sensor ranges, timestamps, and volume anomalies."
        actions={
          <Button onClick={runNow} disabled={running}>
            <Play className="h-3.5 w-3.5" /> {running ? "Running Suite..." : "Run DQ Checks Now"}
          </Button>
        }
      />

      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
        <KpiCard label="Quality Score" value={`${data.quality_percentage}%`} subtitle={`Run ID: ${data.run_id}`} icon={<ShieldCheck className="h-4 w-4" />} tone="emerald" />
        <KpiCard label="Records Checked" value={data.total_records_checked.toLocaleString()} subtitle={`Latest: ${data.latest_check_time?.slice(0, 19)}`} tone="cyan" />
        <KpiCard label="Passed Checks" value={`${data.passed_checks} / ${data.total_checks}`} icon={<CheckCircle2 className="h-4 w-4" />} tone="emerald" />
        <KpiCard label="Failed Checks" value={data.failed_checks} icon={<XCircle className="h-4 w-4" />} tone={data.failed_checks > 0 ? "rose" : "emerald"} />
      </div>

      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Assertion Results</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">Dataset</th>
                <th className="py-2">Quality Rule</th>
                <th className="py-2">Checked</th>
                <th className="py-2">Passed</th>
                <th className="py-2">Failed</th>
                <th className="py-2">Status</th>
                <th className="py-2">Details</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {data.checks.map((c: any, idx: number) => (
                <tr key={idx}>
                  <td className="py-2 font-mono text-cyan-400">{c.dataset}</td>
                  <td className="py-2 text-white">{c.check_name}</td>
                  <td className="py-2 tabular-nums text-slate-300">{c.records_checked.toLocaleString()}</td>
                  <td className="py-2 tabular-nums text-emerald-400">{c.passed_count.toLocaleString()}</td>
                  <td className="py-2 tabular-nums text-rose-400">{c.failed_count}</td>
                  <td className="py-2"><SeverityBadge level={c.status} /></td>
                  <td className="py-2 text-slate-400">{c.details || "OK"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
