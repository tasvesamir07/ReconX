import { useCallback, useEffect, useState } from "react";
import { ShieldAlert, ShieldCheck } from "lucide-react";
import {
  AdminOverviewResponse,
  ApiError,
  apiRequest,
  AuditChainVerifyResponse,
  AuditLogEntry,
  CommandLogPublic,
  LiveOperationScan,
  PolicyPublic,
  UserPublic,
} from "@/api/client";
import { AppShell } from "@/components/layout/AppShell";
import { Button, HoldButton } from "@/components/primitives/Button";
import { SignalLineCard, Skeleton } from "@/components/primitives/SignalLineCard";

type AdminTab = "overview" | "users" | "policies" | "operations" | "commands" | "audit";

export function AdminPage() {
  const [tab, setTab] = useState<AdminTab>("overview");
  const [overview, setOverview] = useState<AdminOverviewResponse | null>(null);
  const [users, setUsers] = useState<UserPublic[]>([]);
  const [policies, setPolicies] = useState<PolicyPublic[]>([]);
  const [ops, setOps] = useState<LiveOperationScan[]>([]);
  const [commands, setCommands] = useState<CommandLogPublic[]>([]);
  const [auditLogs, setAuditLogs] = useState<AuditLogEntry[]>([]);
  const [chainStatus, setChainStatus] = useState<AuditChainVerifyResponse | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const [draftMode, setDraftMode] = useState<"controlled" | "unrestricted">("controlled");
  const [draftParallel, setDraftParallel] = useState(3);
  const [draftRpm, setDraftRpm] = useState(60);
  const [publishing, setPublishing] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      const [ov, u, p, o, c, a, ch] = await Promise.all([
        apiRequest<AdminOverviewResponse>("/admin/overview"),
        apiRequest<UserPublic[]>("/admin/users"),
        apiRequest<PolicyPublic[]>("/admin/policies"),
        apiRequest<LiveOperationScan[]>("/admin/operations"),
        apiRequest<CommandLogPublic[]>("/admin/command-logs"),
        apiRequest<AuditLogEntry[]>("/admin/audit-logs"),
        apiRequest<AuditChainVerifyResponse>("/admin/audit-logs/verify"),
      ]);
      setOverview(ov);
      setUsers(u);
      setPolicies(p);
      setOps(o);
      setCommands(c);
      setAuditLogs(a);
      setChainStatus(ch);
      const activePol = p.find((x) => x.is_active);
      if (activePol) {
        setDraftMode(activePol.mode);
        setDraftParallel(Number((activePol.limits as Record<string, unknown>).max_parallel ?? 3));
        setDraftRpm(Number((activePol.limits as Record<string, unknown>).max_requests_per_min ?? 60));
      }
    } catch (err) {
      setError(err instanceof ApiError ? err.detail : "Admin access required.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadAll();
  }, [loadAll]);

  const publishPolicy = async () => {
    setPublishing(true);
    try {
      await apiRequest<PolicyPublic>("/admin/policies", {
        method: "POST",
        body: JSON.stringify({
          mode: draftMode,
          tool_allowlist: {
            tls_inspector: { levels: ["normal", "moderate", "ultimate"], safety_class: "passive" },
            security_headers: { levels: ["normal", "moderate", "ultimate"], safety_class: "passive" },
            cookie_audit: { levels: ["normal", "moderate", "ultimate"], safety_class: "passive" },
            tech_fingerprint: { levels: ["moderate", "ultimate"], safety_class: "passive" },
            baseline_probe: { levels: ["ultimate"], safety_class: "active_safe" },
          },
          limits: { max_parallel: draftParallel, max_requests_per_min: draftRpm },
        }),
      });
      await loadAll();
    } finally {
      setPublishing(false);
    }
  };

  const rollbackPolicy = async (version: number) => {
    await apiRequest(`/admin/policies/${version}/rollback`, { method: "POST" });
    await loadAll();
  };

  const forceStopScan = async (scanId: string) => {
    await apiRequest(`/admin/operations/scans/${scanId}/force-stop`, { method: "POST" });
    await loadAll();
  };

  const activePolicy = policies.find((p) => p.is_active);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="font-heading text-24 sm:text-32 font-semibold">Admin Console</h1>
            <p className="text-14 text-muted">
              Platform users, versioned execution policies, live operations, and hash-chained audit
              logs. (Letter approval remains Moderator-only.)
            </p>
          </div>
          {chainStatus && (
            <span
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-pill border text-12 font-mono ${
                chainStatus.valid
                  ? "border-accent/40 bg-accent/10 text-accent"
                  : "border-sev-critical/40 bg-sev-critical/10 text-sev-critical"
              }`}
            >
              {chainStatus.valid ? (
                <ShieldCheck className="w-4 h-4" aria-hidden="true" />
              ) : (
                <ShieldAlert className="w-4 h-4" aria-hidden="true" />
              )}
              <span>
                {chainStatus.valid
                  ? `Audit Chain Verified (${chainStatus.checked_rows} rows)`
                  : `Chain Broken at #${chainStatus.broken_seq}`}
              </span>
            </span>
          )}
        </div>

        <div role="tablist" aria-label="Admin sections" className="flex flex-wrap gap-2">
          {(
            [
              ["overview", "Overview"],
              ["users", "Users & Roles"],
              ["policies", "Execution Policies"],
              ["operations", "Live Operations"],
              ["commands", "Command Logs"],
              ["audit", "Audit Log"],
            ] as const
          ).map(([id, label]) => (
            <button
              key={id}
              type="button"
              role="tab"
              aria-selected={tab === id}
              onClick={() => setTab(id)}
              className={`min-h-[40px] px-3.5 rounded-md border text-13 font-medium ${
                tab === id
                  ? "bg-surface-2 border-accent text-accent"
                  : "bg-surface border-border text-muted hover:text-text"
              }`}
            >
              {label}
            </button>
          ))}
        </div>

        {loading ? (
          <Skeleton className="h-64 w-full" />
        ) : error ? (
          <SignalLineCard className="p-6 text-14 text-sev-critical">{error}</SignalLineCard>
        ) : (
          <>
            {tab === "overview" && overview && (
              <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
                <SignalLineCard className="p-5">
                  <div className="text-12 font-mono text-muted">Total Users</div>
                  <div className="text-24 font-heading font-semibold tabular-nums mt-1">
                    {overview.total_users}
                  </div>
                </SignalLineCard>
                <SignalLineCard active={overview.active_scans > 0} className="p-5">
                  <div className="text-12 font-mono text-muted">Running / Queued</div>
                  <div className="text-24 font-heading font-semibold tabular-nums mt-1">
                    {overview.active_scans} / {overview.queued_scans}
                  </div>
                </SignalLineCard>
                <SignalLineCard className="p-5">
                  <div className="text-12 font-mono text-muted">Active Policy</div>
                  <div className="text-24 font-heading font-semibold font-mono mt-1">
                    v{overview.active_policy_version ?? 0} ({overview.active_policy_mode ?? "none"})
                  </div>
                </SignalLineCard>
                <SignalLineCard className="p-5">
                  <div className="text-12 font-mono text-muted">Audit Rows</div>
                  <div className="text-24 font-heading font-semibold tabular-nums mt-1">
                    {overview.audit_rows_checked}
                  </div>
                </SignalLineCard>
              </div>
            )}

            {tab === "users" && (
              <SignalLineCard className="p-6 space-y-3">
                <h2 className="font-heading text-20 font-semibold">Users &amp; Roles</h2>
                <div className="space-y-2">
                  {users.map((u) => (
                    <div
                      key={u.id}
                      className="p-3 rounded-md bg-surface-2 border border-border flex flex-wrap items-center justify-between gap-3 text-13"
                    >
                      <div>
                        <div className="font-medium">{u.full_name}</div>
                        <div className="font-mono text-12 text-muted">{u.email}</div>
                      </div>
                      <span className="font-mono uppercase text-12 px-2.5 py-1 rounded-pill border border-border">
                        {u.role}
                      </span>
                    </div>
                  ))}
                </div>
              </SignalLineCard>
            )}

            {tab === "policies" && (
              <div className="space-y-6">
                <SignalLineCard active className="p-6 space-y-5">
                  <h2 className="font-heading text-20 font-semibold">Publish Execution Policy</h2>
                  <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                    {(["controlled", "unrestricted"] as const).map((m) => (
                      <button
                        key={m}
                        type="button"
                        aria-pressed={draftMode === m}
                        onClick={() => setDraftMode(m)}
                        className={`p-4 rounded-md border text-left ${
                          draftMode === m
                            ? "border-accent bg-surface-2"
                            : "border-border bg-surface"
                        }`}
                      >
                        <div className="font-heading text-16 font-semibold capitalize">{m}</div>
                        <div className="text-12 text-muted mt-1">
                          {m === "controlled"
                            ? "Enforces all 8 Policy Controller gates."
                            : "Relaxes Gates 1, 2, 8; Gates 3-7 & container hardening stay enforced."}
                        </div>
                      </button>
                    ))}
                  </div>

                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                    <div>
                      <label htmlFor="pol-par" className="block text-13 font-medium mb-1">
                        Max Parallel Workers: {draftParallel}
                      </label>
                      <input
                        id="pol-par"
                        type="range"
                        min={1}
                        max={8}
                        value={draftParallel}
                        onChange={(e) => setDraftParallel(Number(e.target.value))}
                        className="w-full"
                      />
                    </div>
                    <div>
                      <label htmlFor="pol-rpm" className="block text-13 font-medium mb-1">
                        Max Requests / Min: {draftRpm}
                      </label>
                      <input
                        id="pol-rpm"
                        type="range"
                        min={10}
                        max={300}
                        step={10}
                        value={draftRpm}
                        onChange={(e) => setDraftRpm(Number(e.target.value))}
                        className="w-full"
                      />
                    </div>
                  </div>

                  <div className="p-3 rounded-md bg-bg border border-border font-mono text-12">
                    Diff Preview vs v{activePolicy?.version ?? 0}: mode{" "}
                    {activePolicy?.mode ?? "none"} -&gt; {draftMode} | max_parallel:{" "}
                    {draftParallel} | rpm: {draftRpm}
                  </div>

                  <Button loading={publishing} onClick={() => void publishPolicy()}>
                    Publish Policy Version
                  </Button>
                </SignalLineCard>

                <SignalLineCard className="p-6 space-y-3">
                  <h2 className="font-heading text-16 font-semibold">Version History &amp; Rollback</h2>
                  {policies.map((p) => (
                    <div
                      key={p.id}
                      className="p-3 rounded-md bg-surface-2 border border-border flex items-center justify-between text-13"
                    >
                      <span className="font-mono">
                        v{p.version} · {p.mode} {p.is_active ? "(ACTIVE)" : ""}
                      </span>
                      {!p.is_active && (
                        <Button variant="secondary" size="sm" onClick={() => void rollbackPolicy(p.version)}>
                          Rollback
                        </Button>
                      )}
                    </div>
                  ))}
                </SignalLineCard>
              </div>
            )}

            {tab === "operations" && (
              <SignalLineCard className="p-6 space-y-3">
                <h2 className="font-heading text-20 font-semibold">Live Operations</h2>
                {ops.length === 0 ? (
                  <p className="text-13 text-muted">No active or queued scans.</p>
                ) : (
                  ops.map((s) => (
                    <div
                      key={s.id}
                      className="p-3 rounded-md bg-surface-2 border border-border flex flex-wrap items-center justify-between gap-3"
                    >
                      <div>
                        <div className="font-mono text-13">{s.target_url}</div>
                        <div className="text-12 text-muted font-mono">
                          {s.status} · {s.mode}
                        </div>
                      </div>
                      <HoldButton
                        label="Force Stop"
                        holdingLabel="Stopping…"
                        onConfirm={() => void forceStopScan(s.id)}
                      />
                    </div>
                  ))
                )}
              </SignalLineCard>
            )}

            {tab === "commands" && (
              <SignalLineCard className="p-6 space-y-3">
                <h2 className="font-heading text-20 font-semibold">Argv Command Logs</h2>
                {commands.length === 0 ? (
                  <p className="text-13 text-muted">No command executions recorded.</p>
                ) : (
                  <div className="space-y-2 font-mono text-12">
                    {commands.map((c) => (
                      <div key={c.id} className="p-3 rounded bg-surface-2 border border-border">
                        <div className="flex justify-between">
                          <span>{c.tool_name}</span>
                          <span>{c.gate_denied ? `BLOCKED: ${c.gate_denied}` : c.status}</span>
                        </div>
                        <div className="text-muted mt-1 break-all">{c.argv.join(" ")}</div>
                      </div>
                    ))}
                  </div>
                )}
              </SignalLineCard>
            )}

            {tab === "audit" && (
              <SignalLineCard className="p-6 space-y-3">
                <h2 className="font-heading text-20 font-semibold">Hash-Chained Audit Log</h2>
                <div className="space-y-2 font-mono text-12">
                  {auditLogs.map((a) => (
                    <div key={a.seq} className="p-3 rounded bg-surface-2 border border-border">
                      <div className="flex justify-between">
                        <span>
                          #{a.seq} · {a.action}
                        </span>
                        <span className="text-muted">{a.actor_role ?? "system"}</span>
                      </div>
                      <div className="text-muted truncate mt-1">hash: {a.row_hash}</div>
                    </div>
                  ))}
                </div>
              </SignalLineCard>
            )}
          </>
        )}
      </div>
    </AppShell>
  );
}
