import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Bell,
  CheckCircle2,
  Package,
  Plus,
  SearchCheck,
  ShieldCheck,
  Sparkles,
  Trash2,
  Truck,
} from "lucide-react";
import { MatchDetailModal } from "../components/MatchDetailModal";
import { RecoveryTrackerModal } from "../components/RecoveryTrackerModal";
import { EmptyState, KpiCard, StatusBadge } from "../components/UiPrimitives";
import { VerificationModal } from "../components/VerificationModal";
import { useAuth } from "../context/AuthContext";
import { api, getImageUrl } from "../services/api";
import type {
  FoundItem,
  LostItem,
  MatchRecord,
  RecoveryCase,
  VerificationRecord,
} from "../types";

type Tab = "matches" | "lost" | "found" | "verifications" | "recovery" | "notifications";

export function UserDashboard() {
  const { user, notifications, markNotificationRead } = useAuth();
  const [tab, setTab] = useState<Tab>("matches");
  const [lostItems, setLostItems] = useState<LostItem[]>([]);
  const [foundItems, setFoundItems] = useState<FoundItem[]>([]);
  const [matches, setMatches] = useState<MatchRecord[]>([]);
  const [verifications, setVerifications] = useState<VerificationRecord[]>([]);
  const [recoveries, setRecoveries] = useState<RecoveryCase[]>([]);
  const [loading, setLoading] = useState(true);

  const [selectedMatch, setSelectedMatch] = useState<MatchRecord | null>(null);
  const [activeVerification, setActiveVerification] = useState<VerificationRecord | null>(null);
  const [activeRecovery, setActiveRecovery] = useState<RecoveryCase | null>(null);

  const loadAll = async () => {
    setLoading(true);
    try {
      const [l, f, m, v, r] = await Promise.all([
        api.get<LostItem[]>("/api/lost-items", { params: { mine: true } }),
        api.get<FoundItem[]>("/api/found-items", { params: { mine: true } }),
        api.get<MatchRecord[]>("/api/matches"),
        api.get<VerificationRecord[]>("/api/verification"),
        api.get<RecoveryCase[]>("/api/recovery"),
      ]);
      setLostItems(l.data);
      setFoundItems(f.data);
      setMatches(m.data);
      setVerifications(v.data);
      setRecoveries(r.data);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get<LostItem[]>("/api/lost-items", { params: { mine: true } }),
      api.get<FoundItem[]>("/api/found-items", { params: { mine: true } }),
      api.get<MatchRecord[]>("/api/matches"),
      api.get<VerificationRecord[]>("/api/verification"),
      api.get<RecoveryCase[]>("/api/recovery"),
    ])
      .then(([l, f, m, v, r]) => {
        if (!active) return;
        setLostItems(l.data);
        setFoundItems(f.data);
        setMatches(m.data);
        setVerifications(v.data);
        setRecoveries(r.data);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const handleStartVerification = async (matchId: string) => {
    const res = await api.post<VerificationRecord>(`/api/verification/${matchId}/start`);
    setSelectedMatch(null);
    setActiveVerification(res.data);
    await loadAll();
  };

  const handleRejectMatch = async (matchId: string) => {
    await api.post(`/api/matches/${matchId}/reject`);
    setSelectedMatch(null);
    await loadAll();
  };

  const handleDeleteLost = async (id: string) => {
    await api.delete(`/api/lost-items/${id}`);
    await loadAll();
  };

  const handleDeleteFound = async (id: string) => {
    await api.delete(`/api/found-items/${id}`);
    await loadAll();
  };

  const pendingVerifCount = verifications.filter(
    (v) => v.verification_status !== "Verification Successful" && v.verification_status !== "Verification Failed"
  ).length;
  const recoveredCount = recoveries.filter((r) => r.recovery_status === "Case Closed").length;

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Welcome, {user?.full_name}</h1>
          <p className="text-sm text-slate-500">Manage your lost &amp; found reports, AI matches, verifications, and recoveries.</p>
        </div>
        <div className="flex gap-2.5">
          <Link to="/report-lost" className="btn-primary text-xs">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Report Lost
          </Link>
          <Link to="/report-found" className="btn-secondary text-xs">
            <Plus className="h-4 w-4" aria-hidden="true" />
            Report Found
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-5">
        <KpiCard label="My Lost Reports" value={lostItems.length} icon={Package} />
        <KpiCard label="My Found Reports" value={foundItems.length} icon={SearchCheck} />
        <KpiCard label="AI Potential Matches" value={matches.length} icon={Sparkles} />
        <KpiCard label="Pending Verifications" value={pendingVerifCount} icon={ShieldCheck} />
        <KpiCard label="Recovered Items" value={recoveredCount} icon={CheckCircle2} valueClassName="text-emerald-700" />
      </div>

      {/* Tabs */}
      <div
        role="tablist"
        aria-label="User dashboard sections"
        className="mt-6 flex gap-2 overflow-x-auto border-b border-slate-200 pb-3 -mx-4 px-4 sm:mx-0 sm:px-0 sm:flex-wrap no-scrollbar"
      >
        {[
          { id: "matches", label: `Potential Matches (${matches.length})` },
          { id: "lost", label: `My Lost Items (${lostItems.length})` },
          { id: "found", label: `My Found Items (${foundItems.length})` },
          { id: "verifications", label: `Verifications (${verifications.length})` },
          { id: "recovery", label: `Recovery Tracking (${recoveries.length})` },
          { id: "notifications", label: `Notifications (${notifications.length})` },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => setTab(t.id as Tab)}
            className={`shrink-0 whitespace-nowrap rounded-xl px-4 py-2 text-xs font-semibold transition ${
              tab === t.id
                ? "bg-navy-900 text-white"
                : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="mt-6 space-y-3" role="status" aria-label="Loading dashboard data">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-24 animate-pulse rounded-2xl bg-slate-200/70" />
          ))}
        </div>
      ) : (
        <div className="mt-6" role="tabpanel">
          {tab === "matches" && (
            <div className="space-y-4">
              {matches.length === 0 ? (
                <EmptyState message="No AI matches identified yet. Submit a lost or found item report to trigger automatic matching." />
              ) : (
                matches.map((m) => (
                  <div key={m.id} className="card-surface flex flex-wrap items-center justify-between gap-4 p-5">
                    <div className="flex items-center gap-4">
                      {m.found_item.image_url && (
                        <img
                          src={getImageUrl(m.found_item.image_url)}
                          alt={m.found_item.item_name}
                          className="h-16 w-16 rounded-xl object-cover border border-slate-200"
                        />
                      )}
                      <div>
                        <div className="flex items-center gap-2">
                          <StatusBadge label={`${m.overall_score.toFixed(1)}% · ${m.confidence_tier}`} tone="blue" />
                          <span className="text-xs text-slate-400 uppercase">{m.status}</span>
                        </div>
                        <h2 className="mt-1 font-bold text-navy-900">
                          {m.lost_item.item_name} ↔ {m.found_item.item_name}
                        </h2>
                        <p className="text-xs text-slate-500">
                          Found near {m.found_item.found_location} · Lost near {m.lost_item.lost_location}
                        </p>
                      </div>
                    </div>
                    <div className="flex w-full flex-col gap-2 sm:w-auto sm:flex-row">
                      <button type="button" onClick={() => setSelectedMatch(m)} className="btn-secondary w-full text-xs sm:w-auto">
                        Inspect AI Breakdown
                      </button>
                      {m.lost_item.user_id === user?.id && m.status !== "rejected" && (
                        <button
                          type="button"
                          onClick={() => handleStartVerification(m.id)}
                          className="btn-primary w-full text-xs sm:w-auto"
                        >
                          Verify Ownership
                        </button>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {tab === "lost" && (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {lostItems.length === 0 ? (
                <div className="sm:col-span-3">
                  <EmptyState message="You haven't reported any lost items yet." />
                </div>
              ) : (
                lostItems.map((item) => (
                  <div key={item.id} className="card-surface p-5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-mono text-slate-400">{item.report_code}</span>
                      <StatusBadge label={item.status.toUpperCase()} tone="slate" />
                    </div>
                    <h2 className="mt-2 font-bold text-navy-900">{item.item_name}</h2>
                    <p className="mt-1 text-xs text-slate-600 line-clamp-2">{item.description}</p>
                    <p className="mt-2 text-xs text-slate-500">Location: {item.lost_location}, {item.city}</p>
                    <div className="mt-4 flex justify-end">
                      <button
                        type="button"
                        onClick={() => handleDeleteLost(item.id)}
                        className="inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:underline"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Delete
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {tab === "found" && (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {foundItems.length === 0 ? (
                <div className="sm:col-span-3">
                  <EmptyState message="You haven't reported any found items yet." />
                </div>
              ) : (
                foundItems.map((item) => (
                  <div key={item.id} className="card-surface p-5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-mono text-slate-400">{item.report_code}</span>
                      <StatusBadge label={item.status.toUpperCase()} tone="emerald" />
                    </div>
                    <h2 className="mt-2 font-bold text-navy-900">{item.item_name}</h2>
                    <p className="mt-1 text-xs text-slate-600 line-clamp-2">{item.description}</p>
                    <p className="mt-2 text-xs text-slate-500">Storage: {item.storage_location}</p>
                    <div className="mt-4 flex justify-end">
                      <button
                        type="button"
                        onClick={() => handleDeleteFound(item.id)}
                        className="inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:underline"
                      >
                        <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
                        Delete
                      </button>
                    </div>
                  </div>
                ))
              )}
            </div>
          )}

          {tab === "verifications" && (
            <div className="space-y-3">
              {verifications.length === 0 ? (
                <EmptyState message="No ownership verification requests yet." />
              ) : (
                verifications.map((v) => (
                  <div key={v.id} className="card-surface flex flex-wrap items-center justify-between gap-4 p-5">
                    <div>
                      <StatusBadge
                        label={v.verification_status}
                        tone={
                          v.verification_status === "Verification Successful"
                            ? "emerald"
                            : v.verification_status === "Verification Failed"
                            ? "red"
                            : "blue"
                        }
                      />
                      <p className="mt-1.5 text-xs text-slate-600">
                        Attempts: {v.attempts}/{v.max_attempts}
                        {v.confidence_score != null && ` · Confidence: ${v.confidence_score.toFixed(1)}%`}
                      </p>
                      {v.ai_assessment?.reasoning && (
                        <p className="mt-1 text-xs text-slate-500">{v.ai_assessment.reasoning}</p>
                      )}
                    </div>
                    <button
                      type="button"
                      onClick={() => setActiveVerification(v)}
                      className="btn-primary text-xs"
                    >
                      Open Verification Challenge
                    </button>
                  </div>
                ))
              )}
            </div>
          )}

          {tab === "recovery" && (
            <div className="space-y-3">
              {recoveries.length === 0 ? (
                <EmptyState message="No active recovery cases yet." />
              ) : (
                recoveries.map((r) => (
                  <div key={r.id} className="card-surface flex flex-wrap items-center justify-between gap-4 p-5">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-blue-700">{r.case_code}</span>
                        <StatusBadge label={r.recovery_status} tone="emerald" />
                      </div>
                      <h2 className="mt-1 font-bold text-navy-900">{r.item_name}</h2>
                      <p className="text-xs text-slate-500">
                        Handover: {r.handover_location || "TBD"} · Agent: {r.assigned_agent_name}
                      </p>
                    </div>
                    <button type="button" onClick={() => setActiveRecovery(r)} className="btn-primary text-xs">
                      <Truck className="h-4 w-4" aria-hidden="true" />
                      Track &amp; Coordinate
                    </button>
                  </div>
                ))
              )}
            </div>
          )}

          {tab === "notifications" && (
            <div className="card-surface divide-y divide-slate-100">
              {notifications.length === 0 ? (
                <EmptyState message="No notifications yet." />
              ) : (
                notifications.map((n) => (
                  <div key={n.id} className="flex items-start justify-between gap-4 p-4">
                    <div className="flex items-start gap-3">
                      <Bell className={`mt-0.5 h-4 w-4 ${n.is_read ? "text-slate-400" : "text-blue-600"}`} aria-hidden="true" />
                      <div>
                        <h3 className="text-sm font-semibold text-navy-900">{n.title}</h3>
                        <p className="text-xs text-slate-600">{n.message}</p>
                        <span className="text-[11px] text-slate-400">{new Date(n.created_at).toLocaleString()}</span>
                      </div>
                    </div>
                    {!n.is_read && (
                      <button
                        type="button"
                        onClick={() => markNotificationRead(n.id)}
                        className="text-xs font-semibold text-blue-600 hover:underline"
                      >
                        Mark read
                      </button>
                    )}
                  </div>
                ))
              )}
            </div>
          )}
        </div>
      )}

      {selectedMatch && (
        <MatchDetailModal
          match={selectedMatch}
          onClose={() => setSelectedMatch(null)}
          onStartVerification={handleStartVerification}
          onReject={handleRejectMatch}
          isClaimant={selectedMatch.lost_item.user_id === user?.id}
        />
      )}

      {activeVerification && (
        <VerificationModal
          verification={activeVerification}
          onClose={() => {
            setActiveVerification(null);
            loadAll();
          }}
          onUpdated={() => loadAll()}
        />
      )}

      {activeRecovery && user && (
        <RecoveryTrackerModal
          recoveryCase={activeRecovery}
          currentUserId={user.id}
          currentUserRole={user.role}
          onClose={() => {
            setActiveRecovery(null);
            loadAll();
          }}
          onUpdated={(updated) => setActiveRecovery(updated)}
        />
      )}
    </div>
  );
}
