import { useEffect, useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Check, ChevronDown, Download, FileText, X } from "lucide-react";
import {
  ApiError,
  apiRequest,
  EvidencePublic,
  FindingPublic,
  ReportBundlePublic,
} from "@/api/client";
import { AppShell } from "@/components/layout/AppShell";
import { Button } from "@/components/primitives/Button";
import { Severity, SeverityBadge } from "@/components/primitives/SeverityBadge";
import { SignalLineCard, Skeleton } from "@/components/primitives/SignalLineCard";

export function ReportPage() {
  const { scanId } = useParams<{ scanId: string }>();
  const [report, setReport] = useState<ReportBundlePublic | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [sevFilter, setSevFilter] = useState<string>("all");
  const [drawerEvidence, setDrawerEvidence] = useState<EvidencePublic | null>(null);
  const [activeStackTab, setActiveStackTab] = useState<Record<string, string>>({});
  const [traceOpen, setTraceOpen] = useState(false);
  const [scrollPct, setScrollPct] = useState(0);

  useEffect(() => {
    const onScroll = () => {
      const h = document.documentElement.scrollHeight - window.innerHeight;
      setScrollPct(h > 0 ? Math.min(100, Math.round((window.scrollY / h) * 100)) : 0);
    };
    window.addEventListener("scroll", onScroll, { passive: true });
    return () => window.removeEventListener("scroll", onScroll);
  }, []);

  useEffect(() => {
    if (!scanId) return;
    apiRequest<ReportBundlePublic>(`/scans/${scanId}/report`)
      .then((data) => setReport(data))
      .catch((err) =>
        setError(err instanceof ApiError ? err.detail : "Unable to load report.")
      )
      .finally(() => setLoading(false));
  }, [scanId]);

  const evidenceMap = useMemo(() => {
    const map = new Map<string, EvidencePublic>();
    report?.evidences.forEach((e) => map.set(e.id, e));
    return map;
  }, [report]);

  const toggleFixed = async (findingId: string) => {
    const updated = await apiRequest<FindingPublic>(`/findings/${findingId}/fixed`, {
      method: "PATCH",
    });
    setReport((prev) =>
      prev
        ? {
            ...prev,
            findings: prev.findings.map((f) => (f.id === findingId ? updated : f)),
          }
        : null
    );
  };

  if (loading) {
    return (
      <AppShell>
        <div className="space-y-4">
          <Skeleton className="h-12 w-72" />
          <Skeleton className="h-64 w-full" />
        </div>
      </AppShell>
    );
  }

  if (error || !report) {
    return (
      <AppShell>
        <SignalLineCard className="p-6 space-y-3">
          <div className="text-16 font-heading font-semibold text-sev-critical">
            {error || "Report not found"}
          </div>
          <Link to="/dashboard/scans" className="text-13 text-accent hover:underline">
            Back to Scan History
          </Link>
        </SignalLineCard>
      </AppShell>
    );
  }

  const filteredFindings = report.findings.filter(
    (f) => sevFilter === "all" || f.severity === sevFilter
  );

  const sevCounts = (["critical", "high", "medium", "low", "info", "uncertain"] as Severity[]).map(
    (sev) => ({
      sev,
      count: report.findings.filter((f) => f.severity === sev).length,
    })
  );

  return (
    <AppShell>
      {/* Reading-progress line */}
      <div
        aria-hidden="true"
        className="fixed top-16 left-0 h-[2px] bg-accent z-30 no-print"
        style={{ width: `${scrollPct}%` }}
      />

      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Scroll-spy TOC */}
        <aside className="lg:col-span-3 hidden lg:block no-print">
          <div className="sticky top-24 space-y-2 p-4 rounded-lg border border-border bg-surface text-13">
            <div className="text-12 font-mono uppercase text-muted mb-2">Report Sections</div>
            <a href="#summary" className="block py-1 text-muted hover:text-text">
              Executive Summary
            </a>
            <a href="#findings" className="block py-1 text-muted hover:text-text">
              Findings ({report.findings.length})
            </a>
            <a href="#versions" className="block py-1 text-muted hover:text-text">
              Software &amp; NVD Matches
            </a>
            <a href="#trace" className="block py-1 text-muted hover:text-text">
              Scan Execution Trace
            </a>
          </div>
        </aside>

        {/* Main Report */}
        <div className="lg:col-span-9 space-y-6">
          <SignalLineCard active className="p-6 flex flex-wrap items-center justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2.5">
                <h1 className="font-heading text-24 font-semibold">Assessment Report</h1>
                <span
                  className={`px-2.5 py-0.5 rounded-pill text-12 font-mono uppercase border ${
                    report.completeness === "complete"
                      ? "border-accent/40 bg-accent/10 text-accent"
                      : "border-sev-medium/40 bg-sev-medium/10 text-sev-medium"
                  }`}
                >
                  {report.completeness}
                </span>
              </div>
              <div className="text-13 font-mono text-muted">{report.target_url}</div>
              {report.completeness_reason && (
                <div className="text-12 text-sev-medium">{report.completeness_reason}</div>
              )}
            </div>

            <div className="flex items-center gap-2 no-print">
              <Button variant="secondary" onClick={() => window.print()}>
                <FileText className="w-4 h-4" aria-hidden="true" />
                <span>Print</span>
              </Button>
              <a
                href={`/api/v1/scans/${report.scan_id}/report/pdf`}
                className="min-h-[44px] px-4 rounded-md bg-accent text-accent-ink text-14 font-medium inline-flex items-center gap-2"
              >
                <Download className="w-4 h-4" aria-hidden="true" />
                <span>Download PDF</span>
              </a>
            </div>
          </SignalLineCard>

          {/* Severity Distribution Bar (no vanity score) */}
          <SignalLineCard className="p-5 space-y-3">
            <div className="text-13 font-medium">Severity Distribution</div>
            <div className="flex flex-wrap gap-2">
              {sevCounts.map(({ sev, count }) => (
                <button
                  key={sev}
                  type="button"
                  onClick={() => setSevFilter(sevFilter === sev ? "all" : sev)}
                  className={`inline-flex items-center gap-1.5 rounded-pill p-1 border transition-colors ${
                    sevFilter === sev ? "border-accent bg-surface-2" : "border-transparent"
                  }`}
                >
                  <SeverityBadge severity={sev} />
                  <span className="font-mono text-12 px-1 tabular-nums">{count}</span>
                </button>
              ))}
            </div>
          </SignalLineCard>

          {/* Executive Summary */}
          <section id="summary" className="scroll-mt-24">
            <SignalLineCard className="p-6 space-y-3">
              <h2 className="font-heading text-20 font-semibold">Executive Summary</h2>
              <div className="space-y-2 text-14">
                {report.executive_summary.map((s, idx) => {
                  const text = String(s.text ?? "");
                  const evIds = Array.isArray(s.evidence_ids) ? (s.evidence_ids as string[]) : [];
                  return (
                    <p key={idx} className="leading-relaxed">
                      {text}{" "}
                      {evIds.map((eid, i) => {
                        const ev = evidenceMap.get(eid);
                        return ev ? (
                          <button
                            key={eid}
                            type="button"
                            onClick={() => setDrawerEvidence(ev)}
                            className="ml-1 text-12 font-mono text-accent hover:underline"
                          >
                            [ev:{i + 1}]
                          </button>
                        ) : null;
                      })}
                    </p>
                  );
                })}
              </div>
            </SignalLineCard>
          </section>

          {/* Findings */}
          <section id="findings" className="scroll-mt-24 space-y-4">
            <h2 className="font-heading text-20 font-semibold">Findings</h2>
            {filteredFindings.length === 0 ? (
              <SignalLineCard className="p-6 text-14 text-muted">
                No findings match the current filter.
              </SignalLineCard>
            ) : (
              filteredFindings.map((f) => {
                const stacks = Object.keys(f.how_to_fix || {});
                const activeTab = activeStackTab[f.id] ?? stacks[0] ?? "";
                return (
                  <SignalLineCard
                    key={f.id}
                    className={`p-6 space-y-4 ${f.is_uncertain ? "border-sev-uncertain/50" : ""}`}
                  >
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div className="flex items-center gap-2.5">
                        <SeverityBadge severity={f.severity as Severity} />
                        <h3 className="font-heading text-16 font-semibold">{f.title}</h3>
                      </div>
                      <button
                        type="button"
                        onClick={() => void toggleFixed(f.id)}
                        className={`min-h-[36px] px-3 rounded-md border text-12 font-medium inline-flex items-center gap-1.5 no-print ${
                          f.is_fixed
                            ? "border-accent bg-accent/15 text-accent"
                            : "border-border bg-surface-2 text-muted hover:text-text"
                        }`}
                      >
                        <Check className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>{f.is_fixed ? "Marked Fixed" : "Mark as Fixed"}</span>
                      </button>
                    </div>

                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-13">
                      <div>
                        <div className="text-12 font-mono uppercase text-muted mb-1">
                          What We Saw
                        </div>
                        <p>{f.what_we_saw}</p>
                      </div>
                      <div>
                        <div className="text-12 font-mono uppercase text-muted mb-1">
                          Why It Matters
                        </div>
                        <p>{f.why_it_matters}</p>
                      </div>
                    </div>

                    {stacks.length > 0 && (
                      <div className="space-y-2 pt-2 border-t border-border">
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="text-12 font-mono uppercase text-muted">
                            {f.is_uncertain ? "How to Verify:" : "How to Fix:"}
                          </span>
                          {stacks.map((st) => (
                            <button
                              key={st}
                              type="button"
                              onClick={() =>
                                setActiveStackTab((prev) => ({ ...prev, [f.id]: st }))
                              }
                              className={`px-2.5 py-1 rounded-sm text-12 font-mono ${
                                activeTab === st
                                  ? "bg-surface-2 text-accent border border-border"
                                  : "text-muted hover:text-text"
                              }`}
                            >
                              {st}
                            </button>
                          ))}
                        </div>
                        <pre className="p-3 rounded-md bg-bg border border-border font-mono text-12 overflow-x-auto">
                          {String((f.how_to_fix as Record<string, unknown>)[activeTab] ?? "")}
                        </pre>
                      </div>
                    )}
                  </SignalLineCard>
                );
              })
            )}
          </section>

          {/* Software Versions & NVD */}
          <section id="versions" className="scroll-mt-24">
            <SignalLineCard className="p-6 space-y-3">
              <h2 className="font-heading text-20 font-semibold">
                Software Versions &amp; NVD Matches
              </h2>
              {report.detected_versions.length === 0 ? (
                <p className="text-13 text-muted">
                  No software versions detected above NVD confidence threshold (0.85).
                </p>
              ) : (
                <div className="overflow-x-auto">
                  <table className="w-full text-left text-13 border-collapse">
                    <thead>
                      <tr className="border-b border-border text-muted">
                        <th className="py-2 pr-4">Product</th>
                        <th className="py-2 pr-4">Version</th>
                        <th className="py-2 pr-4">Confidence</th>
                        <th className="py-2">NVD Match</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-border/60 font-mono">
                      {report.detected_versions.map((v, i) => (
                        <tr key={i}>
                          <td className="py-2 pr-4">{String(v.product)}</td>
                          <td className="py-2 pr-4">{String(v.version)}</td>
                          <td className="py-2 pr-4">{String(v.confidence)}</td>
                          <td className="py-2">
                            {v.nvd_matched && Array.isArray(v.cves)
                              ? (v.cves as Array<{ cve_id: string }>)
                                  .map((c) => c.cve_id)
                                  .join(", ")
                              : "Below threshold / none"}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </SignalLineCard>
          </section>

          {/* Collapsed Scan Trace */}
          <section id="trace" className="scroll-mt-24">
            <SignalLineCard className="p-6 space-y-3">
              <button
                type="button"
                aria-expanded={traceOpen}
                onClick={() => setTraceOpen((o) => !o)}
                className="w-full flex items-center justify-between text-left"
              >
                <span className="font-heading text-20 font-semibold">
                  Scan Execution Trace ({report.scan_trace.length} steps)
                </span>
                <ChevronDown
                  className={`w-5 h-5 transition-transform ${traceOpen ? "rotate-180" : ""}`}
                  aria-hidden="true"
                />
              </button>
              {traceOpen && (
                <div className="space-y-2 pt-2">
                  {report.scan_trace.map((step) => (
                    <div
                      key={step.step_index}
                      className="p-3 rounded-md bg-surface-2 border border-border flex items-center justify-between text-13"
                    >
                      <span className="font-mono">
                        #{step.step_index} · {step.tool_name}
                      </span>
                      <span className="font-mono text-12 text-muted">
                        {step.gate_denied ? `BLOCKED (${step.gate_denied})` : step.status}
                      </span>
                    </div>
                  ))}
                </div>
              )}
            </SignalLineCard>
          </section>
        </div>
      </div>

      {/* Evidence Drawer */}
      {drawerEvidence && (
        <div className="fixed inset-0 z-50 flex justify-end no-print">
          <div
            className="fixed inset-0 bg-black/50"
            aria-hidden="true"
            onClick={() => setDrawerEvidence(null)}
          />
          <div
            role="dialog"
            aria-modal="true"
            aria-label="Evidence inspection"
            className="relative w-full max-w-lg bg-surface border-l border-border p-6 h-full overflow-y-auto z-10 space-y-4"
          >
            <div className="flex items-center justify-between pb-3 border-b border-border">
              <div className="font-heading text-16 font-semibold">{drawerEvidence.tool_name}</div>
              <button
                type="button"
                aria-label="Close evidence drawer"
                onClick={() => setDrawerEvidence(null)}
                className="min-w-[36px] min-h-[36px] inline-flex items-center justify-center rounded-md border border-border"
              >
                <X className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
            <div className="text-12 font-mono text-muted break-all">
              SHA-256: {drawerEvidence.sha256_digest}
            </div>
            <p className="text-14">{drawerEvidence.summary}</p>
            <pre className="p-3 rounded-md bg-bg border border-border font-mono text-12 overflow-x-auto">
              {JSON.stringify(drawerEvidence.structured_data, null, 2)}
            </pre>
          </div>
        </div>
      )}
    </AppShell>
  );
}
