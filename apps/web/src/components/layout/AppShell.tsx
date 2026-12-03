import React, { useEffect, useState } from "react";
import { Link, NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  FileCheck2,
  LayoutDashboard,
  LogOut,
  Menu,
  ScanSearch,
  Settings,
  Shield,
  Users,
  WifiOff,
  X,
} from "lucide-react";
import { useAuth } from "@/auth/AuthContext";
import { ThemeSwitcher } from "@/components/primitives/ThemeSwitcher";

interface NavItem {
  to: string;
  label: string;
  Icon: typeof LayoutDashboard;
  roles?: string[];
}

const NAV_ITEMS: NavItem[] = [
  { to: "/dashboard", label: "Overview", Icon: LayoutDashboard },
  { to: "/dashboard/authorizations", label: "Authorizations", Icon: FileCheck2 },
  { to: "/dashboard/scans", label: "Scan History", Icon: ScanSearch },
  { to: "/dashboard/scans/new", label: "New Scan", Icon: ScanSearch },
  { to: "/dashboard/moderator", label: "Review Queue", Icon: Shield, roles: ["moderator"] },
  { to: "/dashboard/admin", label: "Admin Console", Icon: Users, roles: ["admin"] },
  { to: "/dashboard/settings", label: "Settings", Icon: Settings },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, logout } = useAuth();
  const navigate = useNavigate();
  const [scrolled, setScrolled] = useState(false);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [offline, setOffline] = useState(
    typeof navigator !== "undefined" ? !navigator.onLine : false
  );

  useEffect(() => {
    const onScroll = () => setScrolled(window.scrollY > 8);
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    const goOnline = () => setOffline(false);
    const goOffline = () => setOffline(true);
    window.addEventListener("online", goOnline);
    window.addEventListener("offline", goOffline);
    return () => {
      window.removeEventListener("online", goOnline);
      window.removeEventListener("offline", goOffline);
    };
  }, []);

  useEffect(() => {
    if (!drawerOpen) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setDrawerOpen(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [drawerOpen]);

  const visibleNav = NAV_ITEMS.filter(
    (item) => !item.roles || (user && item.roles.includes(user.role))
  );

  const handleLogout = async () => {
    await logout();
    navigate("/login");
  };

  return (
    <div className="min-h-screen bg-bg text-text flex flex-col rx-instrument-bg">
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-50 focus:px-4 focus:py-2 focus:rounded-md focus:bg-accent focus:text-accent-ink focus:font-medium"
      >
        Skip to main content
      </a>

      {offline && (
        <div
          role="status"
          aria-live="polite"
          className="bg-sev-medium/15 border-b border-sev-medium/40 px-4 py-2 text-13 flex items-center justify-center gap-2 text-text"
        >
          <WifiOff className="w-4 h-4 text-sev-medium" aria-hidden="true" />
          <span>You appear to be offline. Live telemetry will resume when reconnected.</span>
        </div>
      )}

      <header
        className={`sticky top-0 z-40 border-b transition-[background-color,backdrop-filter,border-color] duration-240 ${
          scrolled
            ? "bg-surface/85 backdrop-blur-md border-border"
            : "bg-bg border-border/60"
        }`}
      >
        <div className="max-w-shell mx-auto px-4 sm:px-6 h-16 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              onClick={() => setDrawerOpen(true)}
              aria-label="Open navigation menu"
              className="lg:hidden min-w-[44px] min-h-[44px] inline-flex items-center justify-center rounded-md border border-border bg-surface text-text"
            >
              <Menu className="w-5 h-5" aria-hidden="true" />
            </button>
            <Link to="/dashboard" className="flex items-center gap-2.5 min-w-0">
              <span className="w-8 h-8 rounded-md bg-accent/15 border border-accent/40 flex items-center justify-center text-accent shrink-0">
                <Activity className="w-4 h-4" aria-hidden="true" />
              </span>
              <span className="font-heading font-semibold text-16 tracking-tight truncate">
                ReconX
              </span>
            </Link>
          </div>

          <nav aria-label="Primary navigation" className="hidden lg:flex items-center gap-1">
            {visibleNav.map(({ to, label, Icon }) => (
              <NavLink
                key={to}
                to={to}
                end={to === "/dashboard"}
                className={({ isActive }) =>
                  `min-h-[36px] px-3 rounded-md inline-flex items-center gap-2 text-13 font-medium transition-colors duration-140 ${
                    isActive
                      ? "bg-surface-2 text-accent border border-border"
                      : "text-muted hover:text-text hover:bg-surface-2/60"
                  }`
                }
              >
                <Icon className="w-4 h-4" aria-hidden="true" />
                <span>{label}</span>
              </NavLink>
            ))}
          </nav>

          <div className="flex items-center gap-2.5">
            <ThemeSwitcher />
            {user && (
              <div className="hidden sm:flex items-center gap-2 pl-2 border-l border-border">
                <div className="text-right leading-tight">
                  <div className="text-13 font-medium text-text truncate max-w-[140px]">
                    {user.full_name}
                  </div>
                  <div className="text-12 font-mono uppercase text-muted">{user.role}</div>
                </div>
                <button
                  type="button"
                  onClick={handleLogout}
                  aria-label="Sign out"
                  className="min-w-[44px] min-h-[44px] inline-flex items-center justify-center rounded-md border border-border bg-surface hover:bg-surface-2 text-muted hover:text-text transition-colors duration-140"
                >
                  <LogOut className="w-4 h-4" aria-hidden="true" />
                </button>
              </div>
            )}
          </div>
        </div>
      </header>

      {drawerOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/60"
            aria-hidden="true"
            onClick={() => setDrawerOpen(false)}
          />
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Navigation menu"
            className="relative w-72 max-w-full bg-surface border-r border-border h-full flex flex-col p-4 gap-4 overscroll-contain z-10"
          >
            <div className="flex items-center justify-between pb-3 border-b border-border">
              <span className="font-heading font-semibold text-16">ReconX Console</span>
              <button
                type="button"
                onClick={() => setDrawerOpen(false)}
                aria-label="Close navigation menu"
                className="min-w-[44px] min-h-[44px] inline-flex items-center justify-center rounded-md border border-border text-muted hover:text-text"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
            <nav aria-label="Mobile navigation" className="flex flex-col gap-1 flex-1">
              {visibleNav.map(({ to, label, Icon }) => (
                <NavLink
                  key={to}
                  to={to}
                  end={to === "/dashboard"}
                  onClick={() => setDrawerOpen(false)}
                  className={({ isActive }) =>
                    `min-h-[44px] px-3 rounded-md inline-flex items-center gap-2.5 text-14 font-medium ${
                      isActive ? "bg-surface-2 text-accent" : "text-muted hover:text-text"
                    }`
                  }
                >
                  <Icon className="w-4 h-4" aria-hidden="true" />
                  <span>{label}</span>
                </NavLink>
              ))}
            </nav>
            {user && (
              <button
                type="button"
                onClick={handleLogout}
                className="min-h-[44px] px-3 rounded-md border border-border bg-surface-2 text-14 font-medium text-text inline-flex items-center justify-center gap-2"
              >
                <LogOut className="w-4 h-4" aria-hidden="true" />
                <span>Sign Out</span>
              </button>
            )}
          </div>
        </div>
      )}

      <main
        id="main-content"
        tabIndex={-1}
        className="flex-1 max-w-shell w-full mx-auto px-4 sm:px-6 py-6 sm:py-8 focus:outline-none rx-route-enter"
      >
        {children}
      </main>
    </div>
  );
}
