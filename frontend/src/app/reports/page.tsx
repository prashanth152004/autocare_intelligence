"use client";

import React, { useState } from "react";
import { Download, FileSpreadsheet, FileText } from "lucide-react";
import { downloadReport } from "@/lib/api";
import { Button, Card, PageHeader } from "@/components/ui";

const REPORT_TYPES = [
  { id: "executive", title: "Executive Fleet Summary", desc: "Fleet health, service volume, warranty expenditure, parts demand, and active critical alerts." },
  { id: "warranty", title: "Warranty Claims & Anomaly Audit", desc: "Detailed warranty claims with Model D anomaly flags, Z-score justifications, and component breakdown." },
  { id: "parts", title: "Spare Parts Shortage & Replenishment", desc: "Dealer SKU inventory levels, reorder thresholds, supplier lead times, and recommended order quantities." },
  { id: "risk", title: "Predictive Failure Risk Register", desc: "Vehicle-level ML failure probabilities, risk categories, prone components, and maintenance actions." },
];

export default function ReportsPage() {
  const [downloading, setDownloading] = useState<string | null>(null);

  const handleDownload = async (format: "csv" | "pdf", type: string) => {
    const key = `${type}-${format}`;
    setDownloading(key);
    try {
      await downloadReport(format, type);
    } finally {
      setDownloading(null);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Business Reports & Exports"
        description="Generate and download real-time CSV and PDF operational reports directly from PostgreSQL/warehouse tables."
      />

      <div className="grid grid-cols-1 gap-5 md:grid-cols-2">
        {REPORT_TYPES.map((rep) => (
          <Card key={rep.id} className="flex flex-col justify-between gap-4">
            <div>
              <h2 className="text-base font-semibold text-white">{rep.title}</h2>
              <p className="mt-1 text-xs text-slate-400">{rep.desc}</p>
            </div>
            <div className="flex items-center gap-3">
              <Button
                variant="secondary"
                disabled={downloading === `${rep.id}-csv`}
                onClick={() => handleDownload("csv", rep.id)}
              >
                <FileSpreadsheet className="h-3.5 w-3.5 text-emerald-400" />
                {downloading === `${rep.id}-csv` ? "Generating..." : "Download CSV"}
              </Button>
              <Button
                disabled={downloading === `${rep.id}-pdf`}
                onClick={() => handleDownload("pdf", rep.id)}
              >
                <FileText className="h-3.5 w-3.5" />
                <Download className="h-3.5 w-3.5" />
                {downloading === `${rep.id}-pdf` ? "Generating..." : "Download PDF"}
              </Button>
            </div>
          </Card>
        ))}
      </div>
    </div>
  );
}
