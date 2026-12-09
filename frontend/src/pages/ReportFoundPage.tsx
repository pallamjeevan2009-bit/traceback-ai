import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, Lock, UploadCloud } from "lucide-react";
import { AlertBanner } from "../components/UiPrimitives";
import { api } from "../services/api";
import { ITEM_CATEGORIES, type Organization, type ReportSubmissionResponse } from "../types";
import { getErrorMessage } from "../utils/errors";

export function ReportFoundPage() {
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [files, setFiles] = useState<File[]>([]);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submittedReport, setSubmittedReport] = useState<ReportSubmissionResponse | null>(null);

  const [form, setForm] = useState({
    item_name: "",
    category: "Bags",
    description: "",
    found_date: new Date().toISOString().slice(0, 10),
    found_time: "14:00",
    found_location: "",
    city: "",
    storage_location: "",
    item_condition: "good",
    colour: "",
    brand: "",
    public_features: "",
    private_features: "",
    organization_id: "",
  });

  useEffect(() => {
    api.get<Organization[]>("/api/organizations").then((r) => setOrgs(r.data)).catch(() => {});
  }, []);

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const fd = new FormData();
      const isoFoundAt = new Date(`${form.found_date}T${form.found_time}:00`).toISOString();
      fd.append("item_name", form.item_name);
      fd.append("category", form.category);
      fd.append("description", form.description);
      fd.append("colour", form.colour);
      fd.append("private_features", form.private_features);
      fd.append("found_location", form.found_location);
      fd.append("city", form.city);
      fd.append("storage_location", form.storage_location);
      fd.append("item_condition", form.item_condition);
      fd.append("found_at", isoFoundAt);
      fd.append("run_sync", "true");
      if (form.brand) fd.append("brand", form.brand);
      if (form.public_features) fd.append("public_features", form.public_features);
      if (form.organization_id) fd.append("organization_id", form.organization_id);
      files.forEach((f) => fd.append("images", f));

      const res = await api.post<ReportSubmissionResponse>("/api/found-items", fd);
      setSubmittedReport(res.data);
    } catch (err: unknown) {
      setError(getErrorMessage(err, "Failed to submit found item report."));
    } finally {
      setSubmitting(false);
    }
  };

  if (submittedReport) {
    return (
      <div className="mx-auto max-w-2xl px-4 py-14">
        <div className="card-surface p-8 text-center" role="status">
          <div className="mx-auto flex h-14 w-14 items-center justify-center rounded-2xl bg-emerald-100 text-emerald-700">
            <CheckCircle2 className="h-8 w-8" aria-hidden="true" />
          </div>
          <h1 className="mt-4 text-2xl font-bold text-navy-900">Found Item Logged Securely</h1>
          <p className="mt-2 text-sm text-slate-600">
            Found ID: <span className="font-mono font-bold text-navy-900">{submittedReport.report_code}</span>
          </p>
          <p className="mt-2 text-xs text-slate-500">
            AI Matchmaking Result: <span className="font-semibold text-blue-700">{submittedReport.ai_pipeline_dispatch}</span>
          </p>
          <div className="mt-6 flex justify-center gap-3">
            <Link to="/dashboard" className="btn-primary">
              View Potential Matches
            </Link>
            <button type="button" onClick={() => setSubmittedReport(null)} className="btn-secondary">
              Submit Another Found Item
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-6 sm:py-10">
      <div className="card-surface p-5 sm:p-8">
        <h1 className="text-2xl font-bold text-navy-900">Report a Found Item</h1>
        <p className="mt-1 text-sm text-slate-500">
          Help return a lost belonging safely. Private identifying details are encrypted and hidden from claimants.
        </p>

        {error && (
          <div className="mt-4">
            <AlertBanner message={error} variant="error" />
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="found-item-name" className="block text-xs font-semibold text-slate-700">Found Item Name *</label>
              <input
                id="found-item-name"
                type="text"
                required
                value={form.item_name}
                onChange={(e) => setForm({ ...form, item_name: e.target.value })}
                placeholder="e.g., Black Canvas Backpack"
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="found-category" className="block text-xs font-semibold text-slate-700">Category *</label>
              <select
                id="found-category"
                value={form.category}
                onChange={(e) => setForm({ ...form, category: e.target.value })}
                className="input-field mt-1"
              >
                {ITEM_CATEGORIES.map((c) => (
                  <option key={c} value={c}>{c}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="found-description" className="block text-xs font-semibold text-slate-700">General Public Description *</label>
            <textarea
              id="found-description"
              rows={2}
              required
              minLength={5}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="General appearance without revealing private proof details..."
              className="input-field mt-1"
            />
          </div>

          <div className="rounded-2xl border border-amber-200 bg-amber-50/70 p-4 space-y-3">
            <div className="flex items-center gap-2 text-xs font-bold text-amber-900">
              <Lock className="h-4 w-4 text-amber-700" aria-hidden="true" />
              Encrypted Ownership Verification Secrets (Never Shown Publicly)
            </div>
            <div>
              <label htmlFor="found-private-features" className="block text-xs font-semibold text-amber-900">
                Private Identifying Features *
              </label>
              <textarea
                id="found-private-features"
                rows={2}
                required
                minLength={3}
                value={form.private_features}
                onChange={(e) => setForm({ ...form, private_features: e.target.value })}
                placeholder="e.g., Blue carabiner on front pocket, NASA sticker inside, name tag reading Maya..."
                className="input-field mt-1 bg-white"
              />
            </div>
            <div>
              <label htmlFor="found-storage-location" className="block text-xs font-semibold text-amber-900">
                Current Storage Location * (Restricted)
              </label>
              <input
                id="found-storage-location"
                type="text"
                required
                value={form.storage_location}
                onChange={(e) => setForm({ ...form, storage_location: e.target.value })}
                placeholder="e.g., Library Main Security Desk Locker #4"
                className="input-field mt-1 bg-white"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label htmlFor="found-colour" className="block text-xs font-semibold text-slate-700">Primary Colour *</label>
              <input
                id="found-colour"
                type="text"
                required
                value={form.colour}
                onChange={(e) => setForm({ ...form, colour: e.target.value })}
                placeholder="e.g., Black"
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="found-brand" className="block text-xs font-semibold text-slate-700">Brand (Optional)</label>
              <input
                id="found-brand"
                type="text"
                value={form.brand}
                onChange={(e) => setForm({ ...form, brand: e.target.value })}
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="found-condition" className="block text-xs font-semibold text-slate-700">Item Condition</label>
              <select
                id="found-condition"
                value={form.item_condition}
                onChange={(e) => setForm({ ...form, item_condition: e.target.value })}
                className="input-field mt-1"
              >
                <option value="new">Like New</option>
                <option value="good">Good</option>
                <option value="fair">Fair / Worn</option>
                <option value="damaged">Damaged</option>
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="found-date" className="block text-xs font-semibold text-slate-700">Found Date *</label>
              <input
                id="found-date"
                type="date"
                required
                value={form.found_date}
                onChange={(e) => setForm({ ...form, found_date: e.target.value })}
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="found-time" className="block text-xs font-semibold text-slate-700">Found Time *</label>
              <input
                id="found-time"
                type="time"
                required
                value={form.found_time}
                onChange={(e) => setForm({ ...form, found_time: e.target.value })}
                className="input-field mt-1"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label htmlFor="found-location" className="block text-xs font-semibold text-slate-700">Found Location *</label>
              <input
                id="found-location"
                type="text"
                required
                value={form.found_location}
                onChange={(e) => setForm({ ...form, found_location: e.target.value })}
                placeholder="e.g., University Library"
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="found-city" className="block text-xs font-semibold text-slate-700">City *</label>
              <input
                id="found-city"
                type="text"
                required
                value={form.city}
                onChange={(e) => setForm({ ...form, city: e.target.value })}
                placeholder="e.g., Metro City"
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="found-org" className="block text-xs font-semibold text-slate-700">Organization / Event</label>
              <select
                id="found-org"
                value={form.organization_id}
                onChange={(e) => setForm({ ...form, organization_id: e.target.value })}
                className="input-field mt-1"
              >
                <option value="">None / Public</option>
                {orgs.map((o) => (
                  <option key={o.id} value={o.id}>{o.organization_name}</option>
                ))}
              </select>
            </div>
          </div>

          <div>
            <label htmlFor="found-images" className="block text-xs font-semibold text-slate-700">Upload Photos (Optional, up to 5)</label>
            <label
              htmlFor="found-images"
              className="mt-1 flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50 p-6 transition hover:border-blue-500"
            >
              <UploadCloud className="h-8 w-8 text-blue-600" aria-hidden="true" />
              <span className="mt-2 text-xs font-semibold text-slate-700">
                {files.length > 0 ? `${files.length} image(s) selected` : "Click to upload JPEG, PNG, or WEBP"}
              </span>
              <input
                id="found-images"
                type="file"
                multiple
                accept="image/jpeg,image/png,image/webp"
                onChange={(e) => setFiles(Array.from(e.target.files || []).slice(0, 5))}
                className="sr-only"
              />
            </label>
          </div>

          <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
            {submitting ? "Running AI Analysis & Matching..." : "Submit Found Item Report"}
          </button>
        </form>
      </div>
    </div>
  );
}
