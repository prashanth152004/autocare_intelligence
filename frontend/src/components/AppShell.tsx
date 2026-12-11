"use client";

import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Bell,
  Building2,
  Car,
  CheckCircle2,
  Cpu,
  DatabaseZap,
  FileSpreadsheet,
  Gauge,
  LayoutDashboard,
  LogOut,
  Package,
  Search,
  Settings,
  ShieldAlert,
  ShieldCheck,
  TrendingUp,
  Users,
  Workflow,
  Wrench,
} from "lucide-react";
import { clsx } from "clsx";
import { useAuth } from "@/context/AuthContext";
import { apiFetch } from "@/lib/api";

const NAV_ITEMS = [
  { label: "Overview", href: "/", icon: LayoutDashboard },
  { label: "Vehicle 360", href: "/vehicles", icon: Car },
  { label: "Fleet Health", href: "/fleet-health", icon: Gauge },
  { label: "Live Telemetry", href: "/live-telemetry", icon: Activity },
  { label: "Diagnostics", href: "/diagnostics", icon: AlertTriangle },
  { label: "Service Analytics", href: "/service-analytics", icon: Wrench },
  { label: "Warranty Analytics", href: "/warranty-analytics", icon: ShieldAlert },
  { label: "Dealer Performance", href: "/dealer-performance", icon: Building2 },
  { label: "Parts Planning", href: "/parts-planning", icon: Package },
  { label: "Predictive Maintenance", href: "/predictive-maintenance", icon: Cpu },
  { label: "Forecasting", href: "/forecasting", icon: TrendingUp },
  { label: "Alerts & Automation", href: "/alerts", icon: Bell },
  { label: "Data Quality", href: "/data-quality", icon: ShieldCheck },
  { label: "Pipeline Monitoring", href: "/pipelines", icon: Workflow },
  { label: "Reports", href: "/reports", icon: FileSpreadsheet },
  { label: "Administration", href: "/administration", icon: Users },
  { label: "Settings", href: "/settings", icon: Settings },
];

