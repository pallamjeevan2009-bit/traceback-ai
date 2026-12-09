import { Link, useLocation } from "react-router-dom";
import { Home, LayoutDashboard, PlusCircle, Search, ShieldCheck } from "lucide-react";
import { useAuth } from "../context/AuthContext";

export function MobileBottomNav() {
  const { user } = useAuth();
  const { pathname } = useLocation();

  const dashboardPath =
    user?.role === "admin"
      ? "/admin"
      : user?.role === "org_manager"
      ? "/organization"
      : user?.role === "recovery_agent"
      ? "/recovery-agent"
      : user
      ? "/dashboard"
      : "/login";

  const items = [
    { to: "/", label: "Home", icon: Home, active: pathname === "/" },
    { to: "/browse", label: "Browse", icon: Search, active: pathname === "/browse" },
    { to: "/report-lost", label: "Lost", icon: PlusCircle, active: pathname === "/report-lost" },
    { to: "/report-found", label: "Found", icon: ShieldCheck, active: pathname === "/report-found" },
    {
      to: dashboardPath,
      label: user ? "Dashboard" : "Sign In",
      icon: LayoutDashboard,
      active: ["/dashboard", "/admin", "/organization", "/recovery-agent", "/login"].includes(pathname),
    },
  ];

  return (
    <nav
      aria-label="Mobile bottom navigation"
      className="fixed inset-x-0 bottom-0 z-40 border-t border-slate-200 bg-white/95 backdrop-blur-md md:hidden"
    >
      <div className="grid grid-cols-5">
        {items.map((item) => {
          const Icon = item.icon;
          return (
            <Link
              key={item.label}
              to={item.to}
              aria-current={item.active ? "page" : undefined}
              className={`flex min-h-[56px] flex-col items-center justify-center gap-0.5 px-1 py-1.5 text-[11px] font-semibold transition ${
                item.active ? "text-blue-700" : "text-slate-500 hover:text-navy-900"
              }`}
            >
              <Icon className={`h-5 w-5 ${item.active ? "text-blue-700" : "text-slate-500"}`} aria-hidden="true" />
              <span className="truncate">{item.label}</span>
            </Link>
          );
        })}
      </div>
    </nav>
  );
}
