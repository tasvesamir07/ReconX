import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { GitCompare } from "lucide-react";
import { apiRequest, ScanDiffResponse, ScanPublic } from "@/api/client";
import { AppShell } from "@/components/layout/AppShell";
import { Button } from "@/components/primitives/Button";
import { Severity, SeverityBadge } from "@/components/primitives/SeverityBadge";
import { SignalLineCard, Skeleton } from "@/components/primitives/SignalLineCard";

export function ScanHistoryPage() {
  const [scans, setScans] = useState<ScanPublic[]>([]);
  const [loading, setLoading] = useState(true);
  const [scanA, setScanA] = useState("");
  const [scanB, setScanB] = useState("");
  const [diff, setDiff] = useState<ScanDiffResponse | null>(null);

  useEffect(() => {
    apiRequest<ScanPublic[]>("/scans")
      .then((rows) => {
        setScans(rows);
        if (rows[0]) setScanB(rows[0].id);
        if (rows[1]) setScanA(rows[1].id);
      })
      .catch(() => undefined)
      .finally(() => setLoading(false));
  }, []);

  const runDiff = async () => {
    if (!scanA || !scanB) return;
    const res = await apiRequest<ScanDiffResponse>(
      `/scans/diff?scan_a=${encodeURIComponent(scanA)}&scan_b=${encodeURIComponent(scanB)}`
    );
    setDiff(res);
  };

  return (
    <AppShell>
      <div className="space-y-6">
        <div className="flex items-center justify-between gap-4">
          <h1 className="font-heading text-24 sm:text-32 font-semibold">Scan History &amp; Diff</h1>
          <Link to="/dashboard/scans/new">
            <Button variant="primary">New Scan</Button>
          </Link>
        </div>

        <SignalLineCard className="p-6 space-y-4">
          <h2 className="font-heading text-16 font-semibold">Assessments</h2>
          {loading ? (
            <Skeleton className="h-24 w-full" />
          ) : scans.length === 0 ? (
            <p className="text-13 text-muted">No scans recorded yet.</p>
          ) : (
            <div className="space-y-2.5">
              {scans.map((s) => (
                <div
                  key={s.id}
                  className="p-3 rounded-md bg-surface-2 border border-border flex flex-wrap items-center justify-between gap-3"
                >
                  <div>
                    <div className="font-mono text-13 font-medium">{s.target_url}</div>
                    <div className="text-12 font-mono text-muted">
                      {s.level} · {s.status}
                    </div>
                  </div>
                  <div className="flex items-center gap-2">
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

        {scans.length >= 2 && (
          <SignalLineCard className="p-6 space-y-4">
            <div className="flex items-center gap-2 font-heading text-16 font-semibold">
              <GitCompare className="w-4 h-4 text-accent" aria-hidden="true" />
              <span>Two-Scan Diff</span>
            </div>
            <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
              <select
                aria-label="Baseline scan A"
                value={scanA}
                onChange={(e) => setScanA(e.target.value)}
                className="min-h-[44px] px-3 rounded-md bg-surface-2 border border-border font-mono text-12"
              >
                {scans.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.target_host} ({s.id.slice(0, 8)})
                  </option>
                ))}
              </select>
              <select
                aria-label="Comparison scan B"
                value={scanB}
                onChange={(e) => setScanB(e.target.value)}
                className="min-h-[44px] px-3 rounded-md bg-surface-2 border border-border font-mono text-12"
              >
                {scans.map((s) => (
                  <option key={s.id} value={s.id}>
                    {s.target_host} ({s.id.slice(0, 8)})
                  </option>
                ))}
              </select>
              <Button variant="secondary" onClick={() => void runDiff()}>
                Compare Scans
              </Button>
            </div>

            {diff && (
              <div className="grid grid-cols-1 md:grid-cols-3 gap-4 pt-2 text-13">
                <div>
                  <div className="font-mono text-12 text-sev-critical mb-2">
                    New ({diff.new_findings.length})
                  </div>
                  {diff.new_findings.map((f) => (
                    <div key={f.id} className="p-2 rounded bg-surface-2 border border-border mb-1.5">
                      <SeverityBadge severity={f.severity as Severity} />
                      <div className="mt-1 font-medium">{f.title}</div>
                    </div>
                  ))}
                </div>
                <div>
                  <div className="font-mono text-12 text-accent mb-2">
                    Resolved ({diff.resolved_findings.length})
                  </div>
                  {diff.resolved_findings.map((f) => (
                    <div key={f.id} className="p-2 rounded bg-surface-2 border border-border mb-1.5">
                      {f.title}
                    </div>
                  ))}
                </div>
                <div>
                  <div className="font-mono text-12 text-muted mb-2">
                    Unchanged ({diff.unchanged_findings.length})
                  </div>
                  {diff.unchanged_findings.map((f) => (
                    <div key={f.id} className="p-2 rounded bg-surface-2 border border-border mb-1.5">
                      {f.title}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </SignalLineCard>
        )}
      </div>
    </AppShell>
  );
}
