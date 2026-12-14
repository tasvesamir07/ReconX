"use client";

import { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { Activity, ShieldOff, Users } from "lucide-react";
import { apiRequest } from "@/lib/api-client";
import { Scan, User } from "@/types";
import { Card } from "@/components/ui/card";
import { Skeleton, SkeletonTable } from "@/components/ui/skeleton";
import { ConfirmDialog } from "@/components/ui/dialog";
import { useToast } from "@/components/ui/toast";

import { SystemHealthGrid } from "@/components/admin/system-health-grid";
import { PlatformScansTable } from "@/components/admin/platform-scans-table";
import { PresetBudgetsGrid } from "@/components/admin/preset-budgets-grid";
import { AuditEventsTable } from "@/components/admin/audit-events-table";
import { QueueMetricsGrid, QueueMetrics } from "@/components/admin/queue-metrics-grid";
import { AIProvidersGrid, AIProviderStatus } from "@/components/admin/ai-providers-grid";

export default function AdminConsolePage() {
  const router = useRouter();
  const { toast } = useToast();
  const [health, setHealth] = useState<any>(null);
  const [policies, setPolicies] = useState<any>(null);
  const [auditEvents, setAuditEvents] = useState<any[]>([]);
  const [sessions, setSessions] = useState<any[]>([]);
  const [revokingSessionId, setRevokingSessionId] = useState<string | null>(null);
  const [scans, setScans] = useState<Scan[]>([]);
  const [queue, setQueue] = useState<QueueMetrics | null>(null);
  const [aiProviders, setAiProviders] = useState<AIProviderStatus | null>(null);
  const [loading, setLoading] = useState(true);
  const [authorized, setAuthorized] = useState(false);
  const [stopScanTargetId, setStopScanTargetId] = useState<string | null>(null);
  const [stopping, setStopping] = useState(false);

  async function loadAdminData() {
    try {
      const sessionData = await apiRequest<{ user: User }>("/auth/me");
      if (sessionData.user.platform_role !== "SUPER_ADMIN") {
        router.replace("/dashboard");
        return;
      }
      setAuthorized(true);
      const [healthData, policiesData, auditData, scansData, sessionsData, queueData, aiData] = await Promise.all([
        apiRequest("/admin/health"),
        apiRequest("/admin/policies"),
        apiRequest("/admin/audit-events"),
        apiRequest<Scan[]>("/scans"),
        apiRequest<any[]>("/admin/sessions").catch(() => []),
        apiRequest<QueueMetrics>("/admin/queue").catch(() => null),
        apiRequest<AIProviderStatus>("/admin/ai-providers").catch(() => null),
      ]);
      setHealth(healthData);
      setPolicies(policiesData);
      setAuditEvents(auditData);
      setScans(scansData);
      setSessions(sessionsData || []);
      setQueue(queueData);
      setAiProviders(aiData);
    } catch (err: any) {
      if (err?.status === 401 || err?.statusCode === 401 || err?.code === "UNAUTHORIZED") {
        router.replace("/login");
        return;
      }
      if (err?.status === 403 || err?.statusCode === 403 || err?.code === "FORBIDDEN") {
        router.replace("/dashboard");
        return;
      }
      console.error(err);
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    loadAdminData();
  }, []);

  const executeStopScan = async () => {
    if (!stopScanTargetId) return;
    setStopping(true);
    try {
      await apiRequest(`/scans/${stopScanTargetId}/cancel`, { method: "POST" });
      toast({
        title: "Assessment Halted",
        description: "Emergency cancellation signal delivered to worker node.",
        variant: "warning",
      });
      await loadAdminData();
    } catch (err: any) {
      toast({
        title: "Stop Failed",
        description: err.message || "Could not halt assessment.",
        variant: "error",
      });
    } finally {
      setStopping(false);
      setStopScanTargetId(null);
    }
  };

  if (loading) {
    return (
      <div className="space-y-6 max-w-6xl mx-auto">
        <Skeleton className="h-10 w-64 rounded-lg" />
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
          <Skeleton className="h-28 rounded-xl" />
          <Skeleton className="h-28 rounded-xl" />
          <Skeleton className="h-28 rounded-xl" />
        </div>
        <SkeletonTable rows={5} />
      </div>
    );
  }

  if (!authorized) {
    return null;
  }

  const activeScans = scans.filter((s) => ["queued", "running", "provisioning"].includes(s.status));

  return (
    <div className="space-y-8 max-w-6xl mx-auto animate-fade-in">
      <div>
        <h1 className="text-2xl font-bold text-ink tracking-tight">Super Admin Operations & Log Monitoring</h1>
        <p className="text-muted text-sm mt-1">
          Monitor system services, active scans in progress, real-time worker logs, and immutable audit logs.
        </p>
      </div>

      {/* Separation of Duties Banner */}
      <Card className="p-5 border-accent/20 bg-accent/5 space-y-2">
        <div className="flex items-center space-x-2 text-accent text-xs font-semibold uppercase tracking-wider">
          <Activity className="w-[18px] h-[18px] shrink-0" />
          <span>Administrator Oversight & Live Monitoring Mode</span>
        </div>
        <p className="text-xs text-ink leading-relaxed">
          • <strong>Live Assessment Telemetry:</strong> Admins can inspect real-time logs and worker execution status for all active scans across the platform.
        </p>
        <p className="text-xs text-muted leading-relaxed">
          • <strong>Separation of Duties (Section 09):</strong> Administrators govern safety limits and monitor operations, but <strong>cannot launch scans</strong>. Scans must be initiated by authorized <strong>Security Analysts</strong>.
        </p>
        <p className="text-xs text-warning leading-relaxed">
          • <strong>Emergency Control:</strong> Super Admins possess authorization to emergency-halt or cancel any runaway scan.
        </p>
      </Card>

      {/* 1. System Health Cards */}
      <SystemHealthGrid health={health} activeScansCount={activeScans.length} />

      {/* 2. Durable Job Queue Telemetry */}
      <QueueMetricsGrid queue={queue} />

      {/* 3. Live Platform Scans Table */}
      <PlatformScansTable
        scans={scans}
        activeScansCount={activeScans.length}
        onStopScan={(id) => setStopScanTargetId(id)}
      />

      {/* 4. Preset Budgets */}
      <PresetBudgetsGrid policies={policies} onSaved={loadAdminData} />

      {/* 5. AI Planner Provider Health */}
      <AIProvidersGrid status={aiProviders} />

      {/* 4. Active User Sessions */}
      <Card className="overflow-hidden">
        <div className="p-5 border-b border-line flex items-center justify-between">
          <div className="flex items-center space-x-2">
            <Users className="w-[20px] h-[20px] text-[#C6F432] shrink-0" />
            <h3 className="font-semibold text-ink text-sm sm:text-base">
              Active User Sessions ({sessions.length})
            </h3>
          </div>
          <span className="text-xs font-mono text-muted">Session Hijacking Protection</span>
        </div>
        {sessions.length === 0 ? (
          <div className="p-6 text-xs text-muted text-center">No active user sessions found.</div>
        ) : (
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-canvas text-muted border-b border-line uppercase font-mono">
                <tr>
                  <th className="px-4 py-3">User</th>
                  <th className="px-4 py-3">Role</th>
                  <th className="px-4 py-3">IP Address</th>
                  <th className="px-4 py-3">Last Active</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-line">
                {sessions.map((s) => (
                  <tr key={s.id} className="hover:bg-white/[0.02]">
                    <td className="px-4 py-3">
                      <div className="font-semibold text-ink">{s.user_name || "User"}</div>
                      <div className="font-mono text-[11px] text-muted">{s.user_email}</div>
                    </td>
                    <td className="px-4 py-3 font-mono">{s.platform_role}</td>
                    <td className="px-4 py-3 font-mono text-muted">{s.ip_address || "unknown"}</td>
                    <td className="px-4 py-3 font-mono text-muted">
                      {s.last_seen_at ? new Date(s.last_seen_at).toLocaleString() : "—"}
                    </td>
                    <td className="px-4 py-3 text-right">
                      <button
                        type="button"
                        disabled={revokingSessionId === s.id}
                        onClick={async () => {
                          setRevokingSessionId(s.id);
                          try {
                            await apiRequest(`/admin/sessions/${s.id}/revoke`, { method: "POST" });
                            toast({
                              title: "Session Revoked",
                              description: `Terminated session for ${s.user_email || s.id}.`,
                              variant: "warning",
                            });
                            await loadAdminData();
                          } catch (err: any) {
                            toast({
                              title: "Revoke Failed",
                              description: err?.message || "Could not revoke session.",
                              variant: "error",
                            });
                          } finally {
                            setRevokingSessionId(null);
                          }
                        }}
                        className="inline-flex items-center gap-1.5 min-h-[34px] px-3 py-1 rounded-lg bg-red-500/10 hover:bg-red-500/20 border border-red-500/30 text-red-400 font-semibold transition disabled:opacity-50"
                      >
                        <ShieldOff className="w-[16px] h-[16px] shrink-0" />
                        <span>{revokingSessionId === s.id ? "Revoking..." : "Revoke"}</span>
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Card>

      {/* 5. Platform Audit Log */}
      <AuditEventsTable auditEvents={auditEvents} />

      {/* Emergency Cancellation Dialog */}
      <ConfirmDialog
        open={!!stopScanTargetId}
        onOpenChange={(open) => !open && setStopScanTargetId(null)}
        title="Emergency Halt Assessment?"
        description="Are you sure you want to emergency stop this assessment across all workers? The scan will be moved to cancelled state immediately."
        confirmLabel="Halt Assessment"
        cancelLabel="Keep Running"
        variant="danger"
        loading={stopping}
        onConfirm={executeStopScan}
      />
    </div>
  );
}
