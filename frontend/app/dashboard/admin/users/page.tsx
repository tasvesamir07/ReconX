"use client";

import { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  User,
  Users,
  Search,
  Shield,
  ShieldAlert,
  ShieldCheck,
  CheckCircle2,
  XCircle,
  Building,
  Scan,
  AlertTriangle,
  X,
  Lock,
} from "lucide-react";
import { apiRequest } from "@/lib/api-client";
import type { User as AuthUser } from "@/types";
import { Card } from "@/components/ui/card";
import { Skeleton, SkeletonTable } from "@/components/ui/skeleton";
import { EmptyState } from "@/components/ui/empty-state";
import { useToast } from "@/components/ui/toast";

interface AdminUserItem {
  id: string;
  email: string;
  display_name: string;
  phone_number?: string | null;
  avatar_url?: string | null;
  bio?: string | null;
  platform_role: string;
  status: "active" | "suspended" | "pending";
  created_at: string;
  email_verified_at: string | null;
  organizations: Array<{ id: string; name: string; role: string }>;
  total_scans: number;
}

interface AuditEventItem {
  id: string;
  action: string;
  resource_type?: string | null;
  resource_id?: string | null;
  actor_id?: string | null;
  organization_id?: string | null;
  decision?: string | null;
  reason?: string | null;
  created_at: string;
}

