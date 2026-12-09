import React, { useState } from "react";
import { MapPin, Send, CheckCircle2, X, Calendar, Shield } from "lucide-react";
import { api } from "../services/api";
import type { RecoveryCase } from "../types";
import { ModalShell } from "./ModalShell";

export function RecoveryTrackerModal({
  recoveryCase,
  currentUserId,
  currentUserRole,
  onClose,
  onUpdated,
}: {
  recoveryCase: RecoveryCase;
  currentUserId: string;
  currentUserRole: string;
  onClose: () => void;
  onUpdated: (updated: RecoveryCase) => void;
}) {
  const [current, setCurrent] = useState<RecoveryCase>(recoveryCase);
  const [msg, setMsg] = useState("");
  const [handoverLoc, setHandoverLoc] = useState(recoveryCase.handover_location || "");
  const [scheduledAt, setScheduledAt] = useState("");
  const [busy, setBusy] = useState(false);

  const sendMessage = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!msg.trim()) return;
    setBusy(true);
    try {
      const res = await api.post<RecoveryCase>(`/api/recovery/${current.id}/messages`, { message: msg });
      setCurrent(res.data);
      onUpdated(res.data);
      setMsg("");
    } finally {
      setBusy(false);
    }
  };

  const scheduleHandover = async () => {
    setBusy(true);
    try {
      const res = await api.put<RecoveryCase>(`/api/recovery/${current.id}/status`, {
        recovery_status: "Handover Scheduled",
        handover_location: handoverLoc,
        scheduled_at: scheduledAt ? new Date(scheduledAt).toISOString() : undefined,
        note: `Handover scheduled at ${handoverLoc}`,
      });
      setCurrent(res.data);
      onUpdated(res.data);
    } finally {
      setBusy(false);
    }
  };

  const confirmHandover = async () => {
    setBusy(true);
    try {
      const res = await api.post<RecoveryCase>(`/api/recovery/${current.id}/confirm`);
      setCurrent(res.data);
      onUpdated(res.data);
    } finally {
      setBusy(false);
    }
  };

  const stageIdx = current.stages.indexOf(current.recovery_status);
  const userAlreadyConfirmed =
    (currentUserId === current.claimant_id && current.claimant_confirmed) ||
    (currentUserId === current.finder_id && current.finder_confirmed) ||
    (currentUserRole === "recovery_agent" && current.agent_confirmed);

  return (
    <ModalShell titleId="recovery-modal-title" onClose={onClose} maxWidthClass="max-w-3xl">
      <div className="flex items-start justify-between border-b border-slate-100 pb-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-blue-700">
            {current.case_code} · {current.recovery_status}
          </span>
          <h2 id="recovery-modal-title" className="mt-1 text-xl font-bold text-navy-900">
            Recovery Case: {current.item_name}
          </h2>
          <p className="text-xs text-slate-500">
            Claimant: {current.claimant_name} · Finder: {current.finder_name} · Agent: {current.assigned_agent_name}
          </p>
        </div>
        <button
          type="button"
          onClick={onClose}
          aria-label="Close recovery tracker modal"
          className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"
        >
          <X className="h-5 w-5" />
        </button>
      </div>

      {/* 9-Stage Progress */}
      <div className="mt-5">
        <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">9-Stage Recovery Lifecycle</h4>
        <ol className="mt-3 grid grid-cols-3 gap-2 sm:grid-cols-9" aria-label="Recovery progress stages">
          {current.stages.map((st, idx) => {
            const reached = stageIdx >= idx;
            return (
              <li
                key={st}
                aria-current={stageIdx === idx ? "step" : undefined}
                className={`rounded-lg p-2 text-center text-[10px] font-semibold ${
                  reached ? "bg-blue-600 text-white" : "bg-slate-100 text-slate-500"
                }`}
              >
                {idx + 1}. {st}
              </li>
            );
          })}
        </ol>
      </div>

      {/* Handover Location & Scheduling */}
      {current.recovery_status !== "Case Closed" && (
        <div className="mt-5 rounded-xl border border-slate-200 bg-slate-50 p-4">
          <div className="flex items-center gap-2 text-sm font-semibold text-navy-900">
            <MapPin className="h-4 w-4 text-blue-600" aria-hidden="true" />
            Handover Coordination
          </div>
          <div className="mt-3 grid gap-3 sm:grid-cols-2">
            <div>
              <label htmlFor="handover-location-input" className="text-xs font-medium text-slate-600">
                Safe Public Handover Location
              </label>
              <input
                id="handover-location-input"
                type="text"
                value={handoverLoc}
                onChange={(e) => setHandoverLoc(e.target.value)}
                className="input-field mt-1"
              />
              <div className="mt-1.5 flex flex-wrap gap-1.5">
                {current.suggested_locations.map((loc) => (
                  <button
                    key={loc}
                    type="button"
                    onClick={() => setHandoverLoc(loc)}
                    className="rounded-md bg-white border border-slate-200 px-2 py-0.5 text-[11px] text-slate-600 hover:bg-blue-50"
                  >
                    {loc}
                  </button>
                ))}
              </div>
            </div>
            <div>
              <label htmlFor="handover-datetime-input" className="text-xs font-medium text-slate-600">
                Schedule Date &amp; Time
              </label>
              <div className="relative mt-1">
                <input
                  id="handover-datetime-input"
                  type="datetime-local"
                  value={scheduledAt}
                  onChange={(e) => setScheduledAt(e.target.value)}
                  className="input-field"
                />
              </div>
              <button
                type="button"
                disabled={busy || !handoverLoc.trim()}
                onClick={scheduleHandover}
                className="btn-secondary mt-2.5 w-full text-xs"
              >
                <Calendar className="h-3.5 w-3.5" aria-hidden="true" />
                Save Schedule &amp; Location
              </button>
            </div>
          </div>
        </div>
      )}

      {/* Protected Messaging */}
      <div className="mt-5">
        <h4 className="flex items-center gap-1.5 text-xs font-bold uppercase tracking-wider text-slate-500">
          <Shield className="h-3.5 w-3.5 text-blue-600" aria-hidden="true" />
          Protected Communication Channel
        </h4>
        <div className="mt-2 max-h-48 space-y-2 overflow-y-auto rounded-xl border border-slate-200 p-3 bg-slate-50/50">
          {current.messages.map((m, i) => (
            <div key={i} className="rounded-lg bg-white p-2.5 shadow-sm border border-slate-100">
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-bold text-navy-900">
                  {m.sender_name} ({m.sender_role})
                </span>
                <span className="text-slate-400">{new Date(m.timestamp).toLocaleString()}</span>
              </div>
              <p className="mt-1 text-xs text-slate-700">{m.message}</p>
            </div>
          ))}
        </div>
        {current.recovery_status !== "Case Closed" && (
          <form onSubmit={sendMessage} className="mt-2 flex gap-2">
            <label htmlFor="recovery-msg-input" className="sr-only">
              Message
            </label>
            <input
              id="recovery-msg-input"
              type="text"
              value={msg}
              onChange={(e) => setMsg(e.target.value)}
              placeholder="Coordinate handover details securely..."
              className="input-field"
            />
            <button type="submit" disabled={busy} aria-label="Send message" className="btn-primary px-4">
              <Send className="h-4 w-4" />
            </button>
          </form>
        )}
      </div>

      {/* Dual Confirmation */}
      <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-slate-100 pt-4">
        <div className="flex gap-3 text-xs">
          <span className={`rounded-full px-2.5 py-1 font-semibold ${current.claimant_confirmed ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"}`}>
            Claimant: {current.claimant_confirmed ? "Confirmed" : "Pending"}
          </span>
          <span className={`rounded-full px-2.5 py-1 font-semibold ${current.finder_confirmed ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"}`}>
            Finder: {current.finder_confirmed ? "Confirmed" : "Pending"}
          </span>
          <span className={`rounded-full px-2.5 py-1 font-semibold ${current.agent_confirmed ? "bg-emerald-100 text-emerald-800" : "bg-slate-100 text-slate-600"}`}>
            Agent: {current.agent_confirmed ? "Confirmed" : "Pending"}
          </span>
        </div>

        <div className="flex w-full flex-col-reverse gap-2 sm:w-auto sm:flex-row">
          <button type="button" onClick={onClose} className="btn-secondary w-full sm:w-auto">
            Close
          </button>
          {current.recovery_status !== "Case Closed" && !userAlreadyConfirmed && (
            <button type="button" disabled={busy} onClick={confirmHandover} className="btn-primary w-full bg-emerald-700 hover:bg-emerald-800 sm:w-auto">
              <CheckCircle2 className="h-4 w-4" aria-hidden="true" />
              Confirm Item Return
            </button>
          )}
        </div>
      </div>
    </ModalShell>
  );
}
