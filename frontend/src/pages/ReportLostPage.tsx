import React, { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Camera, CheckCircle2, Sparkles, UploadCloud } from "lucide-react";
import { AlertBanner } from "../components/UiPrimitives";
import { api } from "../services/api";
import {
  ITEM_CATEGORIES,
  type AiImagePreview,
  type Organization,
  type ReportSubmissionResponse,
} from "../types";
import { getErrorMessage } from "../utils/errors";

export function ReportLostPage() {
  const [orgs, setOrgs] = useState<Organization[]>([]);
  const [files, setFiles] = useState<File[]>([]);
  const [aiPreview, setAiPreview] = useState<AiImagePreview | null>(null);
  const [analyzingPreview, setAnalyzingPreview] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [submittedReport, setSubmittedReport] = useState<ReportSubmissionResponse | null>(null);

  const [form, setForm] = useState({
    item_name: "",
    category: "Bags",
    description: "",
    lost_date: new Date().toISOString().slice(0, 10),
    lost_time: "12:00",
    lost_location: "",
    city: "",
    distinctive_features: "",
    colour: "",
    brand: "",
    contact_preference: "in_app",
    organization_id: "",
  });

  useEffect(() => {
    api.get<Organization[]>("/api/organizations").then((r) => setOrgs(r.data)).catch(() => {});
  }, []);

  const handleImageChange = async (e: React.ChangeEvent<HTMLInputElement>) => {
    const selected = Array.from(e.target.files || []).slice(0, 5);
    setFiles(selected);
    if (selected.length > 0) {
      setAnalyzingPreview(true);
      try {
        const fd = new FormData();
        fd.append("file", selected[0]);
        if (form.item_name) fd.append("item_name", form.item_name);
        if (form.category) fd.append("category", form.category);
        const res = await api.post<AiImagePreview>("/api/ai/preview-image", fd);
        setAiPreview(res.data);
        if (!form.colour && res.data.primary_color) {
          setForm((prev) => ({ ...prev, colour: res.data.primary_color }));
        }
      } catch {
        // ignore preview error
      } finally {
        setAnalyzingPreview(false);
      }
    }
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setError(null);
    setSubmitting(true);
    try {
      const fd = new FormData();
      const isoLostAt = new Date(`${form.lost_date}T${form.lost_time}:00`).toISOString();
      fd.append("item_name", form.item_name);
      fd.append("category", form.category);
      fd.append("description", form.description);
      fd.append("colour", form.colour);
      fd.append("lost_location", form.lost_location);
      fd.append("city", form.city);
      fd.append("lost_at", isoLostAt);
      fd.append("contact_preference", form.contact_preference);
      fd.append("run_sync", "true");
      if (form.brand) fd.append("brand", form.brand);
      if (form.distinctive_features) fd.append("distinctive_features", form.distinctive_features);
      if (form.organization_id) fd.append("organization_id", form.organization_id);
      files.forEach((f) => fd.append("images", f));

      const res = await api.post<ReportSubmissionResponse>("/api/lost-items", fd);
      setSubmittedReport(res.data);
    } catch (err: unknown) {
      setError(getErrorMessage(err, "Failed to submit lost item report."));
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
          <h1 className="mt-4 text-2xl font-bold text-navy-900">Lost Item Report Confirmed</h1>
          <p className="mt-2 text-sm text-slate-600">
            Report ID: <span className="font-mono font-bold text-navy-900">{submittedReport.report_code}</span>
          </p>
          <p className="mt-2 text-xs text-slate-500">
            AI Pipeline Status: <span className="font-semibold text-blue-700">{submittedReport.ai_pipeline_dispatch}</span>
          </p>
          <div className="mt-6 flex justify-center gap-3">
            <Link to="/dashboard" className="btn-primary">
              Go to Dashboard &amp; View Matches
            </Link>
            <button type="button" onClick={() => setSubmittedReport(null)} className="btn-secondary">
              Report Another Item
            </button>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-4 py-6 sm:py-10">
      <div className="card-surface p-5 sm:p-8">
        <h1 className="text-2xl font-bold text-navy-900">Report a Lost Item</h1>
        <p className="mt-1 text-sm text-slate-500">
          Upload photos and item details. Our AI agents automatically extract visual characteristics and search found reports.
        </p>

        {error && (
          <div className="mt-4">
            <AlertBanner message={error} variant="error" />
          </div>
        )}

        <form onSubmit={handleSubmit} className="mt-6 space-y-5">
          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="lost-item-name" className="block text-xs font-semibold text-slate-700">Item Name *</label>
              <input
                id="lost-item-name"
                type="text"
                required
                value={form.item_name}
                onChange={(e) => setForm({ ...form, item_name: e.target.value })}
                placeholder="e.g., Black Backpack"
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="lost-category" className="block text-xs font-semibold text-slate-700">Category *</label>
              <select
                id="lost-category"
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
            <label htmlFor="lost-description" className="block text-xs font-semibold text-slate-700">Detailed Description *</label>
            <textarea
              id="lost-description"
              rows={3}
              required
              minLength={5}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Describe appearance, contents, stickers, scratches, or special identifiers..."
              className="input-field mt-1"
            />
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label htmlFor="lost-colour" className="block text-xs font-semibold text-slate-700">Primary Colour *</label>
              <input
                id="lost-colour"
                type="text"
                required
                value={form.colour}
                onChange={(e) => setForm({ ...form, colour: e.target.value })}
                placeholder="e.g., Black"
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="lost-brand" className="block text-xs font-semibold text-slate-700">Brand (Optional)</label>
              <input
                id="lost-brand"
                type="text"
                value={form.brand}
                onChange={(e) => setForm({ ...form, brand: e.target.value })}
                placeholder="e.g., North Face"
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="lost-contact-pref" className="block text-xs font-semibold text-slate-700">Contact Preference</label>
              <select
                id="lost-contact-pref"
                value={form.contact_preference}
                onChange={(e) => setForm({ ...form, contact_preference: e.target.value })}
                className="input-field mt-1"
              >
                <option value="in_app">Protected In-App Messaging</option>
                <option value="email">Email Notifications</option>
              </select>
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div>
              <label htmlFor="lost-date" className="block text-xs font-semibold text-slate-700">Lost Date *</label>
              <input
                id="lost-date"
                type="date"
                required
                value={form.lost_date}
                onChange={(e) => setForm({ ...form, lost_date: e.target.value })}
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="lost-time" className="block text-xs font-semibold text-slate-700">Approximate Lost Time *</label>
              <input
                id="lost-time"
                type="time"
                required
                value={form.lost_time}
                onChange={(e) => setForm({ ...form, lost_time: e.target.value })}
                className="input-field mt-1"
              />
            </div>
          </div>

          <div className="grid gap-4 sm:grid-cols-3">
            <div>
              <label htmlFor="lost-location" className="block text-xs font-semibold text-slate-700">Lost Location *</label>
              <input
                id="lost-location"
                type="text"
                required
                value={form.lost_location}
                onChange={(e) => setForm({ ...form, lost_location: e.target.value })}
                placeholder="e.g., University Library 2nd Floor"
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="lost-city" className="block text-xs font-semibold text-slate-700">City *</label>
              <input
                id="lost-city"
                type="text"
                required
                value={form.city}
                onChange={(e) => setForm({ ...form, city: e.target.value })}
                placeholder="e.g., Metro City"
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="lost-org" className="block text-xs font-semibold text-slate-700">Organization (Optional)</label>
              <select
                id="lost-org"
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
            <label htmlFor="lost-features" className="block text-xs font-semibold text-slate-700">Additional Identifying Features</label>
            <input
              id="lost-features"
              type="text"
              value={form.distinctive_features}
              onChange={(e) => setForm({ ...form, distinctive_features: e.target.value })}
              placeholder="e.g., Blue carabiner clip on zipper, small silver pin"
              className="input-field mt-1"
            />
          </div>

          <div>
            <label htmlFor="lost-images" className="block text-xs font-semibold text-slate-700">Upload Item Photographs (Up to 5)</label>
            <label
              htmlFor="lost-images"
              className="mt-1 flex cursor-pointer flex-col items-center justify-center rounded-2xl border-2 border-dashed border-slate-300 bg-slate-50 p-6 transition hover:border-blue-500"
            >
              <UploadCloud className="h-8 w-8 text-blue-600" aria-hidden="true" />
              <span className="mt-2 text-xs font-semibold text-slate-700">
                {files.length > 0 ? `${files.length} image(s) selected` : "Click to upload JPEG, PNG, or WEBP"}
              </span>
              <input
                id="lost-images"
                type="file"
                multiple
                accept="image/jpeg,image/png,image/webp"
                onChange={handleImageChange}
                className="sr-only"
              />
            </label>

            {analyzingPreview && (
              <p className="mt-2 text-xs text-blue-600 font-medium" role="status">
                AI Image Intelligence analyzing photo...
              </p>
            )}

            {aiPreview && (
              <div className="mt-3 rounded-xl border border-violet-200 bg-violet-50/70 p-3.5 text-xs">
                <div className="flex items-center gap-1.5 font-bold text-violet-900">
                  <Sparkles className="h-4 w-4 text-violet-600" aria-hidden="true" />
                  AI Image Extraction ({aiPreview.analysis_source})
                </div>
                <div className="mt-1.5 grid gap-1 text-violet-800 sm:grid-cols-2">
                  <span>Primary Colour: <strong>{aiPreview.primary_color}</strong></span>
                  <span>Shape: <strong>{aiPreview.shape}</strong></span>
                  {aiPreview.brand_or_logo && <span>Brand: <strong>{aiPreview.brand_or_logo}</strong></span>}
                  {aiPreview.distinctive_characteristics && aiPreview.distinctive_characteristics.length > 0 && (
                    <span className="sm:col-span-2">
                      Cues: {aiPreview.distinctive_characteristics.join(", ")}
                    </span>
                  )}
                </div>
              </div>
            )}
          </div>

          <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
            <Camera className="h-4 w-4" aria-hidden="true" />
            {submitting ? "Submitting & Running AI Match Engine..." : "Submit Lost Item Report"}
          </button>
        </form>
      </div>
    </div>
  );
}
