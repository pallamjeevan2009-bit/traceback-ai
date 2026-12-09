import type { LucideIcon } from "lucide-react";

export function KpiCard({
  label,
  value,
  icon: Icon,
  valueClassName = "text-navy-900",
}: {
  label: string;
  value: string | number;
  icon: LucideIcon;
  valueClassName?: string;
}) {
  return (
    <div className="card-surface p-4">
      <div className="flex items-center justify-between gap-2">
        <span className="text-xs font-medium text-slate-500">{label}</span>
        <Icon className="h-4 w-4 shrink-0 text-blue-600" aria-hidden="true" />
      </div>
      <div className={`mt-2 text-2xl font-extrabold ${valueClassName}`}>{value}</div>
    </div>
  );
}

export function StatusBadge({
  label,
  tone = "slate",
}: {
  label: string;
  tone?: "blue" | "emerald" | "amber" | "red" | "slate";
}) {
  const styles: Record<string, string> = {
    blue: "bg-blue-50 text-blue-700",
    emerald: "bg-emerald-100 text-emerald-800",
    amber: "bg-amber-100 text-amber-800",
    red: "bg-red-100 text-red-700",
    slate: "bg-slate-100 text-slate-700",
  };
  return (
    <span className={`inline-flex items-center rounded-full px-2.5 py-0.5 text-xs font-bold ${styles[tone]}`}>
      {label}
    </span>
  );
}

export function EmptyState({ message }: { message: string }) {
  return (
    <div className="card-surface p-10 text-center text-sm text-slate-500" role="status">
      {message}
    </div>
  );
}

export function AlertBanner({
  message,
  variant = "error",
}: {
  message: string;
  variant?: "error" | "info" | "success";
}) {
  const styles: Record<string, string> = {
    error: "border-red-200 bg-red-50 text-red-700",
    info: "border-blue-200 bg-blue-50 text-blue-800",
    success: "border-emerald-200 bg-emerald-50 text-emerald-900",
  };
  return (
    <div
      role={variant === "error" ? "alert" : "status"}
      className={`rounded-xl border p-3 text-xs font-medium ${styles[variant]}`}
    >
      {message}
    </div>
  );
}
