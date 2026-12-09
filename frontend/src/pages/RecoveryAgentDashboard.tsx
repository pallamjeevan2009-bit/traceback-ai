import { useEffect, useState } from "react";
import { CheckCircle2, Truck } from "lucide-react";
import { RecoveryTrackerModal } from "../components/RecoveryTrackerModal";
import { EmptyState, KpiCard, StatusBadge } from "../components/UiPrimitives";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { RecoveryCase } from "../types";

export function RecoveryAgentDashboard() {
  const { user } = useAuth();
  const [cases, setCases] = useState<RecoveryCase[]>([]);
  const [activeCase, setActiveCase] = useState<RecoveryCase | null>(null);
  const [loading, setLoading] = useState(true);

  const load = async () => {
    setLoading(true);
    try {
      const res = await api.get<RecoveryCase[]>("/api/recovery");
      setCases(res.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    api
      .get<RecoveryCase[]>("/api/recovery")
      .then((res) => {
        if (active) setCases(res.data);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const closedCount = cases.filter((c) => c.recovery_status === "Case Closed").length;
  const activeCount = cases.length - closedCount;

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div>
        <span className="text-xs font-bold uppercase tracking-wider text-blue-700">Field Operations</span>
        <h1 className="text-2xl font-bold text-navy-900">Recovery Agent Console</h1>
        <p className="text-sm text-slate-500">Coordinate handovers, verify recipient details, and confirm safe item returns.</p>
      </div>

      <div className="mt-6 grid grid-cols-2 gap-4 sm:w-96">
        <KpiCard label="Active Cases" value={activeCount} icon={Truck} />
        <KpiCard label="Confirmed Returns" value={closedCount} icon={CheckCircle2} valueClassName="text-emerald-700" />
      </div>

      <div className="mt-6 space-y-4">
        {loading ? (
          <div className="h-32 animate-pulse rounded-2xl bg-slate-200/70" role="status" aria-label="Loading cases" />
        ) : cases.length === 0 ? (
          <EmptyState message="No recovery cases assigned yet." />
        ) : (
          cases.map((c) => (
            <div key={c.id} className="card-surface flex flex-wrap items-center justify-between gap-4 p-5">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold text-blue-700">{c.case_code}</span>
                  <StatusBadge label={c.recovery_status} tone={c.recovery_status === "Case Closed" ? "emerald" : "blue"} />
                </div>
                <h2 className="mt-1 text-base font-bold text-navy-900">{c.item_name}</h2>
                <p className="text-xs text-slate-600">
                  Claimant: {c.claimant_name} · Finder: {c.finder_name}
                </p>
                <p className="text-xs text-slate-500">
                  Storage: {c.storage_location || "N/A"} · Handover Desk: {c.handover_location || "TBD"}
                </p>
              </div>
              <button type="button" onClick={() => setActiveCase(c)} className="btn-primary text-xs">
                {c.recovery_status === "Case Closed" ? (
                  <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
                ) : (
                  <Truck className="h-4 w-4" aria-hidden="true" />
                )}
                Coordinate Handover
              </button>
            </div>
          ))
        )}
      </div>

      {activeCase && user && (
        <RecoveryTrackerModal
          recoveryCase={activeCase}
          currentUserId={user.id}
          currentUserRole={user.role}
          onClose={() => {
            setActiveCase(null);
            load();
          }}
          onUpdated={(updated) => setActiveCase(updated)}
        />
      )}
    </div>
  );
}
