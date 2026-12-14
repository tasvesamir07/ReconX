"use client";

import { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  ShieldCheck,
  LayoutDashboard,
  Scan,
  FileCheck2,
  Users,
  Shield,
  Settings,
  LogOut,
  Plus,
  Menu,
  X,
  Search,
  Check,
  Globe,
  ChevronsUpDown,
  HardDrive,
  Activity,
  AlertTriangle,
  FileText,
  Building,
  User as UserIcon,
  ChevronRight,
  Terminal,
  Bell,
  Inbox,
} from "lucide-react";
import { apiRequest, prefetchApi } from "@/lib/api-client";
import { User, Organization } from "@/types";
import { CommandPalette } from "@/components/command-palette";
import { ThemeToggleButton } from "@/components/theme-provider";

export default function DashboardLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const router = useRouter();
  const [user, setUser] = useState<User | null>(() => {
    if (typeof window !== "undefined") {
      try {
        const cached = localStorage.getItem("reconx_cached_session_user");
        if (cached) return JSON.parse(cached);
      } catch {}
    }
    return null;
  });
  const [orgs, setOrgs] = useState<Organization[]>(() => {
    if (typeof window !== "undefined") {
      try {
        const cached = localStorage.getItem("reconx_cached_orgs");
        if (cached) return JSON.parse(cached);
      } catch {}
    }
    return [];
  });
  const [currentOrg, setCurrentOrg] = useState<Organization | null>(() => {
    if (typeof window !== "undefined") {
      try {
        const savedOrgId = localStorage.getItem("reconx_active_org_id");
        if (savedOrgId === "solo") return null;
        const cached = localStorage.getItem("reconx_cached_orgs");
        if (cached) {
          const list = JSON.parse(cached);
          if (Array.isArray(list) && list.length > 0) {
            return (savedOrgId && list.find((o: Organization) => o.id === savedOrgId)) || list[0];
          }
        }
      } catch {}
    }
    return null;
  });
  const [loading, setLoading] = useState(() => {
    if (typeof window !== "undefined") {
      try {
        const cached = localStorage.getItem("reconx_cached_session_user");
        if (cached) return false;
      } catch {}
    }
    return true;
  });
  const [pendingCount, setPendingCount] = useState<number>(0);
  const [apiHealth, setApiHealth] = useState<{
    state: "checking" | "online" | "offline";
    latency: number | null;
  }>({ state: "checking", latency: null });

  // Shell UI states
  const [orgDropdownOpen, setOrgDropdownOpen] = useState(false);
  const [workspaceSwitching, setWorkspaceSwitching] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [notifData, setNotifData] = useState<{
    unread_count: number;
    pending_deletion_requests: number;
    pending_authorizations: number;
    items: Array<{
      id: string;
      type: string;
      title: string;
      subtitle: string;
      created_at: string | null;
      href: string;
      status: string;
    }>;
  }>({
    unread_count: 0,
    pending_deletion_requests: 0,
    pending_authorizations: 0,
    items: [],
  });
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const mobileDrawerRef = useRef<HTMLDivElement>(null);
  const [commandPaletteOpen, setCommandPaletteOpen] = useState(false);

  const fetchNotifications = async () => {
    try {
      const data = await apiRequest<typeof notifData>("/moderation/notifications");
      if (data && typeof data.unread_count === "number") {
        setNotifData(data);
      }
    } catch {
      // Ignore transient notification fetch errors
    }
  };

  const fetchPendingQueue = async () => {
    try {
      const pendingList = await apiRequest<any[]>("/moderation/authorizations");
      setPendingCount(Array.isArray(pendingList) ? pendingList.length : 0);
    } catch {
      setPendingCount(0);
    }
  };

  const [avatarLoadError, setAvatarLoadError] = useState(false);

  useEffect(() => {
    async function loadSession() {
      try {
        const sessionData = await apiRequest<{ user: User }>("/auth/me");
        setUser(sessionData.user);
        if (typeof window !== "undefined") {
          localStorage.setItem("reconx_cached_session_user", JSON.stringify(sessionData.user));
        }

        // Super Admin operates platform-wide and is not tied to any tenant
        if (sessionData.user.platform_role !== "SUPER_ADMIN") {
          const orgList = await apiRequest<Organization[]>("/organizations").catch(() => []);
          setOrgs(orgList);
          if (orgList.length > 0) {
            const savedOrgId =
              typeof window !== "undefined" ? localStorage.getItem("reconx_active_org_id") : null;
            if (savedOrgId === "solo" && sessionData.user.platform_role !== "MODERATOR") {
              setCurrentOrg(null);
              if (pathname === "/dashboard/team") {
                router.replace("/dashboard");
              }
            } else {
              const matched = orgList.find((o) => o.id === savedOrgId) || orgList[0];
              setCurrentOrg(matched);
              if (typeof window !== "undefined") {
                localStorage.setItem("reconx_active_org_id", matched.id);
              }
            }
            if (typeof window !== "undefined") {
              localStorage.setItem("reconx_cached_orgs", JSON.stringify(orgList));
            }
          } else if (typeof window !== "undefined") {
            localStorage.setItem("reconx_active_org_id", "solo");
          }
        }

        if (sessionData.user.platform_role === "MODERATOR" || sessionData.user.platform_role === "SUPER_ADMIN") {
          fetchPendingQueue();
        }
        fetchNotifications();
      } catch (err: any) {
        const status = err?.status ?? err?.statusCode;
        // Only force-redirect on explicit 401/403 auth failures; transient
        // 503/504 cold-start errors should not log out an active operator.
        if (status === 401 || status === 403 || !user) {
          if (typeof window !== "undefined") {
            localStorage.removeItem("reconx_cached_session_user");
            localStorage.removeItem("reconx_cached_orgs");
          }
          router.replace("/login");
        }
      } finally {
        setLoading(false);
      }
    }
    loadSession();
  }, [router]);

  useEffect(() => {
    const onRefresh = () => {
      fetchNotifications();
      if (user?.platform_role === "MODERATOR" || user?.platform_role === "SUPER_ADMIN") {
        fetchPendingQueue();
      }
    };
    window.addEventListener("reconx_notifications_refresh", onRefresh);
    return () => window.removeEventListener("reconx_notifications_refresh", onRefresh);
  }, [user]);

  useEffect(() => {
    setMobileMenuOpen(false);
    setOrgDropdownOpen(false);
    setNotifOpen(false);
  }, [pathname]);

  // Mobile drawer: lock background scroll and close on Escape
  useEffect(() => {
    if (!mobileMenuOpen) return;
    const previousOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    mobileDrawerRef.current?.focus({ preventScroll: true });
    const onKeyDown = (event: KeyboardEvent) => {
      if (event.key === "Escape") setMobileMenuOpen(false);
    };
    window.addEventListener("keydown", onKeyDown);
    return () => {
      document.body.style.overflow = previousOverflow;
      window.removeEventListener("keydown", onKeyDown);
    };
  }, [mobileMenuOpen]);

  // Real backend health probe — replaces the former hard-coded telemetry pill.
  useEffect(() => {
    let cancelled = false;
    const probe = async () => {
      const started = performance.now();
      try {
        await apiRequest("/health", { cache: "no-store" });
        if (!cancelled) {
          setApiHealth({
            state: "online",
            latency: Math.max(1, Math.round(performance.now() - started)),
          });
        }
      } catch {
        if (!cancelled) setApiHealth({ state: "offline", latency: null });
      }
    };
    probe();
    const interval = setInterval(() => {
      if (typeof document !== "undefined" && document.visibilityState === "visible") {
        probe();
      }
    }, 60000);
    return () => {
      cancelled = true;
      clearInterval(interval);
    };
  }, []);

  useEffect(() => {
    const handleQueueSync = () => {
      fetchPendingQueue();
    };
    const handleProfileSync = async () => {
      try {
        const sessionData = await apiRequest<{ user: User }>("/auth/me", { cache: "no-store" });
        setUser(sessionData.user);
        setAvatarLoadError(false);
        if (typeof window !== "undefined") {
          localStorage.setItem("reconx_cached_session_user", JSON.stringify(sessionData.user));
        }
      } catch {
        // ignore transient refresh failure
      }
    };
    window.addEventListener("reconx_scope_moderated", handleQueueSync);
    window.addEventListener("reconx_scope_submitted", handleQueueSync);
    window.addEventListener("reconx_profile_updated", handleProfileSync);
    return () => {
      window.removeEventListener("reconx_scope_moderated", handleQueueSync);
      window.removeEventListener("reconx_scope_submitted", handleQueueSync);
      window.removeEventListener("reconx_profile_updated", handleProfileSync);
    };
  }, []);

  const handleLogout = async () => {
    try {
      if (typeof window !== "undefined") {
        localStorage.removeItem("reconx_cached_session_user");
        localStorage.removeItem("reconx_cached_orgs");
      }
      await apiRequest("/auth/logout", { method: "POST" });
    } finally {
      router.push("/login");
    }
  };

  if (loading || workspaceSwitching) {
    // Skeleton shell mirrors the real Northline dark layout
    return (
      <div className="min-h-screen flex bg-[#0B0B0C] text-white" aria-busy="true" aria-label="Loading workspace">
        <aside className="hidden md:flex w-72 flex-col shrink-0 h-screen sticky top-0 bg-[#121214] border-r border-white/10 p-5 space-y-5">
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 rounded-xl skeleton" />
            <div className="h-5 w-28 rounded-md skeleton" />
          </div>
          <div className="h-14 rounded-xl skeleton" />
          <div className="space-y-2 pt-2">
            {Array.from({ length: 5 }).map((_, index) => (
              <div key={index} className="h-10 rounded-xl skeleton" />
            ))}
          </div>
        </aside>
        <div className="flex-1 min-w-0">
          <div className="h-16 border-b border-white/10 bg-[#0B0B0C] px-4 sm:px-8 flex items-center">
            <div className="h-4 w-56 rounded-md skeleton" />
          </div>
          <div className="p-4 sm:p-6 lg:p-8 space-y-6 route-enter">
            <div className="h-8 w-72 rounded-lg skeleton" />
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
              {[0, 1, 2].map((index) => (
                <div key={index} className="h-28 rounded-xl skeleton" />
              ))}
            </div>
            <div className="h-72 rounded-xl skeleton" />
          </div>
        </div>
      </div>
    );
  }

  const isSuperAdmin = user?.platform_role === "SUPER_ADMIN";
  const isModerator = user?.platform_role === "MODERATOR";
  const isOrgManager = Boolean(
    !isSuperAdmin && !isModerator && currentOrg && (currentOrg.role === "OWNER" || currentOrg.role === "ADMIN")
  );

  const getBreadcrumb = () => {
    if (pathname === "/dashboard") {
      if (isModerator) return "Governance & Scope Compliance";
      if (isSuperAdmin) return "Platform Infrastructure Console";
      return "Overview & Scans";
    }
    if (pathname === "/dashboard/assessments/new") return "New Assessment Studio";
    if (pathname.startsWith("/dashboard/assessments/")) return "Live Assessment Telemetry";
    if (pathname === "/dashboard/authorizations") return "Authorizations & Scope";
    if (pathname === "/dashboard/reports") return "Reports & Evidence Archive";
    if (pathname === "/dashboard/profile") return "Operator Profile & Identity";
    if (pathname === "/dashboard/team") return "Team & Members";
    if (pathname === "/dashboard/moderator/requests") return "Scan Deletion Requests";
    if (pathname === "/dashboard/moderator") return "Moderation Review Queue";
    if (pathname === "/dashboard/admin") return "System Infrastructure";
    if (pathname === "/dashboard/admin/logs") return "Platform Execution & Audit Logs";
    if (pathname === "/dashboard/admin/organizations") return "Organizations Directory";
    if (pathname === "/dashboard/admin/users") return "Platform User Profiles";
    return "Dashboard";
  };

  const orgName = isSuperAdmin
    ? "Platform Root"
    : currentOrg
    ? currentOrg.name
    : isModerator
    ? "Organization Governance"
    : "Freelancer / Personal Workspace";

  const orgInitials = isSuperAdmin
    ? "RX"
    : currentOrg
    ? currentOrg.name.slice(0, 2).toUpperCase()
    : isModerator
    ? "OG"
    : "PW";

  const userInitials = user?.display_name
    ? user.display_name.split(" ").map((n) => n[0]).join("").slice(0, 2).toUpperCase()
    : "RX";

  const userRoleDisplay =
    user?.platform_role === "SUPER_ADMIN"
      ? "Platform Super Admin"
      : user?.platform_role === "MODERATOR"
      ? "Compliance Moderator"
      : currentOrg
      ? `${isOrgManager ? "Organization Manager" : currentOrg.role || "Member"} (${currentOrg.name})`
      : "Freelancer Analyst";

  const navIconBadgeClass = (active: boolean) =>
    `w-[38px] h-[38px] rounded-xl flex items-center justify-center shrink-0 transition-colors ${
      active
        ? "bg-[#C6F432]/15 border border-[#C6F432]/35 text-[#C6F432]"
        : "bg-white/5 border border-white/10 text-zinc-200"
    }`;

  const prefetchProps = (...endpoints: string[]) => ({
    prefetch: true as const,
    onMouseEnter: () => endpoints.forEach((ep) => prefetchApi(ep)),
    onFocus: () => endpoints.forEach((ep) => prefetchApi(ep)),
  });

  const SidebarContent = () => (
    <div className="flex flex-col h-full bg-[#121214] border-r border-white/10 select-none text-white">
      {/* 1. Header & Logo */}
      <div className="h-16 px-5 border-b border-white/10 flex items-center justify-between shrink-0">
        <Link
          href="/dashboard"
          className="flex items-center space-x-2.5"
          {...prefetchProps(
            ...(isSuperAdmin
              ? ["/admin/users", "/admin/organizations"]
              : isModerator
                ? ["/moderation/authorizations"]
                : ["/scans", "/scans/metrics/summary", "/assets?include_inactive=true"])
          )}
        >
          <div className="w-8 h-8 rounded-xl bg-[#18181B] border border-white/15 flex items-center justify-center text-white shadow-sm shrink-0">
            <ShieldCheck size={20} className="w-[20px] h-[20px] text-[#C6F432] shrink-0" />
          </div>
          <span className="font-bold text-lg tracking-tight text-white">ReconX</span>
        </Link>
        <button
          onClick={() => setMobileMenuOpen(false)}
          className="md:hidden p-1.5 rounded-lg text-zinc-400 hover:text-white"
          aria-label="Close menu"
        >
          <X size={20} className="w-[20px] h-[20px]" />
        </button>
      </div>

      {/* 2. Tenant Context or Platform Governance Banner */}
      {isSuperAdmin || isModerator ? (
        <div className="p-4 border-b border-white/10 shrink-0">
          <div className="p-3 rounded-xl border border-white/10 bg-white/5 text-white flex items-center justify-between shadow-sm">
            <div className="flex items-center space-x-3 min-w-0">
              <div className="w-8 h-8 rounded-lg bg-emerald-500/20 border border-emerald-400/30 flex items-center justify-center text-emerald-400 shrink-0">
                <Shield size={18} className="w-[18px] h-[18px]" />
              </div>
              <div className="min-w-0 flex-1">
                <div className="text-xs font-bold text-white tracking-tight">
                  {isSuperAdmin ? "Platform Root" : "ReconX Governance"}
                </div>
                <div className="text-[10px] font-mono text-emerald-400 font-semibold tracking-wider uppercase mt-0.5">
                  {isSuperAdmin ? "Global Oversight" : "Compliance Moderator"}
                </div>
              </div>
            </div>
            <span className="px-2 py-0.5 rounded text-[10px] font-bold uppercase bg-emerald-500/20 text-emerald-300 border border-emerald-500/40 font-mono">
              {isSuperAdmin ? "Admin" : "Moderator"}
            </span>
          </div>
        </div>
      ) : (
        <div className="p-4 border-b border-white/10 relative shrink-0">
          {!isModerator || orgs.length > 1 ? (
            <button
              onClick={() => setOrgDropdownOpen(!orgDropdownOpen)}
              className="w-full p-2.5 rounded-xl border border-white/10 bg-[#18181B] hover:bg-[#202024] hover:border-white/20 flex items-center justify-between transition text-left"
            >
              <div className="flex items-center space-x-3 min-w-0">
                <div className="min-w-0 flex-1">
                  <div className="text-xs sm:text-sm font-bold text-white truncate">{orgName}</div>
                  <div className="text-[11px] text-zinc-400 font-mono font-medium capitalize mt-0.5">
                    {currentOrg ? (currentOrg.role || "Active Tenant") : "Solo Practitioner"}
                  </div>
                </div>
              </div>
              <ChevronsUpDown size={20} className="w-[20px] h-[20px] text-zinc-400 shrink-0 ml-1.5" />
            </button>
          ) : (
            <div className="w-full p-2.5 rounded-xl border border-white/10 bg-[#18181B] flex items-center min-w-0">
              <div className="min-w-0 flex-1">
                <div className="text-xs sm:text-sm font-bold text-white truncate">{orgName}</div>
                <div className="text-[11px] text-zinc-400 font-mono font-medium capitalize mt-0.5">
                  {currentOrg ? (currentOrg.role || "Active Tenant") : "Organization Governance"}
                </div>
              </div>
            </div>
          )}

          {orgDropdownOpen && (!isModerator || orgs.length > 1) && (
            <div className="absolute left-4 right-4 top-16 z-50 rounded-2xl bg-[#18181B] border border-white/10 shadow-2xl p-2 space-y-1 animate-in">
              <div className="text-[10px] uppercase font-bold text-zinc-400 px-3 py-1.5 tracking-wider font-mono">
                Select Workspace Mode
              </div>
              {/* Personal / Freelancer Mode (analysts/users only, never organization moderators) */}
              {!isModerator && (
                <button
                  onClick={() => {
                    setCurrentOrg(null);
                    setOrgDropdownOpen(false);
                    setWorkspaceSwitching(true);
                    if (typeof window !== "undefined") {
                      localStorage.setItem("reconx_active_org_id", "solo");
                      window.dispatchEvent(new Event("reconx_workspace_changed"));
                      const targetPath = pathname === "/dashboard/team" ? "/dashboard" : pathname;
                      window.location.assign(targetPath);
                    }
                  }}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs font-medium transition text-left ${
                    currentOrg === null
                      ? "bg-white/10 text-white font-semibold"
                      : "text-zinc-400 hover:text-white hover:bg-white/5"
                  }`}
                >
                  <div className="flex items-center space-x-2 truncate">
                    <span className="w-2 h-2 rounded-full bg-[#C6F432] shrink-0" />
                    <span className="truncate">Personal Workspace (Freelancer)</span>
                  </div>
                  {currentOrg === null && <Check size={18} className="w-[18px] h-[18px] shrink-0 ml-2 text-[#C6F432]" />}
                </button>
              )}

              {/* Organization list */}
              {orgs.map((org) => (
                <button
                  key={org.id}
                  onClick={() => {
                    setCurrentOrg(org);
                    setOrgDropdownOpen(false);
                    setWorkspaceSwitching(true);
                    if (typeof window !== "undefined") {
                      localStorage.setItem("reconx_active_org_id", org.id);
                      window.dispatchEvent(new Event("reconx_workspace_changed"));
                      window.location.assign(pathname);
                    }
                  }}
                  className={`w-full flex items-center justify-between px-3 py-2 rounded-xl text-xs font-medium transition text-left ${
                    currentOrg?.id === org.id
                      ? "bg-white/10 text-white font-semibold"
                      : "text-zinc-400 hover:text-white hover:bg-white/5"
                  }`}
                >
                  <span className="truncate">{org.name}</span>
                  {currentOrg?.id === org.id && <Check size={18} className="w-[18px] h-[18px] shrink-0 ml-2 text-[#C6F432]" />}
                </button>
              ))}
            </div>
          )}
        </div>
      )}

      {/* 3. Grouped Navigation Links (Strictly Role-Filtered) */}
      <nav className="flex-1 p-4 space-y-5 overflow-y-auto">
        {/* Security Analyst & Regular User View */}
        {!isModerator && !isSuperAdmin && (
          <>
            <div className="space-y-1">
              <div className="px-3.5 text-[11px] font-bold text-zinc-400 uppercase tracking-wider mb-2">
                Operations
              </div>
              <Link
                href="/dashboard"
                {...prefetchProps("/scans", "/scans/metrics/summary", "/assets?include_inactive=true")}
                className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                  pathname === "/dashboard"
                    ? "nav-item-active"
                    : "nav-item-idle"
                }`}
              >
                <span className={navIconBadgeClass(pathname === "/dashboard")} aria-hidden="true">
                  <LayoutDashboard size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
                </span>
                <span className="truncate">Overview & Scans</span>
              </Link>
              {!isOrgManager && (
                <Link
                  href="/dashboard/assessments/new"
                  {...prefetchProps("/assets?include_inactive=true", "/authorizations")}
                  className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                    pathname === "/dashboard/assessments/new"
                      ? "nav-item-active"
                      : "nav-item-idle"
                  }`}
                >
                  <span className={navIconBadgeClass(pathname === "/dashboard/assessments/new")} aria-hidden="true">
                    <Scan size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
                  </span>
                  <span className="truncate">Launch Assessment</span>
                </Link>
              )}
            </div>

            <div className="space-y-1">
              <div className="px-3.5 text-[11px] font-bold text-zinc-400 uppercase tracking-wider mb-2">
                Governance & Reports
              </div>
              {!isOrgManager && (
                <Link
                  href="/dashboard/authorizations"
                  {...prefetchProps("/authorizations", "/assets?include_inactive=true")}
                  className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                    pathname === "/dashboard/authorizations"
                      ? "nav-item-active"
                      : "nav-item-idle"
                  }`}
                >
                  <span className={navIconBadgeClass(pathname === "/dashboard/authorizations")} aria-hidden="true">
                    <FileCheck2 size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
                  </span>
                  <span className="truncate">Authorizations & Scope</span>
                </Link>
              )}
              <Link
                href="/dashboard/reports"
                {...prefetchProps("/scans")}
                className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                  pathname === "/dashboard/reports"
                    ? "nav-item-active"
                    : "nav-item-idle"
                }`}
              >
                <span className={navIconBadgeClass(pathname === "/dashboard/reports")} aria-hidden="true">
                  <FileText size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
                </span>
                <span className="truncate">Reports & Evidence Archive</span>
              </Link>
            </div>
          </>
        )}

        {/* Compliance Moderator View */}
        {isModerator && (
          <div className="space-y-1">
            <div className="px-3.5 text-[11px] font-bold text-zinc-400 uppercase tracking-wider mb-2">
              Compliance & Scope
            </div>
            <Link
              href="/dashboard"
              {...prefetchProps("/moderation/authorizations")}
              className={`flex items-center justify-between px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                pathname === "/dashboard" || pathname === "/dashboard/moderator"
                  ? "nav-item-active"
                  : "nav-item-idle"
              }`}
            >
              <div className="flex items-center space-x-3 min-w-0">
                <span className={navIconBadgeClass(pathname === "/dashboard" || pathname === "/dashboard/moderator")} aria-hidden="true">
                  <Shield size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
                </span>
                <span className="truncate">Moderation Queue</span>
              </div>
              <span className={`text-[11px] font-mono font-bold px-2 py-0.5 rounded-full shrink-0 ${
                pathname === "/dashboard" || pathname === "/dashboard/moderator"
                  ? "bg-white/20 text-white"
                  : pendingCount > 0
                  ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                  : "bg-white/10 text-zinc-300 border border-white/10"
              }`}>
                {pendingCount}
              </span>
            </Link>
            <Link
              href="/dashboard/moderator/requests"
              {...prefetchProps("/moderation/deletion-requests")}
              className={`flex items-center justify-between px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                pathname === "/dashboard/moderator/requests"
                  ? "nav-item-active"
                  : "nav-item-idle"
              }`}
            >
              <div className="flex items-center space-x-3 min-w-0">
                <span className={navIconBadgeClass(pathname === "/dashboard/moderator/requests")} aria-hidden="true">
                  <Inbox size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
                </span>
                <span className="truncate">Requests</span>
              </div>
              <span className={`text-[11px] font-mono font-bold px-2 py-0.5 rounded-full shrink-0 ${
                pathname === "/dashboard/moderator/requests"
                  ? "bg-white/20 text-white"
                  : notifData.pending_deletion_requests > 0
                  ? "bg-amber-500/15 text-amber-300 border border-amber-500/30"
                  : "bg-white/10 text-zinc-300 border border-white/10"
              }`}>
                {notifData.pending_deletion_requests}
              </span>
            </Link>
            <Link
              href="/dashboard/authorizations"
              {...prefetchProps("/authorizations", "/assets?include_inactive=true")}
              className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                pathname === "/dashboard/authorizations"
                  ? "nav-item-active"
                  : "nav-item-idle"
              }`}
            >
              <span className={navIconBadgeClass(pathname === "/dashboard/authorizations")} aria-hidden="true">
                <FileCheck2 size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
              </span>
              <span className="truncate">Authorized Assets Ledger</span>
            </Link>
            <Link
              href="/dashboard/reports"
              {...prefetchProps("/scans")}
              className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                pathname === "/dashboard/reports"
                  ? "nav-item-active"
                  : "nav-item-idle"
              }`}
            >
              <span className={navIconBadgeClass(pathname === "/dashboard/reports")} aria-hidden="true">
                <FileText size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
              </span>
              <span className="truncate">Reports & Evidence</span>
            </Link>
            <div className="pt-3 px-3.5 text-[11px] font-bold text-zinc-400 uppercase tracking-wider mb-1">
              Platform Oversight (Read-Only)
            </div>
            <Link
              href="/dashboard/admin/logs"
              {...prefetchProps("/admin/execution-logs", "/admin/audit-events")}
              className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                pathname === "/dashboard/admin/logs"
                  ? "nav-item-active"
                  : "nav-item-idle"
              }`}
            >
              <span className={navIconBadgeClass(pathname === "/dashboard/admin/logs")} aria-hidden="true">
                <Terminal size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
              </span>
              <span className="truncate">Platform Execution Logs</span>
            </Link>
            <Link
              href="/dashboard/admin/organizations"
              {...prefetchProps("/admin/organizations")}
              className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                pathname === "/dashboard/admin/organizations"
                  ? "nav-item-active"
                  : "nav-item-idle"
              }`}
            >
              <span className={navIconBadgeClass(pathname === "/dashboard/admin/organizations")} aria-hidden="true">
                <Building size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
              </span>
              <span className="truncate">Organizations Directory</span>
            </Link>
            <Link
              href="/dashboard/admin/users"
              {...prefetchProps("/admin/users")}
              className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                pathname === "/dashboard/admin/users"
                  ? "nav-item-active"
                  : "nav-item-idle"
              }`}
            >
              <span className={navIconBadgeClass(pathname === "/dashboard/admin/users")} aria-hidden="true">
                <Users size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
              </span>
              <span className="truncate">Platform User Profiles</span>
            </Link>
          </div>
        )}

        {/* Super Admin View */}
        {isSuperAdmin && (
          <div className="space-y-1">
            <div className="px-3.5 text-[11px] font-bold text-zinc-400 uppercase tracking-wider mb-2">
              Platform Oversight
            </div>
            <Link
              href="/dashboard"
              {...prefetchProps("/admin/users", "/admin/organizations")}
              className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                pathname === "/dashboard" || pathname === "/dashboard/admin"
                  ? "nav-item-active"
                  : "nav-item-idle"
              }`}
            >
              <span className={navIconBadgeClass(pathname === "/dashboard" || pathname === "/dashboard/admin")} aria-hidden="true">
                <HardDrive size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
              </span>
              <span className="truncate">System Infrastructure</span>
            </Link>
            <Link
              href="/dashboard/admin/logs"
              {...prefetchProps("/admin/execution-logs", "/admin/audit-events")}
              className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                pathname === "/dashboard/admin/logs"
                  ? "nav-item-active"
                  : "nav-item-idle"
              }`}
            >
              <span className={navIconBadgeClass(pathname === "/dashboard/admin/logs")} aria-hidden="true">
                <Terminal size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
              </span>
              <span className="truncate">Platform Execution Logs</span>
            </Link>
            <Link
              href="/dashboard/admin/organizations"
              {...prefetchProps("/admin/organizations")}
              className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                pathname === "/dashboard/admin/organizations"
                  ? "nav-item-active"
                  : "nav-item-idle"
              }`}
            >
              <span className={navIconBadgeClass(pathname === "/dashboard/admin/organizations")} aria-hidden="true">
                <Building size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
              </span>
              <span className="truncate">Organizations Directory</span>
            </Link>
            <Link
              href="/dashboard/admin/users"
              {...prefetchProps("/admin/users")}
              className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                pathname === "/dashboard/admin/users"
                  ? "nav-item-active"
                  : "nav-item-idle"
              }`}
            >
              <span className={navIconBadgeClass(pathname === "/dashboard/admin/users")} aria-hidden="true">
                <Users size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
              </span>
              <span className="truncate">Platform User Profiles</span>
            </Link>
          </div>
        )}

        {/* Team & Members Group (Only when a non-governance user operates inside an organization workspace) */}
        {!isSuperAdmin && !isModerator && currentOrg !== null && (
          <div className="space-y-1">
            <div className="px-3.5 text-[11px] font-bold text-zinc-400 uppercase tracking-wider mb-2">
              Workspace
            </div>
            <Link
              href="/dashboard/team"
              {...prefetchProps("/organizations")}
              className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
                pathname === "/dashboard/team"
                  ? "nav-item-active"
                  : "nav-item-idle"
              }`}
            >
              <span className={navIconBadgeClass(pathname === "/dashboard/team")} aria-hidden="true">
                <Users size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
              </span>
              <span className="truncate">Team & Members</span>
            </Link>
          </div>
        )}

        {/* Dedicated My Profile Menu Item for All Users */}
        <div className="space-y-1">
          <div className="px-3.5 text-[11px] font-bold text-zinc-400 uppercase tracking-wider mb-2">
            Account & Identity
          </div>
          <Link
            href="/dashboard/profile"
            {...prefetchProps("/auth/me")}
            className={`flex items-center space-x-3 px-3.5 py-2.5 rounded-xl text-xs sm:text-sm nav-item ${
              pathname === "/dashboard/profile"
                ? "nav-item-active"
                : "nav-item-idle"
            }`}
          >
            <span className={navIconBadgeClass(pathname === "/dashboard/profile")} aria-hidden="true">
              <UserIcon size={20} className="w-[20px] h-[20px] shrink-0" strokeWidth={2.2} />
            </span>
            <span className="truncate">My Profile & Security</span>
          </Link>
        </div>
      </nav>

      {/* 4. Bottom Profile Card -> Links to /dashboard/profile */}
      <div className="p-3 border-t border-white/10 bg-[#121214] shrink-0 space-y-2">
        <Link
          href="/dashboard/profile"
          {...prefetchProps("/auth/me")}
          className="p-2.5 rounded-xl border border-white/15 bg-[#18181B] hover:border-white/30 flex items-center min-w-0 transition group"
          title="View personal profile & identity"
        >
          <div className="min-w-0 flex-1">
            <div className="text-sm font-bold text-white truncate">
              {user?.display_name || "User"}
            </div>
            <div className="text-xs text-zinc-300 font-medium truncate">
              {userRoleDisplay}
            </div>
          </div>
        </Link>
        <button
          type="button"
          onClick={handleLogout}
          aria-label="Sign Out"
          className="w-full min-h-[40px] px-3 py-2 flex items-center justify-center gap-2 text-xs font-semibold text-zinc-200 hover:text-red-300 rounded-xl bg-white/5 hover:bg-red-500/15 border border-white/15 hover:border-red-500/30 transition cursor-pointer"
        >
          <LogOut size={18} className="w-[18px] h-[18px] shrink-0" aria-hidden="true" />
          <span>Sign Out</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-transparent text-white font-sans antialiased relative">
      {/* Background Fluted Lines & Ambient Lime Beam */}
      <div className="fixed inset-0 bg-fluted-grid pointer-events-none opacity-25 z-0" aria-hidden="true" />
      <div
        className="fixed top-20 left-1/2 -translate-x-1/2 w-[800px] h-[450px] bg-lime-beam pointer-events-none blur-3xl opacity-35 z-0 animate-beam-breath"
        aria-hidden="true"
      />

      {/* Desktop Sticky Sidebar */}
      <aside className="hidden md:flex w-72 flex-col shrink-0 h-screen sticky top-0 bg-[#121214] border-r border-white/10 z-30">
        <SidebarContent />
      </aside>

      {/* Mobile Drawer */}
      {mobileMenuOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div
            className="fixed inset-0 bg-black/60 backdrop-blur-sm animate-in"
            onClick={() => setMobileMenuOpen(false)}
            aria-hidden="true"
          />
          <div
            id="mobile-nav-drawer"
            ref={mobileDrawerRef}
            role="dialog"
            aria-modal="true"
            aria-label="Navigation menu"
            tabIndex={-1}
            className="drawer-enter overscroll-contain relative w-80 max-w-full h-full flex flex-col z-10 bg-[#121214] border-r border-white/10 shadow-2xl focus:outline-none"
          >
            <SidebarContent />
          </div>
        </div>
      )}

      {/* Main Content Area */}
      <div className="flex-1 flex flex-col min-w-0 overflow-x-hidden">
        {/* Top Header Bar */}
        <header className="h-16 border-b border-white/10 px-4 sm:px-8 flex items-center justify-between bg-[#0B0B0C]/95 backdrop-blur sticky top-0 z-40">
          <div className="flex items-center space-x-3 sm:space-x-4 min-w-0">
            <button
              onClick={() => setMobileMenuOpen(true)}
              className="md:hidden p-2 rounded-xl text-zinc-400 hover:text-white hover:bg-white/5"
              aria-label="Open navigation menu"
              aria-expanded={mobileMenuOpen}
              aria-controls="mobile-nav-drawer"
            >
              <Menu size={20} className="w-[20px] h-[20px]" />
            </button>

            {/* Breadcrumb Trail */}
            <nav className="flex items-center space-x-2 text-xs sm:text-sm font-semibold text-zinc-400 truncate">
              <span className="truncate max-w-[120px] sm:max-w-[200px] text-zinc-400 font-medium">
                {isSuperAdmin ? "Platform Administration" : orgName}
              </span>
              <span className="text-zinc-600">/</span>
              <span className="text-white font-bold truncate">{getBreadcrumb()}</span>
            </nav>
          </div>

          <div className="flex items-center space-x-2 sm:space-x-3 shrink-0">
            {/* Live backend health probe */}
            <div
              className="hidden xl:flex items-center space-x-2 px-3 py-1.5 rounded-xl bg-white/5 border border-white/10 text-xs font-mono text-zinc-300"
              title="Live probe of the ReconX API health endpoint"
            >
              <span
                className={`w-2 h-2 rounded-full ${
                  apiHealth.state === "online"
                    ? "bg-[#C6F432]"
                    : apiHealth.state === "offline"
                    ? "bg-red-400"
                    : "bg-zinc-500 animate-pulse"
                }`}
              />
              <span className="font-semibold text-white">
                {apiHealth.state === "online"
                  ? "System Operational"
                  : apiHealth.state === "offline"
                  ? "Backend Unreachable"
                  : "Checking Status"}
              </span>
              {apiHealth.latency != null && (
                <>
                  <span className="text-zinc-600">·</span>
                  <span className="text-[#C6F432]">{apiHealth.latency}ms</span>
                </>
              )}
            </div>

            {/* Search Input Bar with ⌘K badge */}
            <button
              onClick={() => setCommandPaletteOpen(true)}
              className="flex items-center space-x-2.5 sm:space-x-3 min-h-[44px] px-4 py-2 rounded-xl border border-white/15 bg-[#171A21] hover:bg-[#1E222B] hover:border-white/25 text-sm text-zinc-200 transition"
            >
              <Search size={18} className="w-[18px] h-[18px] text-zinc-300 shrink-0" />
              <span className="hidden sm:inline">Search domains, scans, LOAs</span>
              <span className="sm:hidden">Search</span>
              <kbd className="px-2 py-0.5 rounded-md bg-white/10 border border-white/15 text-xs font-mono text-zinc-200">
                ⌘K
              </kbd>
            </button>

            {/* Notifications Bell */}
            <div className="relative">
              <button
                type="button"
                onClick={() => {
                  setNotifOpen((prev) => !prev);
                  fetchNotifications();
                }}
                aria-label="Notifications"
                title="Notifications"
                className="relative inline-flex items-center justify-center min-h-[44px] min-w-[44px] rounded-xl border border-white/15 bg-[#171A21] hover:bg-[#1E222B] text-zinc-200 transition"
              >
                <Bell size={20} className="w-[20px] h-[20px] shrink-0" />
                {notifData.unread_count > 0 && (
                  <span className="absolute -top-1 -right-1 min-w-[18px] h-[18px] px-1 rounded-full bg-[#C6F432] text-[#0B0B0C] text-[10px] font-mono font-bold flex items-center justify-center shadow">
                    {notifData.unread_count > 99 ? "99+" : notifData.unread_count}
                  </span>
                )}
              </button>

              {notifOpen && (
                <div className="absolute right-0 top-12 w-80 sm:w-96 z-50 rounded-2xl bg-[#18181B] border border-white/10 shadow-2xl p-3 space-y-2 animate-in">
                  <div className="flex items-center justify-between px-1 pb-2 border-b border-white/10">
                    <span className="text-xs font-bold uppercase tracking-wider text-zinc-300 font-mono">
                      Notifications
                    </span>
                    <span className="text-[11px] font-mono text-[#C6F432]">
                      {notifData.unread_count} active
                    </span>
                  </div>
                  {notifData.items.length === 0 ? (
                    <div className="py-6 text-center text-xs text-zinc-400">
                      All clear — no pending notifications.
                    </div>
                  ) : (
                    <div className="max-h-72 overflow-y-auto space-y-1.5 pr-1">
                      {notifData.items.map((item) => (
                        <Link
                          key={item.id}
                          href={item.href}
                          onClick={() => setNotifOpen(false)}
                          className="block p-2.5 rounded-xl bg-white/[0.03] hover:bg-white/[0.08] border border-white/5 transition"
                        >
                          <div className="text-xs font-semibold text-white truncate">
                            {item.title}
                          </div>
                          <div className="text-[11px] text-zinc-400 mt-0.5 line-clamp-2">
                            {item.subtitle}
                          </div>
                        </Link>
                      ))}
                    </div>
                  )}
                </div>
              )}
            </div>

            <ThemeToggleButton />

            {/* Role-Specific Primary CTA Button */}
            {!isModerator && !isSuperAdmin && !isOrgManager && (
              <Link
                href="/dashboard/assessments/new"
                className="inline-flex items-center space-x-2 min-h-[44px] bg-[#C6F432] hover:bg-[#B5E327] text-[#0B0B0C] font-bold text-sm px-4 py-2 rounded-xl transition shadow-[0_0_15px_rgba(198,244,50,0.25)] active:scale-95"
              >
                <Plus size={18} className="w-[18px] h-[18px] shrink-0" />
                <span>Launch Scan</span>
              </Link>
            )}

            {isModerator && (
              <Link
                href="/dashboard/moderator"
                className="inline-flex items-center space-x-2 min-h-[44px] bg-[#C6F432] hover:bg-[#B5E327] text-[#0B0B0C] font-bold text-sm px-4 py-2 rounded-xl transition shadow-[0_0_15px_rgba(198,244,50,0.25)] active:scale-95"
              >
                <Shield size={18} className="w-[18px] h-[18px] text-[#0B0B0C] shrink-0" />
                <span>Review Scope{pendingCount > 0 ? ` (${pendingCount})` : ""}</span>
              </Link>
            )}

            {isSuperAdmin && (
              <Link
                href="/dashboard/admin"
                className="inline-flex items-center space-x-1.5 bg-[#C6F432] hover:bg-[#B5E327] text-[#0B0B0C] font-semibold text-xs sm:text-sm px-3.5 py-2 rounded-xl transition shadow-[0_0_15px_rgba(198,244,50,0.25)] active:scale-95"
              >
                <Activity size={18} className="w-[18px] h-[18px] text-[#0B0B0C] shrink-0" />
                <span>Fleet Telemetry</span>
              </Link>
            )}
          </div>
        </header>

        {/* Page Content Viewport */}
        <main id="main-content" tabIndex={-1} className="flex-1 p-4 sm:p-6 lg:p-8 max-w-7xl w-full mx-auto overflow-x-hidden focus:outline-none">
          {/* Keyed by route so every page transition plays the same enter animation */}
          <div key={pathname} className="route-enter">
            {children}
          </div>
        </main>
      </div>

      {/* Global Command Palette */}
      <CommandPalette
        open={commandPaletteOpen}
        onOpenChange={setCommandPaletteOpen}
        userRole={user?.platform_role}
      />
    </div>
  );
}
