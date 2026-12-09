import { useCallback, useEffect, useState } from "react";
import { Search, MapPin, Calendar, Shield } from "lucide-react";
import { EmptyState } from "../components/UiPrimitives";
import { api, getImageUrl } from "../services/api";
import { ITEM_CATEGORIES, type FoundItem, type LostItem } from "../types";

export function BrowseItemsPage() {
  const [tab, setTab] = useState<"lost" | "found">("lost");
  const [category, setCategory] = useState("");
  const [search, setSearch] = useState("");
  const [lostItems, setLostItems] = useState<LostItem[]>([]);
  const [foundItems, setFoundItems] = useState<FoundItem[]>([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params: Record<string, string> = {};
      if (category) params.category = category;
      if (search.trim()) params.search = search.trim();
      const [lostRes, foundRes] = await Promise.all([
        api.get<LostItem[]>("/api/lost-items", { params }),
        api.get<FoundItem[]>("/api/found-items", { params }),
      ]);
      setLostItems(lostRes.data);
      setFoundItems(foundRes.data);
    } finally {
      setLoading(false);
    }
  }, [category, search]);

  useEffect(() => {
    let active = true;
    const params: Record<string, string> = {};
    if (category) params.category = category;
    if (search.trim()) params.search = search.trim();
    Promise.all([
      api.get<LostItem[]>("/api/lost-items", { params }),
      api.get<FoundItem[]>("/api/found-items", { params }),
    ])
      .then(([lostRes, foundRes]) => {
        if (!active) return;
        setLostItems(lostRes.data);
        setFoundItems(foundRes.data);
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [category, search]);

  const activeList: (LostItem | FoundItem)[] = tab === "lost" ? lostItems : foundItems;

  return (
    <div className="mx-auto max-w-7xl px-4 py-10 sm:px-6 lg:px-8">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-navy-900">Browse Lost &amp; Found Reports</h1>
          <p className="text-sm text-slate-500">
            Public directory with PII redaction and hidden found-item verification details.
          </p>
        </div>
        <div role="tablist" aria-label="Report type filter" className="flex w-full rounded-xl border border-slate-200 bg-white p-1 sm:w-auto">
          <button
            type="button"
            role="tab"
            aria-selected={tab === "lost"}
            onClick={() => setTab("lost")}
            className={`flex-1 rounded-lg px-4 py-2 text-xs font-semibold sm:flex-initial ${
              tab === "lost" ? "bg-navy-900 text-white" : "text-slate-600"
            }`}
          >
            Lost Items ({lostItems.length})
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={tab === "found"}
            onClick={() => setTab("found")}
            className={`flex-1 rounded-lg px-4 py-2 text-xs font-semibold sm:flex-initial ${
              tab === "found" ? "bg-navy-900 text-white" : "text-slate-600"
            }`}
          >
            Found Items ({foundItems.length})
          </button>
        </div>
      </div>

      <div className="mt-6 flex flex-col gap-3 sm:flex-row sm:flex-wrap">
        <div className="relative w-full sm:flex-1 sm:min-w-64">
          <label htmlFor="browse-search" className="sr-only">
            Search reports
          </label>
          <Search className="absolute left-3 top-3 h-4 w-4 text-slate-400" aria-hidden="true" />
          <input
            id="browse-search"
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            onKeyDown={(e) => e.key === "Enter" && load()}
            placeholder="Search by item name, description, or location..."
            className="input-field pl-9"
          />
        </div>
        <label htmlFor="browse-category" className="sr-only">
          Filter by category
        </label>
        <select
          id="browse-category"
          value={category}
          onChange={(e) => setCategory(e.target.value)}
          className="input-field w-full sm:w-56"
        >
          <option value="">All Categories</option>
          {ITEM_CATEGORIES.map((c) => (
            <option key={c} value={c}>
              {c}
            </option>
          ))}
        </select>
        <button type="button" onClick={load} className="btn-primary w-full sm:w-auto">
          Search
        </button>
      </div>

      {loading ? (
        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3" role="status" aria-label="Loading items">
          {[1, 2, 3].map((i) => (
            <div key={i} className="h-64 animate-pulse rounded-2xl bg-slate-200/70" />
          ))}
        </div>
      ) : activeList.length === 0 ? (
        <div className="mt-8">
          <EmptyState message={`No ${tab} reports match your current filters.`} />
        </div>
      ) : (
        <div className="mt-8 grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {activeList.map((item) => {
            const isLost = "lost_location" in item;
            const loc = isLost ? item.lost_location : item.found_location;
            const dateVal = isLost ? item.lost_at : item.found_at;
            return (
              <article key={item.id} className="card-surface overflow-hidden flex flex-col">
                {item.images?.[0]?.image_url ? (
                  <img
                    src={getImageUrl(item.images[0].image_url)}
                    alt={item.item_name}
                    className="h-44 w-full object-cover border-b border-slate-100"
                  />
                ) : (
                  <div className="flex h-36 items-center justify-center bg-slate-100 text-xs font-medium text-slate-400">
                    No photo uploaded
                  </div>
                )}
                <div className="p-5 flex-1 flex flex-col justify-between">
                  <div>
                    <div className="flex items-center justify-between gap-2">
                      <span className="rounded-md bg-blue-50 px-2 py-0.5 text-[11px] font-bold text-blue-700">
                        {item.category}
                      </span>
                      <span className="text-[11px] font-mono text-slate-400">{item.report_code}</span>
                    </div>
                    <h2 className="mt-2 text-base font-bold text-navy-900">{item.item_name}</h2>
                    <p className="mt-1 text-xs text-slate-600 line-clamp-2">{item.description}</p>
                  </div>
                  <div className="mt-4 space-y-1 border-t border-slate-100 pt-3 text-xs text-slate-500">
                    <div className="flex items-center gap-1.5">
                      <MapPin className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                      {loc}, {item.city}
                    </div>
                    <div className="flex items-center gap-1.5">
                      <Calendar className="h-3.5 w-3.5 text-slate-400" aria-hidden="true" />
                      {new Date(dateVal).toLocaleDateString()}
                    </div>
                    {!isLost && (
                      <div className="flex items-center gap-1.5 text-emerald-700 font-medium">
                        <Shield className="h-3.5 w-3.5" aria-hidden="true" />
                        Private features protected for verification
                      </div>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}
    </div>
  );
}