export default function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const { user, loading, logout, filters, setFilters } = useAuth();
  const [searchQuery, setSearchQuery] = useState("");
  const [sysOnline, setSysOnline] = useState(true);
  const [openAlertsCount, setOpenAlertsCount] = useState(0);
  const [notifOpen, setNotifOpen] = useState(false);
  const [recentAlerts, setRecentAlerts] = useState<any[]>([]);

  useEffect(() => {
    if (!user) return;
    apiFetch<{ status: string }>("/api/health")
      .then(() => setSysOnline(true))
      .catch(() => setSysOnline(false));
    apiFetch<{ counts: { open: number }; items: any[] }>("/api/alerts?status=Open&limit=5")
      .then((res) => {
        setOpenAlertsCount(res.counts.open);
        setRecentAlerts(res.items || []);
      })
      .catch(() => {});
  }, [user, pathname]);

  if (pathname === "/login") {
    return <>{children}</>;
  }

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-navy-950 text-slate-400">
        <div className="flex items-center gap-3">
          <DatabaseZap className="h-5 w-5 animate-pulse text-cyan-400" />
          <span className="text-sm font-medium">Initializing AutoCare Intelligence...</span>
        </div>
      </div>
    );
  }

  const handleGlobalSearch = (e: React.FormEvent) => {
    e.preventDefault();
    if (!searchQuery.trim()) return;
    const q = searchQuery.trim().toUpperCase();
    if (q.startsWith("VEH-")) {
      router.push(`/vehicles?id=${encodeURIComponent(q)}`);
    } else {
      router.push(`/vehicles?search=${encodeURIComponent(searchQuery.trim())}`);
    }
  };

  return (
    <div className="flex min-h-screen bg-navy-950 text-slate-200">
      {/* Sidebar */}
      <aside className="sticky top-0 flex h-screen w-64 shrink-0 flex-col border-r border-slate-800/80 bg-navy-900">
        <div className="flex items-center gap-3 border-b border-slate-800/80 px-5 py-4">
          <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-cyan-500/15 border border-cyan-500/30">
            <BarChart3 className="h-5 w-5 text-cyan-400" />
          </div>
          <div>
            <div className="text-sm font-semibold tracking-tight text-white">AutoCare</div>
            <div className="text-[11px] font-medium uppercase tracking-widest text-cyan-400">Intelligence</div>
          </div>
        </div>

        <nav className="flex-1 space-y-0.5 overflow-y-auto px-3 py-3">
          {NAV_ITEMS.map((item) => {
            const Icon = item.icon;
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                className={clsx(
                  "flex items-center gap-3 rounded-lg px-3 py-2 text-[13px] font-medium transition-colors",
                  active
                    ? "bg-cyan-500/15 text-cyan-300 border border-cyan-500/25"
                    : "text-slate-400 hover:bg-slate-800/60 hover:text-slate-100"
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className="truncate">{item.label}</span>
              </Link>
            );
          })}
        </nav>

        <div className="border-t border-slate-800/80 p-3 text-xs text-slate-400">
          <div className="flex items-center justify-between">
            <span>Role</span>
            <span className="rounded bg-slate-800 px-2 py-0.5 font-mono text-[11px] text-cyan-300">
              {user.role}
            </span>
          </div>
        </div>
      </aside>

      {/* Main Column */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Navbar */}
        <header className="sticky top-0 z-20 flex flex-wrap items-center justify-between gap-3 border-b border-slate-800/80 bg-navy-900/95 px-6 py-3 backdrop-blur">
          <form onSubmit={handleGlobalSearch} className="relative w-72">
            <Search className="absolute left-3 top-2.5 h-4 w-4 text-slate-400" />
            <input
              type="text"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search Vehicle ID (VEH-00001) or VIN..."
              className="w-full rounded-lg border border-slate-800 bg-navy-950 py-1.5 pl-9 pr-3 text-xs text-slate-200 placeholder-slate-500 focus:border-cyan-500 focus:outline-none"
            />
          </form>

          <div className="flex flex-wrap items-center gap-3">
            {/* Global Filters */}
            <select
              aria-label="Global Model Filter"
              value={filters.model}
              onChange={(e) => setFilters((f) => ({ ...f, model: e.target.value }))}
              className="rounded-lg border border-slate-800 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-300 focus:border-cyan-500 focus:outline-none"
            >
              <option value="all">All Models</option>
              <option value="Apex EV">Apex EV</option>
              <option value="Horizon SUV">Horizon SUV</option>
              <option value="Vanguard Sedan">Vanguard Sedan</option>
              <option value="Titan Truck">Titan Truck</option>
              <option value="Pulse Crossover">Pulse Crossover</option>
            </select>

            <select
              aria-label="Global Date Filter"
              value={filters.dateRange}
              onChange={(e) => setFilters((f) => ({ ...f, dateRange: e.target.value }))}
              className="rounded-lg border border-slate-800 bg-navy-950 px-2.5 py-1.5 text-xs text-slate-300 focus:border-cyan-500 focus:outline-none"
            >
              <option value="all">All Time (2024-2026)</option>
              <option value="90d">Last 90 Days</option>
              <option value="30d">Last 30 Days</option>
            </select>

            {/* Live System Status */}
            <div className="flex items-center gap-1.5 rounded-full border border-slate-800 bg-navy-950 px-3 py-1 text-xs">
              <span className={clsx("h-2 w-2 rounded-full", sysOnline ? "bg-emerald-400 animate-pulse" : "bg-rose-500")} />
              <span className="text-slate-300">{sysOnline ? "System Live" : "Offline"}</span>
            </div>

            {/* Notification Center */}
            <div className="relative">
              <button
                onClick={() => setNotifOpen((v) => !v)}
                className="relative rounded-lg border border-slate-800 bg-navy-950 p-2 text-slate-300 hover:border-slate-700 hover:text-white"
              >
                <Bell className="h-4 w-4" />
                {openAlertsCount > 0 && (
                  <span className="absolute -right-1 -top-1 flex h-4 min-w-4 items-center justify-center rounded-full bg-rose-500 px-1 text-[10px] font-bold text-white">
                    {openAlertsCount}
                  </span>
                )}
              </button>
              {notifOpen && (
                <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-800 bg-navy-900 p-3 shadow-2xl">
                  <div className="mb-2 flex items-center justify-between text-xs font-semibold text-white">
                    <span>Active Notifications ({openAlertsCount})</span>
                    <Link href="/alerts" onClick={() => setNotifOpen(false)} className="text-cyan-400 hover:underline">
                      View All
                    </Link>
                  </div>
                  <div className="space-y-2 max-h-64 overflow-y-auto">
                    {recentAlerts.length === 0 ? (
                      <div className="flex items-center gap-2 py-3 text-xs text-slate-400">
                        <CheckCircle2 className="h-4 w-4 text-emerald-400" />
                        No pending open alerts
                      </div>
                    ) : (
                      recentAlerts.map((a) => (
                        <div key={a.alert_id} className="rounded-lg border border-slate-800 bg-navy-950 p-2 text-xs">
                          <div className="flex items-center justify-between font-medium text-white">
                            <span>{a.rule_name}</span>
                            <span className="text-rose-400">{a.severity}</span>
                          </div>
                          <p className="mt-1 line-clamp-2 text-[11px] text-slate-400">{a.trigger_reason}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* User Profile + Logout */}
            <div className="flex items-center gap-2 border-l border-slate-800 pl-3">
              <div className="text-right">
                <div className="text-xs font-medium text-white">{user.full_name}</div>
                <div className="text-[11px] text-slate-400">{user.dealer_id || "Global Fleet"}</div>
              </div>
              <button
                onClick={logout}
                title="Sign out"
                className="rounded-lg border border-slate-800 bg-navy-950 p-2 text-slate-400 hover:border-rose-500/40 hover:text-rose-300"
              >
                <LogOut className="h-4 w-4" />
              </button>
            </div>
          </div>
        </header>

        <main className="flex-1 p-6">{children}</main>
      </div>
    </div>
  );
}
