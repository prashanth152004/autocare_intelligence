"use client";

import React, { useEffect, useState } from "react";
import { Save } from "lucide-react";
import { apiFetch } from "@/lib/api";
import { useAuth } from "@/context/AuthContext";
import { Button, Card, PageHeader } from "@/components/ui";

export default function SettingsPage() {
  const { user } = useAuth();
  const [settings, setSettings] = useState<Record<string, string>>({});
  const [savedMsg, setSavedMsg] = useState("");

  useEffect(() => {
    apiFetch("/api/admin/settings").then((r) => setSettings(r.settings || {})).catch(() => {});
  }, []);

  const handleSave = async (e: React.FormEvent) => {
    e.preventDefault();
    setSavedMsg("");
    try {
      await apiFetch("/api/admin/settings", {
        method: "PUT",
        body: JSON.stringify({ settings }),
      });
      setSavedMsg("Settings persisted to database.");
    } catch (err: any) {
      setSavedMsg(`Save blocked: ${err.message}`);
    }
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="Platform Settings & Thresholds"
        description="Configure decision engine thresholds, streaming parameters, and integration status."
      />

      <Card className="max-w-2xl">
        <form onSubmit={handleSave} className="space-y-4">
          {Object.entries(settings).map(([key, val]) => (
            <div key={key} className="flex flex-col gap-1 sm:flex-row sm:items-center sm:justify-between">
              <label className="font-mono text-xs text-slate-300">{key}</label>
              <input
                type="text"
                value={val}
                disabled={user?.role !== "admin" || key.endsWith("_CONFIGURED")}
                onChange={(e) => setSettings({ ...settings, [key]: e.target.value })}
                className="w-full sm:w-72 rounded-lg border border-slate-700 bg-navy-950 px-3 py-1.5 text-xs text-white disabled:opacity-60"
              />
            </div>
          ))}
          {savedMsg && <p className="text-xs text-cyan-300">{savedMsg}</p>}
          {user?.role === "admin" && (
            <Button type="submit">
              <Save className="h-3.5 w-3.5" /> Save Configuration
            </Button>
          )}
        </form>
      </Card>
    </div>
  );
}
