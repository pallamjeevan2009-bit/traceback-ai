import { useEffect, useState } from "react";
import { CheckCircle2, Truck } from "lucide-react";
import { RecoveryTrackerModal } from "../components/RecoveryTrackerModal";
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
    load();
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
        <div className="card-surface p-4">
          <span className="text-xs text-slate-500">Active Cases</span>
          <div className="mt-1 text-2xl font-extrabold text-navy-900">{activeCount}</div>
        </div>
        <div className="card-surface p-4">
          <span className="text-xs text-slate-500">Confirmed Returns</span>
          <div className="mt-1 text-2xl font-extrabold text-emerald-700">{closedCount}</div>
        </div>
      </div>

      <div className="mt-6 space-y-4">
        {loading ? (
          <div className="h-32 animate-pulse rounded-2xl bg-slate-200/70" />
        ) : cases.length === 0 ? (
          <div className="card-surface p-10 text-center text-sm text-slate-500">
            No recovery cases assigned yet.
          </div>
        ) : (
          cases.map((c) => (
            <div key={c.id} className="card-surface flex flex-wrap items-center justify-between gap-4 p-5">
              <div>
                <div className="flex items-center gap-2">
                  <span className="font-mono text-xs font-bold text-blue-700">{c.case_code}</span>
                  <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-bold text-blue-800">
                    {c.recovery_status}
                  </span>
                </div>
                <h3 className="mt-1 text-base font-bold text-navy-900">{c.item_name}</h3>
                <p className="text-xs text-slate-600">
                  Claimant: {c.claimant_name} · Finder: {c.finder_name}
                </p>
                <p className="text-xs text-slate-500">
                  Storage: {c.storage_location || "N/A"} · Handover Desk: {c.handover_location || "TBD"}
                </p>
              </div>
              <button type="button" onClick={() => setActiveCase(c)} className="btn-primary text-xs">
                {c.recovery_status === "Case Closed" ? <CheckCircle2 className="h-4 w-4" /> : <Truck className="h-4 w-4" />}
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
