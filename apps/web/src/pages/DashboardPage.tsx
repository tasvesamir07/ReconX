import { Link } from "react-router-dom";
import { FileCheck2, ScanSearch, ShieldCheck } from "lucide-react";
import { useAuth } from "@/auth/AuthContext";
import { AppShell } from "@/components/layout/AppShell";
import { Button } from "@/components/primitives/Button";
import { SignalLineCard, Skeleton } from "@/components/primitives/SignalLineCard";

export function DashboardPage() {
  const { user, loading } = useAuth();

  if (loading) {
    return (
      <AppShell>
        <div className="space-y-6">
          <Skeleton className="h-8 w-64" />
          <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-32 w-full" />
            <Skeleton className="h-32 w-full" />
          </div>
        </div>
      </AppShell>
    );
  }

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
              <Button variant="primary">New Assessment</Button>
            </Link>
          </div>
        </div>

        {/* Authorization Status Strip */}
        <SignalLineCard className="p-5 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <ShieldCheck className="w-5 h-5 text-accent shrink-0" aria-hidden="true" />
            <div>
              <div className="text-14 font-medium text-text">Authorization Status</div>
              <div className="text-13 text-muted">
                No approved domains yet. Upload a signed authorization letter for Moderator review.
              </div>
            </div>
          </div>
          <Link to="/dashboard/authorizations" className="text-13 font-medium text-accent hover:underline">
            Submit Letter
          </Link>
        </SignalLineCard>

        {/* Honest Empty States (Phase 3/4 will wire live endpoints) */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <SignalLineCard className="p-6 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-heading text-16 font-semibold">Approved Domains &amp; Expiry</h2>
              <FileCheck2 className="w-4 h-4 text-muted" aria-hidden="true" />
            </div>
            <p className="text-13 text-muted">
              Approved domains and remaining authorization windows will appear here once a Moderator
              approves your scope.
            </p>
          </SignalLineCard>

          <SignalLineCard className="p-6 space-y-3">
            <div className="flex items-center justify-between">
              <h2 className="font-heading text-16 font-semibold">Recent Scans &amp; Risk Trend</h2>
              <ScanSearch className="w-4 h-4 text-muted" aria-hidden="true" />
            </div>
            <p className="text-13 text-muted">
              No assessments run yet. Submit an approved target URL to launch a controlled scan.
            </p>
          </SignalLineCard>
        </div>
      </div>
    </AppShell>
  );
}
