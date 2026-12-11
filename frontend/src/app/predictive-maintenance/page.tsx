"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Cpu, RefreshCw } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { apiFetch } from "@/lib/api";
import { Button, Card, KpiCard, PageHeader, SeverityBadge } from "@/components/ui";

export default function PredictiveMaintenancePage() {
  const [failureData, setFailureData] = useState<any>(null);
  const [riskData, setRiskData] = useState<any>(null);
  const [retraining, setRetraining] = useState(false);

  const loadAll = () => {
    apiFetch("/api/failure-risk?limit=40").then(setFailureData).catch(() => {});
    apiFetch("/api/risk").then(setRiskData).catch(() => {});
  };

  useEffect(() => {
    loadAll();
  }, []);

  const handleRetrain = async () => {
    setRetraining(true);
    try {
      await apiFetch("/api/ml/retrain", { method: "POST" });
      loadAll();
    } finally {
      setRetraining(false);
    }
  };

  if (!failureData || !riskData) {
    return <div className="py-12 text-center text-sm text-slate-400">Loading ML models & test evaluations...</div>;
  }

  const mA = failureData.model_report || {};
  const tmA = mA.test_metrics || {};
  const mB = riskData.evaluation_report?.models?.model_b_sensor_anomaly || {};
  const impData = Object.entries(mA.feature_importances || {})
    .slice(0, 8)
    .map(([feature, importance]) => ({ feature, importance }));

  return (
    <div className="space-y-6">
      <PageHeader
        title="Predictive Maintenance & ML Intelligence"
        description="Model A (Failure Risk Classifier) & Model B (Isolation Forest Sensor Anomaly Detection) with holdout test metrics."
        actions={
          <Button onClick={handleRetrain} disabled={retraining}>
            <RefreshCw className={`h-3.5 w-3.5 ${retraining ? "animate-spin" : ""}`} />
            {retraining ? "Retraining..." : "Retrain All ML Models"}
          </Button>
        }
      />

      {/* Holdout Test Set Metrics */}
      <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-5">
        <KpiCard label="Model A ROC-AUC" value={tmA.roc_auc ?? "—"} subtitle={`Test set (n=${mA.test_samples})`} icon={<Cpu className="h-4 w-4" />} tone="cyan" />
        <KpiCard label="Precision" value={tmA.precision ?? "—"} subtitle={`Threshold=${mA.selected_threshold}`} tone="emerald" />
        <KpiCard label="Recall" value={tmA.recall ?? "—"} subtitle="Failure capture rate" tone="amber" />
        <KpiCard label="F1-Score" value={tmA.f1_score ?? "—"} subtitle="Balanced accuracy" tone="cyan" />
        <KpiCard label="Sensor Anomaly Precision" value={mB.test_metrics?.precision_vs_stress_proxy ?? "—"} subtitle={`Contamination=${mB.contamination}`} tone="rose" />
      </div>

      {/* Model Limitations & Feature Importance */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <h2 className="mb-2 text-sm font-semibold text-white">Model A — Feature Importances</h2>
          <p className="mb-3 text-xs text-slate-400">{mA.label_definition}</p>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={impData} layout="vertical" margin={{ left: 30 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#1E293B" />
                <XAxis type="number" stroke="#64748B" fontSize={11} />
                <YAxis dataKey="feature" type="category" width={140} stroke="#94A3B8" fontSize={11} />
                <Tooltip contentStyle={{ backgroundColor: "#0F172A", borderColor: "#1E293B", fontSize: 12 }} />
                <Bar dataKey="importance" fill="#06B6D4" radius={[0, 4, 4, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
          <p className="mt-3 text-[11px] text-amber-300/80">Note: {mA.limitations}</p>
        </Card>

        <Card>
          <h2 className="mb-2 text-sm font-semibold text-white">Holdout Confusion Matrix & Model B Summary</h2>
          {tmA.confusion_matrix && (
            <div className="my-4 grid grid-cols-2 gap-3 text-center text-xs">
              <div className="rounded-lg border border-emerald-500/30 bg-emerald-500/10 p-4">
                <div className="text-slate-400">True Negative (Healthy)</div>
                <div className="mt-1 text-2xl font-bold text-emerald-300 tabular-nums">{tmA.confusion_matrix[0][0]}</div>
              </div>
              <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-4">
                <div className="text-slate-400">False Positive</div>
                <div className="mt-1 text-2xl font-bold text-amber-300 tabular-nums">{tmA.confusion_matrix[0][1]}</div>
              </div>
              <div className="rounded-lg border border-rose-500/30 bg-rose-500/10 p-4">
                <div className="text-slate-400">False Negative</div>
                <div className="mt-1 text-2xl font-bold text-rose-300 tabular-nums">{tmA.confusion_matrix[1][0]}</div>
              </div>
              <div className="rounded-lg border border-cyan-500/30 bg-cyan-500/10 p-4">
                <div className="text-slate-400">True Positive (Caught)</div>
                <div className="mt-1 text-2xl font-bold text-cyan-300 tabular-nums">{tmA.confusion_matrix[1][1]}</div>
              </div>
            </div>
          )}
          <div className="rounded-lg border border-slate-800 bg-navy-950 p-3 text-xs text-slate-300">
            <div className="font-semibold text-white">{mB.model_name}</div>
            <p className="mt-1 text-slate-400">{mB.business_objective}</p>
            <p className="mt-1 text-[11px] text-slate-500">Train: {mB.train_samples?.toLocaleString()} | Test: {mB.test_samples?.toLocaleString()}</p>
          </div>
        </Card>
      </div>

      {/* High-Risk Vehicle Predictions */}
      <Card>
        <h2 className="mb-3 text-sm font-semibold text-white">Top Failure Risk Predictions & Maintenance Recommendations</h2>
        <div className="overflow-x-auto">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-800 text-slate-400">
              <tr>
                <th className="py-2">Vehicle</th>
                <th className="py-2">Model</th>
                <th className="py-2">Failure Prob</th>
                <th className="py-2">Risk Tier</th>
                <th className="py-2">Component</th>
                <th className="py-2">Key Drivers</th>
                <th className="py-2">Recommended Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-800/60">
              {failureData.predictions.map((p: any) => (
                <tr key={p.vehicle_id}>
                  <td className="py-2 font-mono text-cyan-400">
                    <Link href={`/vehicles?id=${p.vehicle_id}`} className="hover:underline">{p.vehicle_id}</Link>
                  </td>
                  <td className="py-2 text-white">{p.model} {p.variant}</td>
                  <td className="py-2 tabular-nums font-semibold text-rose-300">{(p.failure_probability * 100).toFixed(1)}%</td>
                  <td className="py-2"><SeverityBadge level={p.risk_category} /></td>
                  <td className="py-2 text-slate-300">{p.predicted_component}</td>
                  <td className="py-2 text-slate-400">{(p.contributing_features || []).join(", ")}</td>
                  <td className="py-2 text-slate-300">{p.recommended_action}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>
    </div>
  );
}
