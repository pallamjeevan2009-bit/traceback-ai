import { X, Sparkles, ShieldAlert, CheckCircle2, ArrowRight } from "lucide-react";
import { getImageUrl } from "../services/api";
import type { MatchRecord } from "../types";
import { ModalShell } from "./ModalShell";

export function MatchDetailModal({
  match,
  onClose,
  onStartVerification,
  onReject,
  isClaimant,
}: {
  match: MatchRecord;
  onClose: () => void;
  onStartVerification: (matchId: string) => void;
  onReject: (matchId: string) => void;
  isClaimant: boolean;
}) {
  const scoreBars = [
    { label: "Image Similarity (30%)", value: match.image_score },
    { label: "Description Similarity (25%)", value: match.text_score },
    { label: "Category Match (10%)", value: match.category_score },
    { label: "Colour Match (10%)", value: match.colour_score },
    { label: "Location Proximity (10%)", value: match.location_score },
    { label: "Time Window (5%)", value: match.time_score },
    { label: "Distinctive Features (10%)", value: match.feature_score },
  ];

  return (
    <ModalShell titleId="match-modal-title" onClose={onClose} maxWidthClass="max-w-3xl">
        <div className="flex items-start justify-between border-b border-slate-100 pb-4">
          <div>
            <div className="flex items-center gap-2">
              <span className="rounded-full bg-blue-50 px-3 py-1 text-xs font-bold text-blue-700">
                {match.overall_score.toFixed(1)}% · {match.confidence_tier}
              </span>
              <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium text-slate-600 uppercase">
                {match.status}
              </span>
            </div>
            <h2 id="match-modal-title" className="mt-2 text-xl font-bold text-navy-900">
              AI Match Analysis: {match.lost_item.item_name} ↔ {match.found_item.item_name}
            </h2>
          </div>
          <button
            type="button"
            onClick={onClose}
            aria-label="Close match details"
            className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-slate-200 p-4">
            <span className="text-xs font-bold uppercase tracking-wider text-red-600">Lost Report ({match.lost_item.report_code})</span>
            <h3 className="mt-1 font-semibold text-slate-900">{match.lost_item.item_name}</h3>
            <p className="text-xs text-slate-500">
              {match.lost_item.category} · {match.lost_item.colour} · {match.lost_item.lost_location}
            </p>
            {match.lost_item.image_url && (
              <img
                src={getImageUrl(match.lost_item.image_url)}
                alt={match.lost_item.item_name}
                className="mt-3 h-40 w-full rounded-lg object-cover border border-slate-100"
              />
            )}
          </div>
          <div className="rounded-xl border border-slate-200 p-4">
            <span className="text-xs font-bold uppercase tracking-wider text-emerald-600">Found Report ({match.found_item.report_code})</span>
            <h3 className="mt-1 font-semibold text-slate-900">{match.found_item.item_name}</h3>
            <p className="text-xs text-slate-500">
              {match.found_item.category} · {match.found_item.colour} · {match.found_item.found_location}
            </p>
            {match.found_item.image_url && (
              <img
                src={getImageUrl(match.found_item.image_url)}
                alt={match.found_item.item_name}
                className="mt-3 h-40 w-full rounded-lg object-cover border border-slate-100"
              />
            )}
            <p className="mt-2 text-xs text-slate-500 italic">
              Private features &amp; storage location remain hidden until ownership verification succeeds.
            </p>
          </div>
        </div>

        <div className="mt-5 rounded-xl bg-slate-50 p-4 border border-slate-200/70">
          <div className="flex items-center gap-2 text-sm font-semibold text-navy-900">
            <Sparkles className="h-4 w-4 text-violet-600" />
            AI Explanation
          </div>
          <p className="mt-1.5 text-sm text-slate-700">{match.ai_explanation}</p>
        </div>

        <div className="mt-5 space-y-2.5">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500">7-Dimension Weighted Breakdown</h4>
          {scoreBars.map((bar) => (
            <div key={bar.label}>
              <div className="flex justify-between text-xs font-medium text-slate-700">
                <span>{bar.label}</span>
                <span>{bar.value.toFixed(1)}%</span>
              </div>
              <div className="mt-1 h-2 w-full overflow-hidden rounded-full bg-slate-100">
                <div
                  className="h-full rounded-full bg-gradient-to-r from-blue-600 to-violet-600"
                  style={{ width: `${Math.min(100, Math.max(0, bar.value))}%` }}
                />
              </div>
            </div>
          ))}
        </div>

        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <div className="rounded-xl border border-emerald-200 bg-emerald-50/50 p-3.5">
            <div className="flex items-center gap-1.5 text-xs font-bold text-emerald-800">
              <CheckCircle2 className="h-4 w-4" />
              Matching Characteristics
            </div>
            <ul className="mt-2 space-y-1 text-xs text-emerald-900">
              {match.matching_attributes.map((attr, idx) => (
                <li key={idx}>• {attr}</li>
              ))}
            </ul>
          </div>
          <div className="rounded-xl border border-amber-200 bg-amber-50/50 p-3.5">
            <div className="flex items-center gap-1.5 text-xs font-bold text-amber-800">
              <ShieldAlert className="h-4 w-4" />
              Noted Differences
            </div>
            <ul className="mt-2 space-y-1 text-xs text-amber-900">
              {match.differences.length === 0 ? (
                <li>• No major discrepancies detected</li>
              ) : (
                match.differences.map((d, idx) => <li key={idx}>• {d}</li>)
              )}
            </ul>
          </div>
        </div>

        <div className="mt-6 flex flex-col-reverse gap-2.5 border-t border-slate-100 pt-4 sm:flex-row sm:justify-end sm:gap-3">
          <button type="button" onClick={onClose} className="btn-secondary w-full sm:w-auto">
            Close
          </button>
          {match.status !== "rejected" && (
            <button type="button" onClick={() => onReject(match.id)} className="btn-secondary w-full text-red-600 hover:bg-red-50 sm:w-auto">
              Not My Item
            </button>
          )}
          {isClaimant && match.status !== "rejected" && (
            <button type="button" onClick={() => onStartVerification(match.id)} className="btn-primary w-full sm:w-auto">
              Start Ownership Verification
              <ArrowRight className="h-4 w-4" />
            </button>
          )}
        </div>
    </ModalShell>
  );
}
