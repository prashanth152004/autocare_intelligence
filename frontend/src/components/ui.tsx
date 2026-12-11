"use client";

import React from "react";
import { clsx } from "clsx";

export function Card({
  children,
  className,
}: {
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <div
      className={clsx(
        "rounded-xl border border-slate-800/90 bg-navy-900/90 p-5 shadow-lg shadow-black/20",
        className
      )}
    >
      {children}
    </div>
  );
}

export function KpiCard({
  label,
  value,
  subtitle,
  icon,
  tone = "cyan",
}: {
  label: string;
  value: string | number;
  subtitle?: string;
  icon?: React.ReactNode;
  tone?: "cyan" | "emerald" | "amber" | "rose" | "slate";
}) {
  const accentMap = {
    cyan: "text-cyan-400 border-cyan-500/20 bg-cyan-500/10",
    emerald: "text-emerald-400 border-emerald-500/20 bg-emerald-500/10",
    amber: "text-amber-400 border-amber-500/20 bg-amber-500/10",
    rose: "text-rose-400 border-rose-500/20 bg-rose-500/10",
    slate: "text-slate-300 border-slate-700 bg-slate-800/50",
  };
  return (
    <Card className="flex flex-col justify-between gap-3 transition-colors hover:border-slate-700">
      <div className="flex items-center justify-between">
        <span className="text-xs font-medium uppercase tracking-wider text-slate-400">{label}</span>
        {icon && <div className={clsx("rounded-lg border p-2", accentMap[tone])}>{icon}</div>}
      </div>
      <div>
        <div className="text-2xl font-semibold tracking-tight text-white tabular-nums">{value}</div>
        {subtitle && <p className="mt-1 text-xs text-slate-400">{subtitle}</p>}
      </div>
    </Card>
  );
}

export function SeverityBadge({ level }: { level: string }) {
  const norm = (level || "").toLowerCase();
  const styles =
    norm === "critical" || norm === "fail"
      ? "bg-rose-500/15 text-rose-300 border-rose-500/30"
      : norm === "high" || norm === "high risk" || norm === "warn"
      ? "bg-amber-500/15 text-amber-300 border-amber-500/30"
      : norm === "medium" || norm === "moderate risk" || norm === "acknowledged"
      ? "bg-cyan-500/15 text-cyan-300 border-cyan-500/30"
      : "bg-emerald-500/15 text-emerald-300 border-emerald-500/30";

  return (
    <span className={clsx("inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium", styles)}>
      {level}
    </span>
  );
}

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description: string;
  actions?: React.ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-wrap items-center justify-between gap-4 border-b border-slate-800/80 pb-4">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-white">{title}</h1>
        <p className="mt-1 text-sm text-slate-400">{description}</p>
      </div>
      {actions && <div className="flex items-center gap-2.5">{actions}</div>}
    </div>
  );
}

export function Button({
  children,
  variant = "primary",
  className,
  ...props
}: React.ButtonHTMLAttributes<HTMLButtonElement> & {
  variant?: "primary" | "secondary" | "danger" | "ghost";
}) {
  const variants = {
    primary: "bg-cyan-500 hover:bg-cyan-400 text-slate-950 font-semibold",
    secondary: "bg-slate-800 hover:bg-slate-700 text-slate-100 border border-slate-700",
    danger: "bg-rose-600 hover:bg-rose-500 text-white",
    ghost: "hover:bg-slate-800 text-slate-300",
  };
  return (
    <button
      {...props}
      className={clsx(
        "inline-flex items-center justify-center gap-2 rounded-lg px-3.5 py-2 text-xs font-medium transition-colors disabled:opacity-50",
        variants[variant],
        className
      )}
    >
      {children}
    </button>
  );
}
