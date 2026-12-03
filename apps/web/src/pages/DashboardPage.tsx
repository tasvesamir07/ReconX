import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { ArrowRight, FileCheck2, ScanSearch, ShieldCheck } from "lucide-react";
import {
  apiRequest,
  ApprovedDomainPublic,
  AuthorizationPublic,
  ScanPublic,
} from "@/api/client";
import { useAuth } from "@/auth/AuthContext";
import { AppShell } from "@/components/layout/AppShell";
import { Button } from "@/components/primitives/Button";
import { SignalLineCard, Skeleton } from "@/components/primitives/SignalLineCard";

export function DashboardPage() {
  const { user, loading } = useAuth();
  const [auths, setAuths] = useState<AuthorizationPublic[]>([]);
  const [domains, setDomains] = useState<ApprovedDomainPublic[]>([]);
  const [scans, setScans] = useState<ScanPublic[]>([]);
  const [loadingData, setLoadingData] = useState(true);

  useEffect(() => {
    if (!user) {
      setLoadingData(false);
      return;
    }
    Promise.all([
      apiRequest<AuthorizationPublic[]>("/authorizations"),
      apiRequest<ApprovedDomainPublic[]>("/domains"),
      apiRequest<ScanPublic[]>("/scans"),
    ])
      .then(([a, d, s]) => {
        setAuths(a);
        setDomains(d);
        setScans(s);
      })
      .catch(() => undefined)
      .finally(() => setLoadingData(false));
  }, [user]);

  if (loading || loadingData) {
    return (
      <AppShell>
        <div className="space-y-6">
          <Skeleton className="h-8 w-64" />
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            <Skeleton className="h-36 w-full" />
            <Skeleton className="h-36 w-full" />
          </div>
        </div>
      </AppShell>
    );
  }

  const activeDomains = domains.filter((d) => !d.revoked_at);

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div>
            <h1 className="font-heading text-24 sm:text-32 font-semibold tracking-tight">
              Client Overview
            </h1>
            <p className="text-14 text-muted">
              {user
                ? `${user.organization_name} · Role: ${user.role}`
                : "Sign in to view your authorized domains and assessments."}
            </p>
          </div>
          <div className="flex items-center gap-3">
            <Link to="/dashboard/authorizations">
              <Button variant="secondary">Upload Authorization</Button>
            </Link>
            <Link to="/dashboard/scans/new">
              <Button variant="primary">
                <span>New Assessment</span>
                <ArrowRight className="w-4 h-4" aria-hidden="true" />
              </Button>
            </Link>
          </div>
        </div>

        <SignalLineCard
          active={activeDomains.length > 0}
          className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4"
        >
          <div className="flex items-center gap-3">
            <span className="w-10 h-10 rounded-md bg-accent/15 border border-accent/30 flex items-center justify-center text-accent shrink-0">
              <ShieldCheck className="w-5 h-5" aria-hidden="true" />
            </span>
            <div>
              <div className="text-14 font-medium text-text">Authorization Status</div>
              <div className="text-13 text-muted">
                {activeDomains.length > 0
                  ? `${activeDomains.length} active approved domain(s) · ${auths.length} total submission(s).`
                  : "No approved domains yet. Upload a signed authorization letter for Moderator review."}
              </div>
            </div>
          </div>
          <Link to="/dashboard/authorizations" className="text-13 font-medium text-accent hover:underline">
            Manage Authorizations
          </Link>
        </SignalLineCard>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <SignalLineCard className="p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-heading text-16 font-semibold">Approved Domains &amp; Expiry</h2>
              <FileCheck2 className="w-4 h-4 text-muted" aria-hidden="true" />
            </div>
            {activeDomains.length === 0 ? (
              <p className="text-13 text-muted">
                Approved domains and remaining authorization windows will appear here once a Moderator
                approves your scope.
              </p>
            ) : (
              <div className="space-y-3">
                {activeDomains.map((d) => {
                  const daysLeft = Math.max(
                    0,
                    Math.ceil((new Date(d.expires_at).getTime() - Date.now()) / 86400000)
                  );
                  const pct = Math.min(100, Math.round((daysLeft / 30) * 100));
                  return (
                    <div
                      key={d.id}
                      className="p-3.5 rounded-md bg-surface-2 border border-border space-y-2"
                    >
                      <div className="flex items-center justify-between text-13">
                        <span className="font-mono font-medium">{d.domain}</span>
                        <span className="font-mono text-muted tabular-nums">
                          {daysLeft}d remaining
                        </span>
                      </div>
                      <div className="h-1.5 w-full rounded-pill bg-border overflow-hidden">
                        <div className="h-full bg-accent" style={{ width: `${pct}%` }} />
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </SignalLineCard>

          <SignalLineCard className="p-6 space-y-4">
            <div className="flex items-center justify-between">
              <h2 className="font-heading text-16 font-semibold">Recent Scans</h2>
              <ScanSearch className="w-4 h-4 text-muted" aria-hidden="true" />
            </div>
            {scans.length === 0 ? (
              <p className="text-13 text-muted">
                No assessments run yet. Submit an approved target URL to launch a controlled scan.
              </p>
            ) : (
              <div className="space-y-2.5">
                {scans.slice(0, 5).map((s) => (
                  <div
                    key={s.id}
                    className="p-3 rounded-md bg-surface-2 border border-border flex items-center justify-between gap-3 text-13"
                  >
                    <div className="min-w-0">
                      <div className="font-mono font-medium truncate">{s.target_host}</div>
                      <div className="text-12 font-mono text-muted">
                        {s.level} · {s.status}
                      </div>
                    </div>
                    <div className="flex items-center gap-3 shrink-0">
                      <Link
                        to={`/dashboard/scans/${s.id}`}
                        className="text-12 font-mono text-accent hover:underline"
                      >
                        Monitor
                      </Link>
                      <Link
                        to={`/dashboard/reports/${s.id}`}
                        className="text-12 font-mono text-text hover:underline"
                      >
                        Report
                      </Link>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </SignalLineCard>
        </div>
      </div>
    </AppShell>
  );
}
