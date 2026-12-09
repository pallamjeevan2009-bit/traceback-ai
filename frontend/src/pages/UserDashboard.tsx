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
    loadAll();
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
            <Plus className="h-4 w-4" />
            Report Lost
          </Link>
          <Link to="/report-found" className="btn-secondary text-xs">
            <Plus className="h-4 w-4" />
            Report Found
          </Link>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="mt-6 grid grid-cols-2 gap-4 lg:grid-cols-5">
        {[
          { label: "My Lost Reports", val: lostItems.length, icon: Package },
          { label: "My Found Reports", val: foundItems.length, icon: SearchCheck },
          { label: "AI Potential Matches", val: matches.length, icon: Sparkles },
          { label: "Pending Verifications", val: pendingVerifCount, icon: ShieldCheck },
          { label: "Recovered Items", val: recoveredCount, icon: CheckCircle2 },
        ].map((kpi) => (
          <div key={kpi.label} className="card-surface p-4">
            <div className="flex items-center justify-between">
              <span className="text-xs font-medium text-slate-500">{kpi.label}</span>
              <kpi.icon className="h-4 w-4 text-blue-600" />
            </div>
            <div className="mt-2 text-2xl font-extrabold text-navy-900">{kpi.val}</div>
          </div>
        ))}
      </div>

      {/* Tabs */}
      <div className="mt-6 flex flex-wrap gap-2 border-b border-slate-200 pb-3">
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
            onClick={() => setTab(t.id as Tab)}
            className={`rounded-xl px-4 py-2 text-xs font-semibold transition ${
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
        <div className="mt-6 space-y-3">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-24 animate-pulse rounded-2xl bg-slate-200/70" />
          ))}
        </div>
      ) : (
        <div className="mt-6">
          {tab === "matches" && (
            <div className="space-y-4">
              {matches.length === 0 ? (
                <div className="card-surface p-10 text-center text-sm text-slate-500">
                  No AI matches identified yet. Submit a lost or found item report to trigger automatic matching.
                </div>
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
                          <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-bold text-blue-700">
                            {m.overall_score.toFixed(1)}% · {m.confidence_tier}
                          </span>
                          <span className="text-xs text-slate-400 uppercase">{m.status}</span>
                        </div>
                        <h3 className="mt-1 font-bold text-navy-900">
                          {m.lost_item.item_name} ↔ {m.found_item.item_name}
                        </h3>
                        <p className="text-xs text-slate-500">
                          Found near {m.found_item.found_location} · Lost near {m.lost_item.lost_location}
                        </p>
                      </div>
                    </div>
                    <div className="flex gap-2">
                      <button type="button" onClick={() => setSelectedMatch(m)} className="btn-secondary text-xs">
                        Inspect AI Breakdown
                      </button>
                      {m.lost_item.user_id === user?.id && m.status !== "rejected" && (
                        <button
                          type="button"
                          onClick={() => handleStartVerification(m.id)}
                          className="btn-primary text-xs"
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
                <div className="card-surface p-10 text-center text-sm text-slate-500 sm:col-span-3">
                  You haven&apos;t reported any lost items yet.
                </div>
              ) : (
                lostItems.map((item) => (
                  <div key={item.id} className="card-surface p-5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-mono text-slate-400">{item.report_code}</span>
                      <span className="rounded-full bg-slate-100 px-2 py-0.5 font-semibold uppercase text-slate-700">
                        {item.status}
                      </span>
                    </div>
                    <h3 className="mt-2 font-bold text-navy-900">{item.item_name}</h3>
                    <p className="mt-1 text-xs text-slate-600 line-clamp-2">{item.description}</p>
                    <p className="mt-2 text-xs text-slate-500">Location: {item.lost_location}, {item.city}</p>
                    <div className="mt-4 flex justify-end">
                      <button
                        type="button"
                        onClick={() => handleDeleteLost(item.id)}
                        className="inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:underline"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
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
                <div className="card-surface p-10 text-center text-sm text-slate-500 sm:col-span-3">
                  You haven&apos;t reported any found items yet.
                </div>
              ) : (
                foundItems.map((item) => (
                  <div key={item.id} className="card-surface p-5">
                    <div className="flex items-center justify-between text-xs">
                      <span className="font-mono text-slate-400">{item.report_code}</span>
                      <span className="rounded-full bg-emerald-50 px-2 py-0.5 font-semibold uppercase text-emerald-700">
                        {item.status}
                      </span>
                    </div>
                    <h3 className="mt-2 font-bold text-navy-900">{item.item_name}</h3>
                    <p className="mt-1 text-xs text-slate-600 line-clamp-2">{item.description}</p>
                    <p className="mt-2 text-xs text-slate-500">Storage: {item.storage_location}</p>
                    <div className="mt-4 flex justify-end">
                      <button
                        type="button"
                        onClick={() => handleDeleteFound(item.id)}
                        className="inline-flex items-center gap-1 text-xs font-medium text-red-600 hover:underline"
                      >
                        <Trash2 className="h-3.5 w-3.5" />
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
                <div className="card-surface p-10 text-center text-sm text-slate-500">
                  No ownership verification requests yet.
                </div>
              ) : (
                verifications.map((v) => (
                  <div key={v.id} className="card-surface flex flex-wrap items-center justify-between gap-4 p-5">
                    <div>
                      <span className="rounded-full bg-blue-50 px-2.5 py-0.5 text-xs font-bold text-blue-700">
                        {v.verification_status}
                      </span>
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
                <div className="card-surface p-10 text-center text-sm text-slate-500">
                  No active recovery cases yet.
                </div>
              ) : (
                recoveries.map((r) => (
                  <div key={r.id} className="card-surface flex flex-wrap items-center justify-between gap-4 p-5">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-bold text-blue-700">{r.case_code}</span>
                        <span className="rounded-full bg-emerald-100 px-2.5 py-0.5 text-xs font-bold text-emerald-800">
                          {r.recovery_status}
                        </span>
                      </div>
                      <h3 className="mt-1 font-bold text-navy-900">{r.item_name}</h3>
                      <p className="text-xs text-slate-500">
                        Handover: {r.handover_location || "TBD"} · Agent: {r.assigned_agent_name}
                      </p>
                    </div>
                    <button type="button" onClick={() => setActiveRecovery(r)} className="btn-primary text-xs">
                      <Truck className="h-4 w-4" />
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
                <div className="p-10 text-center text-sm text-slate-500">No notifications yet.</div>
              ) : (
                notifications.map((n) => (
                  <div key={n.id} className="flex items-start justify-between gap-4 p-4">
                    <div className="flex items-start gap-3">
                      <Bell className={`mt-0.5 h-4 w-4 ${n.is_read ? "text-slate-400" : "text-blue-600"}`} />
                      <div>
                        <h4 className="text-sm font-semibold text-navy-900">{n.title}</h4>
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