export default function AdminUsersDirectoryPage() {
  const router = useRouter();
  const { toast } = useToast();
  const [users, setUsers] = useState<AdminUserItem[]>([]);
  const [searchQuery, setSearchQuery] = useState("");
  const [loading, setLoading] = useState(true);
  const [authorized, setAuthorized] = useState(false);
  const [viewerRole, setViewerRole] = useState<string>("USER");
  const [togglingId, setTogglingId] = useState<string | null>(null);

  // Profile modal
  const [inspectUser, setInspectUser] = useState<AdminUserItem | null>(null);
  const [assigningRoleId, setAssigningRoleId] = useState<string | null>(null);
  const [userAuditLogs, setUserAuditLogs] = useState<AuditEventItem[]>([]);
  const [loadingUserLogs, setLoadingUserLogs] = useState(false);

  async function loadUsers() {
    try {
      const sessionData = await apiRequest<{ user: AuthUser }>("/auth/me");
      if (sessionData.user.platform_role !== "SUPER_ADMIN" && sessionData.user.platform_role !== "MODERATOR") {
        router.replace("/dashboard");
        return;
      }
      setViewerRole(sessionData.user.platform_role);
      setAuthorized(true);
      const data = await apiRequest<AdminUserItem[]>("/admin/users");
      setUsers(data);
    } catch (err: any) {
      if (err?.status === 401 || err?.statusCode === 401 || err?.code === "UNAUTHORIZED") {
        router.replace("/login");
        return;
      }
      if (err?.status === 403 || err?.statusCode === 403 || err?.code === "FORBIDDEN") {
        router.replace("/dashboard");
        return;
      }
      console.error("Failed to load user directory:", err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadUsers();
  }, [router]);

  const handleToggleStatus = async (user: AdminUserItem) => {
    setTogglingId(user.id);
    const actionLabel = user.status === "active" ? "suspend" : "activate";

    try {
      const res = await apiRequest<{ status: string; user_id: string; account_status: "active" | "suspended"; message: string }>(
        `/admin/users/${user.id}/toggle-status`,
        { method: "POST" }
      );
      setUsers((prev) =>
        prev.map((u) => (u.id === user.id ? { ...u, status: res.account_status } : u))
      );
      if (inspectUser && inspectUser.id === user.id) {
        setInspectUser({ ...inspectUser, status: res.account_status });
      }
      toast({
        title: `Account ${res.account_status === "suspended" ? "Suspended" : "Activated"}`,
        description: res.message,
        variant: res.account_status === "suspended" ? "warning" : "success",
      });
    } catch (err: any) {
      toast({
        title: "Action Failed",
        description: err?.message || `Could not ${actionLabel} account.`,
        variant: "error",
      });
    } finally {
      setTogglingId(null);
    }
  };

  useEffect(() => {
    if (!inspectUser) {
      setUserAuditLogs([]);
      return;
    }
    let cancelled = false;
    async function loadUserAuditLogs() {
      setLoadingUserLogs(true);
      try {
        const events = await apiRequest<AuditEventItem[]>("/admin/audit-events?limit=150");
        if (!cancelled) {
          const filtered = events.filter((ev) => ev.actor_id === inspectUser?.id).slice(0, 12);
          setUserAuditLogs(filtered);
        }
      } catch {
        if (!cancelled) {
          setUserAuditLogs([]);
        }
      } finally {
        if (!cancelled) {
          setLoadingUserLogs(false);
        }
      }
    }
    loadUserAuditLogs();
    return () => {
      cancelled = true;
    };
  }, [inspectUser?.id]);

  const handleAssignRole = async (targetUser: AdminUserItem, newRole: "USER" | "MODERATOR" | "SUPER_ADMIN") => {
    if (targetUser.platform_role === newRole) return;
    setAssigningRoleId(targetUser.id);
    try {
      const res = await apiRequest<{ status: string; user_id: string; new_role: string; message: string }>(
        `/admin/users/${targetUser.id}/role?new_role=${encodeURIComponent(newRole)}`,
        { method: "PUT" }
      );
      setUsers((prev) =>
        prev.map((u) => (u.id === targetUser.id ? { ...u, platform_role: res.new_role } : u))
      );
      if (inspectUser && inspectUser.id === targetUser.id) {
        setInspectUser({ ...inspectUser, platform_role: res.new_role });
      }
      toast({
        title: "Platform Role Updated",
        description: res.message || `${targetUser.display_name} is now ${res.new_role}.`,
        variant: "success",
      });
    } catch (err: any) {
      toast({
        title: "Role Update Failed",
        description: err?.message || "Could not update platform role.",
        variant: "error",
      });
    } finally {
      setAssigningRoleId(null);
    }
  };

  const filteredUsers = users.filter((u) => {
    if (!searchQuery) return true;
    const q = searchQuery.toLowerCase();
    return (
      u.display_name.toLowerCase().includes(q) ||
      u.email.toLowerCase().includes(q) ||
      u.platform_role.toLowerCase().includes(q)
    );
  });

  const activeUsersCount = users.filter((u) => u.status === "active").length;
  const suspendedUsersCount = users.filter((u) => u.status === "suspended").length;

  if (loading) {
    return (
      <div className="space-y-6 max-w-6xl mx-auto">
        <Skeleton className="h-10 w-64 rounded-lg" />
        <SkeletonTable rows={4} />
      </div>
    );
  }

  if (!authorized) {
    return null;
  }

  return (
    <div className="space-y-6 max-w-6xl mx-auto animate-fade-in">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-1">
        <div>
          <h1 className="text-xl sm:text-2xl font-bold text-white tracking-tight">
            Platform User Directory & Identity Oversight
          </h1>
          <p className="text-xs sm:text-sm text-zinc-400 mt-1 max-w-2xl">
            Complete registry of all registered operators, analysts, and moderators. Monitor activity footprints and manage suspension controls against suspicious behavior.
          </p>
        </div>
        <div className="flex items-center space-x-2 shrink-0">
          <span className="text-xs font-mono font-semibold text-zinc-300 bg-white/5 border border-white/10 px-3 py-1.5 rounded-lg">
            {users.length} Registered Accounts
          </span>
        </div>
      </div>

      {/* KPI Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="p-5 rounded-2xl border border-white/10 dark-card shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-xs font-semibold">Total Platform Users</span>
            <Users className="w-[18px] h-[18px] text-[#C6F432]" size={18} />
          </div>
          <div className="text-2xl font-bold font-mono text-white mt-3">
            {users.length} Users
          </div>
          <div className="text-[11px] text-zinc-500 mt-1 font-mono">Across all role categories</div>
        </div>

        <div className="p-5 rounded-2xl border border-white/10 dark-card shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-xs font-semibold">Active Operators</span>
            <CheckCircle2 className="w-[18px] h-[18px] text-cyan-400" size={18} />
          </div>
          <div className="text-2xl font-bold font-mono text-[#C6F432] mt-3">
            {activeUsersCount} Active
          </div>
          <div className="text-[11px] text-zinc-500 mt-1 font-mono">Verified and authorized to operate</div>
        </div>

        <div className="p-5 rounded-2xl border border-white/10 dark-card shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between text-zinc-400">
            <span className="text-xs font-semibold">Suspended / Flagged</span>
            <ShieldAlert className="w-[18px] h-[18px] text-red-500" size={18} />
          </div>
          <div className="text-2xl font-bold font-mono text-red-500 mt-3">
            {suspendedUsersCount} Suspended
          </div>
          <div className="text-[11px] text-zinc-500 mt-1 font-mono">Immediate access revoked</div>
        </div>
      </div>

      {/* Search Bar */}
      <div className="flex items-center justify-between gap-3 p-3 rounded-xl border border-white/10 dark-card shadow-sm">
        <div className="relative flex-1">
          <Search className="w-[18px] h-[18px] text-zinc-400 absolute left-3 top-1/2 -translate-y-1/2" size={18} />
          <input
            type="text"
            placeholder="Search users by name, email, or role..."
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            className="w-full pl-10 pr-4 py-2 text-xs sm:text-sm bg-transparent focus:outline-none placeholder:text-zinc-500 text-white font-sans"
          />
        </div>
      </div>

      {/* Users Table */}
      {loading ? (
        <Card className="p-6">
          <SkeletonTable rows={5} />
        </Card>
      ) : filteredUsers.length === 0 ? (
        <EmptyState
          icon={User}
          title={searchQuery ? "No Matching Users" : "No Users Found"}
          description="Registered platform operators will appear here."
        />
      ) : (
        <div className="rounded-2xl border border-white/10 dark-card shadow-2xl overflow-hidden">
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm text-zinc-200 min-w-[850px]">
              <thead className="bg-white/[0.02] text-zinc-400 border-b border-white/10 font-semibold text-xs uppercase tracking-wider font-mono">
                <tr>
                  <th className="px-5 py-3.5">Operator Identity</th>
                  <th className="px-5 py-3.5">Platform Role</th>
                  <th className="px-5 py-3.5">Organization(s)</th>
                  <th className="px-5 py-3.5">Scans</th>
                  <th className="px-5 py-3.5">Status</th>
                  <th className="px-5 py-3.5 text-right">Security Controls</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-white/5">
                {filteredUsers.map((u) => {
                  const initials = u.display_name
                    ? u.display_name.split(" ").map((n) => n[0]).join("").slice(0, 2).toUpperCase()
                    : "RX";

                  return (
                    <tr key={u.id} className="hover:bg-slate-50 dark:hover:bg-white/[0.04] transition">
                      <td className="px-5 py-4">
                        <div className="flex items-center space-x-3">
                          <div className="w-8 h-8 rounded-lg bg-white/10 border border-white/15 text-white flex items-center justify-center font-bold text-xs shrink-0 font-mono">
                            {initials}
                          </div>
                          <div>
                            <div className="font-bold text-white text-sm">{u.display_name}</div>
                            <div className="text-xs font-mono text-zinc-400">{u.email}</div>
                          </div>
                        </div>
                      </td>
                      <td className="px-5 py-4">
                        <span className="inline-block px-2.5 py-0.5 rounded-md text-xs font-mono font-bold bg-white/5 text-zinc-300 border border-white/10 uppercase">
                          {u.platform_role}
                        </span>
                      </td>
                      <td className="px-5 py-4 text-xs text-zinc-300">
                        {u.organizations.length > 0 ? (
                          <div className="flex flex-wrap gap-1">
                            {u.organizations.map((org) => (
                              <span
                                key={org.id}
                                className="px-2 py-0.5 rounded bg-white/5 text-zinc-300 font-medium border border-white/5"
                              >
                                {org.name} ({org.role})
                              </span>
                            ))}
                          </div>
                        ) : (
                          <span className="text-zinc-500 italic">Freelancer / Personal</span>
                        )}
                      </td>
                      <td className="px-5 py-4 font-mono text-xs text-zinc-300">
                        {u.total_scans} Scans
                      </td>
                      <td className="px-5 py-4">
                        <span
                          className={`inline-flex items-center space-x-1 px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
                            u.status === "active"
                              ? "bg-emerald-500/10 text-emerald-400 border-emerald-500/30"
                              : "bg-red-500/10 text-red-400 border-red-500/30"
                          }`}
                        >
                          {u.status === "active" ? (
                            <CheckCircle2 className="w-3 h-3 text-emerald-400" />
                          ) : (
                            <XCircle className="w-3 h-3 text-red-400" />
                          )}
                          <span className="capitalize">{u.status}</span>
                        </span>
                      </td>
                      <td className="px-5 py-4 text-right">
                        <div className="flex items-center justify-end space-x-2">
                          <button
                            onClick={() => setInspectUser(u)}
                            className="inline-flex items-center space-x-1 px-2.5 py-1.5 rounded-lg border border-white/10 bg-white/5 hover:bg-white/10 text-zinc-200 text-xs font-semibold transition shadow-sm"
                          >
                            <User className="w-[18px] h-[18px]" size={18} />
                            <span>Profile</span>
                          </button>
                          {viewerRole === "SUPER_ADMIN" && u.platform_role !== "SUPER_ADMIN" && (
                            <button
                              onClick={() => handleToggleStatus(u)}
                              disabled={togglingId === u.id}
                              className={`inline-flex items-center space-x-1 px-2.5 py-1.5 rounded-lg border text-xs font-semibold transition shadow-sm disabled:opacity-50 ${
                                u.status === "active"
                                  ? "border-red-500/30 bg-red-500/10 hover:bg-red-500/20 text-red-700 dark:text-red-300"
                                  : "border-emerald-500/30 bg-emerald-500/10 hover:bg-emerald-500/20 text-emerald-700 dark:text-emerald-300"
                              }`}
                            >
                              <ShieldAlert className="w-[18px] h-[18px]" size={18} />
                              <span>
                                {togglingId === u.id
                                  ? "Updating..."
                                  : u.status === "active"
                                  ? "Suspend"
                                  : "Activate"}
                              </span>
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Inspect Profile Modal */}
      {inspectUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-black/75 backdrop-blur-md animate-in">
          <div className="bg-white dark:bg-[#121214] rounded-2xl border border-slate-200 dark:border-white/10 shadow-2xl max-w-xl max-h-[90vh] overflow-y-auto w-full p-6 space-y-5 text-slate-900 dark:text-white">
            <div className="flex items-center justify-between pb-3 border-b border-slate-200 dark:border-white/10">
              <div className="flex items-center space-x-3">
                {inspectUser.avatar_url ? (
                  <img
                    src={inspectUser.avatar_url}
                    alt={inspectUser.display_name}
                    className="w-12 h-12 rounded-xl object-cover border border-white/15"
                  />
                ) : (
                  <div className="w-12 h-12 rounded-xl bg-white/10 border border-white/15 text-white flex items-center justify-center font-bold text-sm font-mono">
                    {inspectUser.display_name.slice(0, 2).toUpperCase()}
                  </div>
                )}
                <div>
                  <h3 className="font-bold text-base text-white">{inspectUser.display_name}</h3>
                  <p className="text-xs text-zinc-400 font-mono">{inspectUser.email}</p>
                  {inspectUser.phone_number && (
                    <p className="text-[11px] text-zinc-500 font-mono mt-0.5">
                      Phone: {inspectUser.phone_number}
                    </p>
                  )}
                </div>
              </div>
              <button
                onClick={() => setInspectUser(null)}
                className="p-1.5 rounded-lg text-slate-500 dark:text-zinc-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-200/70 dark:hover:bg-white/10 transition"
              >
                <X className="w-[20px] h-[20px]" size={20} />
              </button>
            </div>

            <div className="space-y-3 text-xs text-zinc-400 font-mono">
              {inspectUser.bio && (
                <div className="p-3 rounded-xl bg-white/5 border border-white/10 font-sans text-xs text-zinc-200">
                  <span className="font-semibold text-white block mb-1">Professional Bio:</span>
                  <p className="leading-relaxed text-zinc-300">{inspectUser.bio}</p>
                </div>
              )}

              <div className="p-3 rounded-xl bg-white/5 border border-white/10 space-y-1.5">
                <div className="flex justify-between">
                  <span className="text-zinc-500">Account ID:</span>
                  <span className="text-zinc-200 font-semibold">{inspectUser.id}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-500">Platform Role:</span>
                  <span className="text-[#C6F432] font-bold uppercase">{inspectUser.platform_role}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-500">Phone Number:</span>
                  <span className="text-zinc-200 font-semibold">{inspectUser.phone_number || "Not Registered"}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-500">Account Status:</span>
                  <span
                    className={`font-bold capitalize ${
                      inspectUser.status === "active" ? "text-emerald-400" : "text-red-400"
                    }`}
                  >
                    {inspectUser.status}
                  </span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-500">Total Scans Executed:</span>
                  <span className="text-zinc-200">{inspectUser.total_scans}</span>
                </div>
                <div className="flex justify-between">
                  <span className="text-zinc-500">Registered At:</span>
                  <span className="text-zinc-200">
                    {new Date(inspectUser.created_at).toLocaleString()}
                  </span>
                </div>
              </div>

              <div>
                <div className="font-bold font-sans text-slate-800 dark:text-zinc-200 text-xs mb-1.5">
                  Associated Organizations:
                </div>
                {inspectUser.organizations.length > 0 ? (
                  <div className="space-y-1">
                    {inspectUser.organizations.map((org) => (
                      <div
                        key={org.id}
                        className="p-2 rounded-lg bg-slate-100 dark:bg-white/5 border border-slate-200 dark:border-white/5 flex items-center justify-between text-slate-700 dark:text-zinc-300"
                      >
                        <span className="font-sans font-semibold text-slate-900 dark:text-white">{org.name}</span>
                        <span className="text-[11px] font-bold uppercase text-slate-500 dark:text-zinc-400">
                          {org.role}
                        </span>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-slate-500 dark:text-zinc-500 italic">No corporate memberships. Freelancer mode.</div>
                )}
              </div>

              {viewerRole === "SUPER_ADMIN" && (
                <div className="p-3 rounded-xl bg-slate-100 dark:bg-white/5 border border-slate-200 dark:border-white/10 space-y-2">
                  <div className="font-bold font-sans text-slate-800 dark:text-zinc-200 text-xs">
                    Platform Role & Moderator Appointment
                  </div>
                  <p className="font-sans text-[11px] text-slate-600 dark:text-zinc-400">
                    Appoint trusted personnel as Platform Compliance Moderators or manage administrative privileges.
                  </p>
                  <div className="flex flex-wrap gap-2 pt-1">
                    {(["USER", "MODERATOR", "SUPER_ADMIN"] as const).map((roleOption) => {
                      const isCurrent = inspectUser.platform_role === roleOption;
                      const label =
                        roleOption === "MODERATOR"
                          ? "Compliance Moderator"
                          : roleOption === "SUPER_ADMIN"
                          ? "Super Admin"
                          : "Standard User";
                      return (
                        <button
                          key={roleOption}
                          type="button"
                          disabled={isCurrent || assigningRoleId === inspectUser.id}
                          onClick={() => handleAssignRole(inspectUser, roleOption)}
                          className={`px-3 py-1.5 rounded-lg text-[11px] font-sans font-semibold transition border disabled:opacity-60 ${
                            isCurrent
                              ? "bg-[#C6F432]/20 border-[#C6F432]/60 text-lime-800 dark:text-[#C6F432]"
                              : "bg-white dark:bg-white/5 border-slate-200 dark:border-white/10 text-slate-700 dark:text-zinc-300 hover:border-[#C6F432]/50 hover:bg-[#C6F432]/10"
                          }`}
                        >
                          {assigningRoleId === inspectUser.id && !isCurrent ? "Updating..." : label}
                        </button>
                      );
                    })}
                  </div>
                </div>
              )}

              <div>
                <div className="font-bold font-sans text-slate-800 dark:text-zinc-200 text-xs mb-1.5">
                  Recent User Activity Logs:
                </div>
                {loadingUserLogs ? (
                  <div className="p-3 rounded-lg bg-slate-100 dark:bg-white/5 text-slate-500 dark:text-zinc-400 text-[11px]">
                    Loading user audit trail...
                  </div>
                ) : userAuditLogs.length > 0 ? (
                  <div className="space-y-1.5 max-h-44 overflow-y-auto pr-1">
                    {userAuditLogs.map((ev) => (
                      <div
                        key={ev.id}
                        className="p-2 rounded-lg bg-slate-100 dark:bg-white/5 border border-slate-200 dark:border-white/5 text-[11px]"
                      >
                        <div className="flex items-center justify-between gap-2">
                          <span className="font-semibold text-slate-900 dark:text-white">{ev.action}</span>
                          <span className="text-[10px] text-slate-500 dark:text-zinc-500 shrink-0">
                            {new Date(ev.created_at).toLocaleString()}
                          </span>
                        </div>
                        <div className="text-slate-600 dark:text-zinc-400 mt-0.5 flex flex-wrap gap-x-2">
                          {ev.resource_type && <span>Resource: {ev.resource_type}</span>}
                          {ev.decision && <span>Decision: {ev.decision}</span>}
                          {ev.reason && <span className="font-sans">({ev.reason})</span>}
                        </div>
                      </div>
                    ))}
                  </div>
                ) : (
                  <div className="text-slate-500 dark:text-zinc-500 italic">
                    No recent audit events recorded for this user.
                  </div>
                )}
              </div>
            </div>

            <div className="pt-2 flex items-center justify-between">
              {viewerRole === "SUPER_ADMIN" && inspectUser.platform_role !== "SUPER_ADMIN" ? (
                <button
                  onClick={() => handleToggleStatus(inspectUser)}
                  className={`px-3 py-2 rounded-xl text-xs font-semibold transition ${
                    inspectUser.status === "active"
                      ? "bg-red-500/20 hover:bg-red-500/30 text-red-300 border border-red-500/30"
                      : "bg-emerald-500/20 hover:bg-emerald-500/30 text-emerald-300 border border-emerald-500/30"
                  }`}
                >
                  {inspectUser.status === "active" ? "Suspend Account" : "Activate Account"}
                </button>
              ) : (
                <div />
              )}
              <button
                onClick={() => setInspectUser(null)}
                className="px-4 py-2 rounded-xl border border-slate-200 dark:border-white/10 bg-slate-100 hover:bg-slate-200 text-slate-900 dark:bg-white/10 dark:hover:bg-white/20 dark:text-white text-xs font-semibold transition"
              >
                Close Profile
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
