import React, { useEffect, useState } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import {
  Activity,
  AlertTriangle,
  CheckCircle2,
  FolderKanban,
  ShieldAlert,
  Sparkles,
  Trash2,
  Users,
  XCircle,
} from "lucide-react";
import { RecoveryTrackerModal } from "../components/RecoveryTrackerModal";
import { EmptyState, KpiCard, StatusBadge } from "../components/UiPrimitives";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type {
  AdminDashboardData,
  AdminMatchSummary,
  AdminReportSummary,
  AgentLogItem,
  CategoryItem,
  FraudAlertItem,
  RecoveryCase,
  User,
  VerificationRecord,
} from "../types";

type AdminTab =
  | "analytics"
  | "users"
  | "reports"
  | "matches"
  | "verifications"
  | "fraud"
  | "recovery"
  | "categories"
  | "agent_logs";

export function AdminDashboard() {
  const { user } = useAuth();
  const [tab, setTab] = useState<AdminTab>("analytics");
  const [dashboard, setDashboard] = useState<AdminDashboardData | null>(null);
  const [users, setUsers] = useState<User[]>([]);
  const [reports, setReports] = useState<{ lost_items: AdminReportSummary[]; found_items: AdminReportSummary[] }>({
    lost_items: [],
    found_items: [],
  });
  const [matches, setMatches] = useState<AdminMatchSummary[]>([]);
  const [verifications, setVerifications] = useState<VerificationRecord[]>([]);
  const [fraudAlerts, setFraudAlerts] = useState<FraudAlertItem[]>([]);
  const [recoveries, setRecoveries] = useState<RecoveryCase[]>([]);
  const [agentLogs, setAgentLogs] = useState<AgentLogItem[]>([]);
  const [categories, setCategories] = useState<CategoryItem[]>([]);
  const [newCatName, setNewCatName] = useState("");
  const [activeRecovery, setActiveRecovery] = useState<RecoveryCase | null>(null);

  const loadAll = async () => {
    const [d, u, rep, m, v, f, rec, logs, cats] = await Promise.all([
      api.get<AdminDashboardData>("/api/admin/dashboard"),
      api.get<User[]>("/api/admin/users"),
      api.get<{ lost_items: AdminReportSummary[]; found_items: AdminReportSummary[] }>("/api/admin/reports"),
      api.get<AdminMatchSummary[]>("/api/admin/matches"),
      api.get<VerificationRecord[]>("/api/verification"),
      api.get<FraudAlertItem[]>("/api/admin/fraud-alerts"),
      api.get<RecoveryCase[]>("/api/recovery"),
      api.get<AgentLogItem[]>("/api/admin/agent-logs"),
      api.get<CategoryItem[]>("/api/admin/categories"),
    ]);
    setDashboard(d.data);
    setUsers(u.data);
    setReports(rep.data);
    setMatches(m.data);
    setVerifications(v.data);
    setFraudAlerts(f.data);
    setRecoveries(rec.data);
    setAgentLogs(logs.data);
    setCategories(cats.data);
  };

  useEffect(() => {
    let active = true;
    Promise.all([
      api.get<AdminDashboardData>("/api/admin/dashboard"),
      api.get<User[]>("/api/admin/users"),
      api.get<{ lost_items: AdminReportSummary[]; found_items: AdminReportSummary[] }>("/api/admin/reports"),
      api.get<AdminMatchSummary[]>("/api/admin/matches"),
      api.get<VerificationRecord[]>("/api/verification"),
      api.get<FraudAlertItem[]>("/api/admin/fraud-alerts"),
      api.get<RecoveryCase[]>("/api/recovery"),
      api.get<AgentLogItem[]>("/api/admin/agent-logs"),
      api.get<CategoryItem[]>("/api/admin/categories"),
    ]).then(([d, u, rep, m, v, f, rec, logs, cats]) => {
      if (!active) return;
      setDashboard(d.data);
      setUsers(u.data);
      setReports(rep.data);
      setMatches(m.data);
      setVerifications(v.data);
      setFraudAlerts(f.data);
      setRecoveries(rec.data);
      setAgentLogs(logs.data);
      setCategories(cats.data);
    });
    return () => {
      active = false;
    };
  }, []);

  const toggleUserActive = async (id: string) => {
    await api.put(`/api/admin/users/${id}/toggle-active`);
    await loadAll();
  };

  const reviewVerification = async (id: string, decision: "approve" | "reject") => {
    await api.post(`/api/verification/${id}/review`, {
      decision,
      notes: `Reviewed by admin (${decision})`,
    });
    await loadAll();
  };

  const resolveFraud = async (id: string) => {
    await api.put(`/api/admin/fraud-alerts/${id}`, null, { params: { status_value: "resolved" } });
    await loadAll();
  };

  const addCategory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newCatName.trim()) return;
    await api.post("/api/admin/categories", { name: newCatName.trim() });
    setNewCatName("");
    await loadAll();
  };

  const deleteCategory = async (id: string) => {
    await api.delete(`/api/admin/categories/${id}`);
    await loadAll();
  };

  const kpis = dashboard?.kpis;

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-blue-700">Platform Governance</span>
          <h1 className="text-2xl font-bold text-navy-900">Administrator Console</h1>
        </div>
        <button type="button" onClick={loadAll} className="btn-secondary text-xs">
          Refresh Metrics
        </button>
      </div>

      {/* KPI Row */}
      <div className="mt-6 grid grid-cols-2 gap-4 sm:grid-cols-4 lg:grid-cols-8">
        <KpiCard label="Users" value={kpis?.total_users ?? 0} icon={Users} />
        <KpiCard label="Lost" value={kpis?.total_lost_reports ?? 0} icon={FolderKanban} />
        <KpiCard label="Found" value={kpis?.total_found_reports ?? 0} icon={FolderKanban} />
        <KpiCard label="Matches" value={kpis?.total_matches ?? 0} icon={Sparkles} />
        <KpiCard label="Recovered" value={kpis?.total_recovered ?? 0} icon={CheckCircle2} valueClassName="text-emerald-700" />
        <KpiCard label="Pending Verif." value={kpis?.pending_verifications ?? 0} icon={Activity} />
        <KpiCard label="Fraud Alerts" value={kpis?.fraud_alerts ?? 0} icon={ShieldAlert} valueClassName="text-red-700" />
        <KpiCard label="Recovery Rate" value={`${kpis?.recovery_rate ?? 0}%`} icon={CheckCircle2} valueClassName="text-blue-700" />
      </div>

      {/* Navigation Tabs */}
      <div
        role="tablist"
        aria-label="Administrator dashboard sections"
        className="mt-6 flex gap-2 overflow-x-auto border-b border-slate-200 pb-3 -mx-4 px-4 sm:mx-0 sm:px-0 sm:flex-wrap no-scrollbar"
      >
        {[
          { id: "analytics", label: "System Analytics" },
          { id: "users", label: `Users (${users.length})` },
          { id: "reports", label: `Reports (${reports.lost_items.length + reports.found_items.length})` },
          { id: "matches", label: `Matches (${matches.length})` },
          { id: "verifications", label: `Verifications (${verifications.length})` },
          { id: "fraud", label: `Fraud Alerts (${fraudAlerts.length})` },
          { id: "recovery", label: `Recoveries (${recoveries.length})` },
          { id: "categories", label: `Categories (${categories.length})` },
          { id: "agent_logs", label: `AI Agent Logs (${agentLogs.length})` },
        ].map((t) => (
          <button
            key={t.id}
            type="button"
            role="tab"
            aria-selected={tab === t.id}
            onClick={() => setTab(t.id as AdminTab)}
            className={`shrink-0 whitespace-nowrap rounded-xl px-3.5 py-2 text-xs font-semibold ${
              tab === t.id
                ? "bg-navy-900 text-white"
                : "bg-white text-slate-600 border border-slate-200 hover:bg-slate-50"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      <div className="mt-6" role="tabpanel">
        {tab === "analytics" && (
          <div className="space-y-6">
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="card-surface p-5">
                <span className="text-xs font-semibold text-slate-500">AI Match Conversion Rate</span>
                <div className="mt-1 text-2xl font-extrabold text-blue-700">{kpis?.match_conversion_rate ?? 0}%</div>
              </div>
              <div className="card-surface p-5">
                <span className="text-xs font-semibold text-slate-500">Successful Recovery Rate</span>
                <div className="mt-1 text-2xl font-extrabold text-emerald-700">{kpis?.recovery_rate ?? 0}%</div>
              </div>
              <div className="card-surface p-5">
                <span className="text-xs font-semibold text-slate-500">Avg. Recovery Time</span>
                <div className="mt-1 text-2xl font-extrabold text-navy-900">{kpis?.avg_recovery_hours ?? 0} hrs</div>
              </div>
            </div>

            <div className="grid gap-6 lg:grid-cols-2">
              <div className="card-surface p-6">
                <h2 className="text-sm font-bold text-navy-900">Lost vs Found Reports by Category</h2>
                <div className="mt-4 h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={dashboard?.charts.by_category || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="category" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Bar dataKey="lost" name="Lost" fill="#1e3a8a" radius={[4, 4, 0, 0]} />
                      <Bar dataKey="found" name="Found" fill="#10b981" radius={[4, 4, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              </div>

              <div className="card-surface p-6">
                <h2 className="text-sm font-bold text-navy-900">Monthly Report &amp; Recovery Trends</h2>
                <div className="mt-4 h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={dashboard?.charts.monthly_trends || []}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                      <XAxis dataKey="month" tick={{ fontSize: 11 }} />
                      <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                      <Tooltip />
                      <Legend />
                      <Line type="monotone" dataKey="lost" name="Lost" stroke="#ef4444" strokeWidth={2} />
                      <Line type="monotone" dataKey="found" name="Found" stroke="#2563eb" strokeWidth={2} />
                      <Line type="monotone" dataKey="recovered" name="Recovered" stroke="#10b981" strokeWidth={2} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              </div>
            </div>
          </div>
        )}

        {tab === "users" && (
          <>
            <div className="space-y-3 md:hidden">
              {users.map((u) => (
                <div key={u.id} className="card-surface p-4 flex items-center justify-between gap-3">
                  <div className="min-w-0">
                    <p className="truncate font-semibold text-sm text-navy-900">{u.full_name}</p>
                    <p className="truncate text-xs text-slate-500">{u.email}</p>
                    <div className="mt-1.5 flex items-center gap-2">
                      <span className="text-[11px] font-semibold uppercase text-blue-700">{u.role}</span>
                      <StatusBadge label={u.is_active ? "Active" : "Suspended"} tone={u.is_active ? "emerald" : "red"} />
                    </div>
                  </div>
                  <button
                    type="button"
                    onClick={() => toggleUserActive(u.id)}
                    className="btn-secondary shrink-0 px-3 py-1.5 text-xs"
                  >
                    {u.is_active ? "Suspend" : "Activate"}
                  </button>
                </div>
              ))}
            </div>
            <div className="card-surface hidden overflow-x-auto md:block">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Name</th>
                    <th className="px-4 py-3">Email</th>
                    <th className="px-4 py-3">Role</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Action</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {users.map((u) => (
                    <tr key={u.id}>
                      <td className="px-4 py-3 font-semibold text-navy-900">{u.full_name}</td>
                      <td className="px-4 py-3 text-slate-600">{u.email}</td>
                      <td className="px-4 py-3 uppercase font-semibold text-blue-700">{u.role}</td>
                      <td className="px-4 py-3">
                        <StatusBadge label={u.is_active ? "Active" : "Suspended"} tone={u.is_active ? "emerald" : "red"} />
                      </td>
                      <td className="px-4 py-3">
                        <button
                          type="button"
                          onClick={() => toggleUserActive(u.id)}
                          className="font-semibold text-blue-600 hover:underline"
                        >
                          {u.is_active ? "Suspend" : "Activate"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {tab === "reports" && (
          <div className="grid gap-6 lg:grid-cols-2">
            <div className="card-surface p-5">
              <h2 className="font-bold text-navy-900">Lost Reports ({reports.lost_items.length})</h2>
              <div className="mt-3 space-y-2">
                {reports.lost_items.map((r) => (
                  <div key={r.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs flex justify-between">
                    <div>
                      <span className="font-mono text-slate-400">{r.report_code}</span> ·{" "}
                      <strong className="text-navy-900">{r.item_name}</strong> ({r.category})
                    </div>
                    <span className="uppercase font-semibold text-blue-700">{r.status}</span>
                  </div>
                ))}
              </div>
            </div>
            <div className="card-surface p-5">
              <h2 className="font-bold text-navy-900">Found Reports ({reports.found_items.length})</h2>
              <div className="mt-3 space-y-2">
                {reports.found_items.map((r) => (
                  <div key={r.id} className="rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs flex justify-between">
                    <div>
                      <span className="font-mono text-slate-400">{r.report_code}</span> ·{" "}
                      <strong className="text-navy-900">{r.item_name}</strong> ({r.storage_location})
                    </div>
                    <span className="uppercase font-semibold text-emerald-700">{r.status}</span>
                  </div>
                ))}
              </div>
            </div>
          </div>
        )}

        {tab === "matches" && (
          <>
            <div className="space-y-3 md:hidden">
              {matches.map((m) => (
                <div key={m.id} className="card-surface p-4 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <StatusBadge label={`${m.overall_score.toFixed(1)}% · ${m.confidence_tier}`} tone="blue" />
                    <span className="uppercase font-semibold text-slate-500">{m.status}</span>
                  </div>
                  <p className="mt-2 font-bold text-navy-900">{m.lost_item_name} ({m.lost_report_code})</p>
                  <p className="text-slate-600">↔ {m.found_item_name} ({m.found_report_code})</p>
                </div>
              ))}
            </div>
            <div className="card-surface hidden overflow-x-auto md:block">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Lost Report</th>
                    <th className="px-4 py-3">Found Report</th>
                    <th className="px-4 py-3">Overall Score</th>
                    <th className="px-4 py-3">Tier</th>
                    <th className="px-4 py-3">Status</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {matches.map((m) => (
                    <tr key={m.id}>
                      <td className="px-4 py-3 font-semibold">{m.lost_item_name} ({m.lost_report_code})</td>
                      <td className="px-4 py-3 font-semibold">{m.found_item_name} ({m.found_report_code})</td>
                      <td className="px-4 py-3 font-bold text-blue-700">{m.overall_score.toFixed(1)}%</td>
                      <td className="px-4 py-3">{m.confidence_tier}</td>
                      <td className="px-4 py-3 uppercase">{m.status}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}

        {tab === "verifications" && (
          <div className="space-y-3">
            {verifications.map((v) => (
              <div key={v.id} className="card-surface flex flex-wrap items-center justify-between gap-4 p-5">
                <div>
                  <StatusBadge label={v.verification_status} tone="blue" />
                  <p className="mt-1 text-xs text-slate-600">
                    Confidence: {v.confidence_score?.toFixed(1) ?? "N/A"}% · Attempts: {v.attempts}/{v.max_attempts}
                  </p>
                  {v.ai_assessment?.reasoning && <p className="mt-1 text-xs text-slate-500">{v.ai_assessment.reasoning}</p>}
                </div>
                {v.verification_status !== "Verification Successful" && (
                  <div className="flex gap-2">
                    <button
                      type="button"
                      onClick={() => reviewVerification(v.id, "approve")}
                      className="btn-primary bg-emerald-700 hover:bg-emerald-800 text-xs"
                    >
                      <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                      Approve
                    </button>
                    <button
                      type="button"
                      onClick={() => reviewVerification(v.id, "reject")}
                      className="btn-secondary text-red-600 text-xs"
                    >
                      <XCircle className="h-3.5 w-3.5" aria-hidden="true" />
                      Reject
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}

        {tab === "fraud" && (
          <div className="space-y-3">
            {fraudAlerts.length === 0 ? (
              <EmptyState message="No fraud alerts detected." />
            ) : (
              fraudAlerts.map((a) => (
                <div key={a.id} className="card-surface flex flex-wrap items-center justify-between gap-4 p-5">
                  <div className="flex items-start gap-3">
                    <AlertTriangle className="mt-0.5 h-5 w-5 text-red-600" aria-hidden="true" />
                    <div>
                      <StatusBadge label={`${a.risk_level} risk · ${a.review_status}`} tone="red" />
                      <p className="mt-1 text-sm font-semibold text-navy-900">{a.reason}</p>
                      <p className="text-xs text-slate-500">User: {a.user_email || a.user_id}</p>
                    </div>
                  </div>
                  {a.review_status === "pending" && (
                    <button type="button" onClick={() => resolveFraud(a.id)} className="btn-secondary text-xs">
                      Mark Resolved
                    </button>
                  )}
                </div>
              ))
            )}
          </div>
        )}

        {tab === "recovery" && (
          <div className="space-y-3">
            {recoveries.map((r) => (
              <div key={r.id} className="card-surface flex items-center justify-between p-5">
                <div>
                  <span className="font-mono text-xs font-bold text-blue-700">{r.case_code}</span> ·{" "}
                  <strong className="text-sm text-navy-900">{r.item_name}</strong>
                  <p className="text-xs text-slate-500">Status: {r.recovery_status} · Location: {r.handover_location}</p>
                </div>
                <button type="button" onClick={() => setActiveRecovery(r)} className="btn-secondary text-xs">
                  Manage Case
                </button>
              </div>
            ))}
          </div>
        )}

        {tab === "categories" && (
          <div className="card-surface p-6 space-y-4">
            <form onSubmit={addCategory} className="flex gap-2 max-w-md">
              <label htmlFor="admin-new-cat" className="sr-only">
                New category name
              </label>
              <input
                id="admin-new-cat"
                type="text"
                value={newCatName}
                onChange={(e) => setNewCatName(e.target.value)}
                placeholder="New category name..."
                className="input-field"
              />
              <button type="submit" className="btn-primary shrink-0">
                Add Category
              </button>
            </form>
            <div className="grid gap-2 sm:grid-cols-3">
              {categories.map((c) => (
                <div key={c.id} className="flex items-center justify-between rounded-xl border border-slate-200 px-3.5 py-2.5 text-xs">
                  <span className="font-semibold text-navy-900">{c.name}</span>
                  <button
                    type="button"
                    aria-label={`Delete category ${c.name}`}
                    onClick={() => deleteCategory(c.id)}
                    className="text-red-600 hover:text-red-700"
                  >
                    <Trash2 className="h-3.5 w-3.5" />
                  </button>
                </div>
              ))}
            </div>
          </div>
        )}

        {tab === "agent_logs" && (
          <>
            <div className="space-y-3 md:hidden">
              {agentLogs.map((l) => (
                <div key={l.id} className="card-surface p-4 text-xs">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-bold text-navy-900">{l.agent_name}</span>
                    <StatusBadge label={l.execution_status} tone={l.execution_status === "success" ? "emerald" : "red"} />
                  </div>
                  <p className="mt-1 text-slate-700">{l.action}</p>
                  <p className="mt-1 font-mono text-[11px] text-slate-500">
                    {l.input_reference} · {l.execution_time_ms} ms
                  </p>
                </div>
              ))}
            </div>
            <div className="card-surface hidden overflow-x-auto md:block">
              <table className="w-full text-left text-xs">
                <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
                  <tr>
                    <th className="px-4 py-3">Agent</th>
                    <th className="px-4 py-3">Action</th>
                    <th className="px-4 py-3">Target</th>
                    <th className="px-4 py-3">Status</th>
                    <th className="px-4 py-3">Duration</th>
                    <th className="px-4 py-3">Timestamp</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {agentLogs.map((l) => (
                    <tr key={l.id}>
                      <td className="px-4 py-2.5 font-bold text-navy-900">{l.agent_name}</td>
                      <td className="px-4 py-2.5 text-slate-700">{l.action}</td>
                      <td className="px-4 py-2.5 font-mono text-slate-500">{l.input_reference}</td>
                      <td className="px-4 py-2.5">
                        <StatusBadge
                          label={l.execution_status}
                          tone={l.execution_status === "success" ? "emerald" : "red"}
                        />
                      </td>
                      <td className="px-4 py-2.5 text-slate-600">{l.execution_time_ms} ms</td>
                      <td className="px-4 py-2.5 text-slate-400">{new Date(l.created_at).toLocaleString()}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </>
        )}
      </div>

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
