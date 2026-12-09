import React, { useEffect, useState } from "react";
import { Building2, CheckCircle2, MapPin, Package, Users } from "lucide-react";
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { KpiCard, StatusBadge } from "../components/UiPrimitives";
import { useAuth } from "../context/AuthContext";
import { api } from "../services/api";
import type { OrganizationDashboardData } from "../types";

export function OrganizationDashboard() {
  const { refreshUser } = useAuth();
  const [data, setData] = useState<OrganizationDashboardData | null>(null);
  const [creating, setCreating] = useState(false);
  const [form, setForm] = useState({
    organization_name: "",
    organization_type: "university",
    address: "",
    city: "",
    contact_email: "",
  });

  const load = async () => {
    const res = await api.get<OrganizationDashboardData>("/api/organizations/dashboard");
    setData(res.data);
  };

  useEffect(() => {
    let active = true;
    api.get<OrganizationDashboardData>("/api/organizations/dashboard").then((res) => {
      if (active) setData(res.data);
    });
    return () => {
      active = false;
    };
  }, []);

  const createOrg = async (e: React.FormEvent) => {
    e.preventDefault();
    setCreating(true);
    try {
      await api.post("/api/organizations", form);
      await refreshUser();
      await load();
    } finally {
      setCreating(false);
    }
  };

  if (!data) {
    return (
      <div className="mx-auto max-w-7xl px-4 py-10 text-sm text-slate-500" role="status">
        Loading organization console...
      </div>
    );
  }

  if (!data.organization) {
    return (
      <div className="mx-auto max-w-xl px-4 py-12">
        <div className="card-surface p-8">
          <Building2 className="h-8 w-8 text-blue-600" aria-hidden="true" />
          <h1 className="mt-3 text-2xl font-bold text-navy-900">Register Your Organization</h1>
          <p className="mt-1 text-sm text-slate-500">Create an institutional Lost &amp; Found hub for your campus, mall, airport, or event.</p>
          <form onSubmit={createOrg} className="mt-6 space-y-4">
            <div>
              <label htmlFor="org-name" className="block text-xs font-semibold text-slate-700">Organization Name *</label>
              <input
                id="org-name"
                type="text"
                required
                placeholder="Organization Name"
                value={form.organization_name}
                onChange={(e) => setForm({ ...form, organization_name: e.target.value })}
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="org-type" className="block text-xs font-semibold text-slate-700">Organization Type</label>
              <select
                id="org-type"
                value={form.organization_type}
                onChange={(e) => setForm({ ...form, organization_type: e.target.value })}
                className="input-field mt-1"
              >
                <option value="university">University / College</option>
                <option value="airport">Airport / Transit</option>
                <option value="mall">Shopping Mall</option>
                <option value="corporate">Corporate Office</option>
                <option value="event">Public Event / Festival</option>
              </select>
            </div>
            <div>
              <label htmlFor="org-address" className="block text-xs font-semibold text-slate-700">Address *</label>
              <input
                id="org-address"
                type="text"
                required
                placeholder="Address"
                value={form.address}
                onChange={(e) => setForm({ ...form, address: e.target.value })}
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="org-city" className="block text-xs font-semibold text-slate-700">City *</label>
              <input
                id="org-city"
                type="text"
                required
                placeholder="City"
                value={form.city}
                onChange={(e) => setForm({ ...form, city: e.target.value })}
                className="input-field mt-1"
              />
            </div>
            <div>
              <label htmlFor="org-email" className="block text-xs font-semibold text-slate-700">Contact Email *</label>
              <input
                id="org-email"
                type="email"
                required
                placeholder="Contact Email"
                value={form.contact_email}
                onChange={(e) => setForm({ ...form, contact_email: e.target.value })}
                className="input-field mt-1"
              />
            </div>
            <button type="submit" disabled={creating} className="btn-primary w-full">
              {creating ? "Creating..." : "Create Organization"}
            </button>
          </form>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-7xl px-4 py-8 sm:px-6 lg:px-8 space-y-6">
      <div className="card-surface p-6 flex flex-wrap items-center justify-between gap-4">
        <div>
          <span className="text-xs font-bold uppercase tracking-wider text-blue-700">{data.organization.organization_type}</span>
          <h1 className="text-2xl font-bold text-navy-900">{data.organization.organization_name}</h1>
          <p className="text-xs text-slate-500">
            {data.organization.address}, {data.organization.city} · {data.organization.contact_email}
          </p>
        </div>
      </div>

      <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
        <KpiCard label="Total Reports" value={data.stats.total_reports} icon={Package} />
        <KpiCard label="Items in Custody" value={data.stats.items_in_custody} icon={MapPin} />
        <KpiCard label="Pending Claims" value={data.stats.pending_claims} icon={Package} />
        <KpiCard label="Successful Recoveries" value={data.stats.successful_recoveries} icon={CheckCircle2} valueClassName="text-emerald-700" />
        <KpiCard label="Authorized Staff" value={data.stats.staff_count} icon={Users} />
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="card-surface p-6">
          <h2 className="text-sm font-bold text-navy-900">Premises Location Hotspots</h2>
          <div className="mt-4 h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={data.location_analytics}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="location" tick={{ fontSize: 11 }} />
                <YAxis allowDecimals={false} tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="reports" fill="#1e3a8a" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="card-surface p-6">
          <h2 className="text-sm font-bold text-navy-900">Authorized Organization Staff</h2>
          <div className="mt-4 space-y-2">
            {data.staff.map((st) => (
              <div key={st.id} className="flex items-center justify-between rounded-xl border border-slate-100 bg-slate-50 p-3 text-xs">
                <div>
                  <strong className="text-navy-900">{st.full_name}</strong>
                  <p className="text-slate-500">{st.email}</p>
                </div>
                <StatusBadge label={st.role.replace("_", " ").toUpperCase()} tone="blue" />
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="card-surface p-5 sm:p-6">
        <h2 className="text-sm font-bold text-navy-900">Items in Custody &amp; Premises Reports</h2>
        <div className="mt-4 space-y-3 md:hidden">
          {data.custody_items.map((item) => (
            <div key={item.id} className="rounded-xl border border-slate-200 bg-slate-50/60 p-3.5 text-xs">
              <div className="flex items-center justify-between gap-2">
                <span className="font-mono text-slate-500">{item.report_code}</span>
                <StatusBadge label={item.status.toUpperCase()} tone="blue" />
              </div>
              <p className="mt-1 font-bold text-navy-900">{item.item_name}</p>
              <p className="text-slate-600">Found: {item.found_location}</p>
              <p className="font-medium text-blue-700">Storage: {item.storage_location}</p>
            </div>
          ))}
        </div>
        <div className="mt-4 hidden overflow-x-auto md:block">
          <table className="w-full text-left text-xs">
            <thead className="border-b border-slate-200 bg-slate-50 text-slate-600">
              <tr>
                <th className="px-4 py-3">Report Code</th>
                <th className="px-4 py-3">Item</th>
                <th className="px-4 py-3">Found Location</th>
                <th className="px-4 py-3">Storage Locker / Desk</th>
                <th className="px-4 py-3">Status</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.custody_items.map((item) => (
                <tr key={item.id}>
                  <td className="px-4 py-3 font-mono text-slate-500">{item.report_code}</td>
                  <td className="px-4 py-3 font-semibold text-navy-900">{item.item_name}</td>
                  <td className="px-4 py-3 text-slate-600">{item.found_location}</td>
                  <td className="px-4 py-3 font-medium text-blue-700">{item.storage_location}</td>
                  <td className="px-4 py-3 uppercase font-semibold">{item.status}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
