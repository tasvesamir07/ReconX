import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  Activity,
  ArrowDown,
  Cpu,
  ShieldAlert,
  ShieldBan,
  Terminal,
} from "lucide-react";
import { ApiError, apiRequest, ScanEventPublic, ScanPublic } from "@/api/client";
import { AppShell } from "@/components/layout/AppShell";
import { HoldButton } from "@/components/primitives/Button";
import { SignalLineCard, Skeleton } from "@/components/primitives/SignalLineCard";

type MobileTab = "timeline" | "workers" | "log";

export function LiveScanMonitorPage() {
  const { scanId } = useParams<{ scanId: string }>();
  const [scan, setScan] = useState<ScanPublic | null>(null);
  const [events, setEvents] = useState<ScanEventPublic[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);
  const [mobileTab, setMobileTab] = useState<MobileTab>("timeline");
  const logEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    if (!scanId) return;
    let active = true;
    let es: EventSource | null = null;
    let pollTimer: number | null = null;

    const loadInitial = async () => {
      try {
        const [scanData, initialEvents] = await Promise.all([
          apiRequest<ScanPublic>(`/scans/${scanId}`),
          apiRequest<ScanEventPublic[]>(`/scans/${scanId}/events?since_id=0`),
        ]);
        if (!active) return;
        setScan(scanData);
        setEvents(initialEvents);
        setLoading(false);

        const lastId = initialEvents[initialEvents.length - 1]?.id ?? 0;
        if (typeof EventSource !== "undefined") {
          es = new EventSource(`/api/v1/scans/${scanId}/stream?since_id=${lastId}`, {
            withCredentials: true,
          });
          const onAny = (ev: MessageEvent) => {
            try {
              const parsed = JSON.parse(ev.data) as ScanEventPublic;
              setEvents((prev) =>
                prev.some((p) => p.id === parsed.id) ? prev : [...prev, parsed]
              );
              if (parsed.event_type === "scan.finished") {
                void apiRequest<ScanPublic>(`/scans/${scanId}`).then((s) => setScan(s));
                es?.close();
              }
            } catch {
              // ignore malformed SSE chunk
            }
          };
          [
            "scan.stage",
            "step.started",
            "step.output",
            "step.finished",
            "agent.decision",
            "policy.denied",
            "budget.tick",
            "scan.finished",
          ].forEach((evt) => es?.addEventListener(evt, onAny));

          es.onerror = () => {
            es?.close();
            if (pollTimer === null && active) {
              pollTimer = window.setInterval(async () => {
                const fresh = await apiRequest<ScanEventPublic[]>(
                  `/scans/${scanId}/events?since_id=0`
                );
                if (active) setEvents(fresh);
              }, 2500);
            }
          };
        }
      } catch (err) {
        if (active) {
          setError(err instanceof ApiError ? err.detail : "Unable to load scan telemetry.");
          setLoading(false);
        }
      }
    };

    void loadInitial();
    return () => {
      active = false;
      es?.close();
      if (pollTimer !== null) clearInterval(pollTimer);
    };
  }, [scanId]);

  const derived = useMemo(() => {
    const timeline: Array<{
      id: number;
      kind: "step" | "denied" | "decision";
      title: string;
      detail: string;
      gate?: string;
    }> = [];
    const logs: string[] = [];
    const workers = new Map<string, { tool: string; status: string; summary: string }>();
    let tokensUsed = scan?.tokens_used ?? 0;
    let checksRun = 0;

    for (const ev of events) {
      const p = ev.payload as Record<string, unknown>;
      if (ev.event_type === "budget.tick" && typeof p.tokens_used === "number") {
        tokensUsed = p.tokens_used;
      } else if (ev.event_type === "step.started") {
        checksRun += 1;
        const tool = String(p.tool ?? "worker");
        workers.set(tool, { tool, status: "running", summary: String(p.rationale ?? "") });
        timeline.push({
          id: ev.id,
          kind: "step",
          title: `Started ${tool}`,
          detail: String(p.rationale ?? ""),
        });
      } else if (ev.event_type === "step.finished") {
        const tool = String(p.tool ?? "worker");
        workers.set(tool, { tool, status: "succeeded", summary: String(p.summary ?? "") });
      } else if (ev.event_type === "policy.denied") {
        const tool = String(p.tool ?? "unknown");
        const gate = String(p.gate ?? "policy_denied");
        timeline.push({
          id: ev.id,
          kind: "denied",
          title: `Blocked ${tool}`,
          detail: String(p.reason ?? "Blocked by Policy Controller"),
          gate,
        });
      } else if (ev.event_type === "step.output") {
        logs.push(`[${String(p.tool ?? "worker")}] ${String(p.line ?? "")}`);
      } else if (ev.event_type === "agent.decision") {
        timeline.push({
          id: ev.id,
          kind: "decision",
          title: p.used_fallback ? "Baseline Fallback Plan" : "Agent Dispatch",
          detail: `Planned: ${
            Array.isArray(p.planned_tools) ? p.planned_tools.join(", ") || "complete" : "complete"
          }`,
        });
      }
    }

    const totalBudget = scan?.budget_tokens || 4000;
    const remainingPct = Math.max(
      0,
      Math.min(100, Math.round(((totalBudget - tokensUsed) / totalBudget) * 100))
    );
    const ringColor =
      remainingPct < 5
        ? "var(--rx-sev-critical)"
        : remainingPct < 20
          ? "var(--rx-sev-medium)"
          : "var(--rx-accent)";

    return {
      timeline,
      logs,
      workers: Array.from(workers.values()),
      checksRun,
      remainingPct,
      ringColor,
    };
  }, [events, scan]);

  const handleCancel = async () => {
    if (!scanId) return;
    const updated = await apiRequest<ScanPublic>(`/scans/${scanId}/cancel`, { method: "POST" });
    setScan(updated);
  };

  if (loading) {
    return (
      <AppShell>
        <div className="space-y-4">
          <Skeleton className="h-16 w-full" />
          <Skeleton className="h-96 w-full" />
        </div>
      </AppShell>
    );
  }

  if (error || !scan) {
    return (
      <AppShell>
        <SignalLineCard className="p-6 space-y-3">
          <div className="text-16 font-heading font-semibold text-sev-critical">
            {error || "Scan not found"}
          </div>
          <Link to="/dashboard" className="text-13 text-accent hover:underline">
            Return to Dashboard
          </Link>
        </SignalLineCard>
      </AppShell>
    );
  }

  const isActive = scan.status === "queued" || scan.status === "running";

  return (
    <AppShell>
      <div className="space-y-6 pb-20 lg:pb-0">
        {/* Monitor Header */}
        <SignalLineCard active={isActive} className="p-5 flex flex-wrap items-center justify-between gap-4">
          <div className="space-y-1 min-w-0">
            <div className="flex flex-wrap items-center gap-2">
              <h1 className="font-heading text-20 sm:text-24 font-semibold truncate">
                {scan.target_host}
              </h1>
              <span className="px-2 py-0.5 rounded-pill border border-border bg-surface-2 text-12 font-mono uppercase">
                {scan.level}
              </span>
              <span className="px-2 py-0.5 rounded-pill border border-border bg-surface-2 text-12 font-mono uppercase">
                {scan.mode}
              </span>
              <span className="px-2 py-0.5 rounded-pill border border-accent/40 bg-accent/10 text-accent text-12 font-mono uppercase">
                {scan.status}
              </span>
            </div>
            <div className="text-12 font-mono text-muted truncate">{scan.target_url}</div>
          </div>

          <div className="flex items-center gap-4">
            {/* Budget Ring */}
            <div className="flex items-center gap-2.5" title="Remaining token budget">
              <svg width="44" height="44" viewBox="0 0 44 44" aria-hidden="true">
                <circle
                  cx="22"
                  cy="22"
                  r="18"
                  fill="none"
                  stroke="var(--rx-border)"
                  strokeWidth="4"
                />
                <circle
                  cx="22"
                  cy="22"
                  r="18"
                  fill="none"
                  stroke={derived.ringColor}
                  strokeWidth="4"
                  strokeDasharray={`${(derived.remainingPct / 100) * 113.1} 113.1`}
                  transform="rotate(-90 22 22)"
                />
              </svg>
              <div className="text-12 font-mono tabular-nums">
                <div className="text-text font-medium">{derived.remainingPct}%</div>
                <div className="text-muted">{derived.checksRun} checks</div>
              </div>
            </div>

            {isActive && (
              <div className="hidden lg:block">
                <HoldButton
                  label="Hold to Cancel"
                  holdingLabel="Cancelling…"
                  onConfirm={() => void handleCancel()}
                />
              </div>
            )}
          </div>
        </SignalLineCard>

        {/* Mobile Tabs */}
        <div role="tablist" aria-label="Monitor sections" className="grid grid-cols-3 gap-2 lg:hidden">
          {(["timeline", "workers", "log"] as const).map((tab) => (
            <button
              key={tab}
              type="button"
              role="tab"
              aria-selected={mobileTab === tab}
              onClick={() => setMobileTab(tab)}
              className={`min-h-[40px] rounded-md border text-13 font-medium capitalize ${
                mobileTab === tab
                  ? "bg-surface-2 border-accent text-accent"
                  : "bg-surface border-border text-muted"
              }`}
            >
              {tab}
            </button>
          ))}
        </div>

        {/* Split Monitor Grid */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          {/* Left: Radar + Agent Decision Timeline */}
          <div
            className={`lg:col-span-5 space-y-6 ${
              mobileTab === "timeline" ? "block" : "hidden lg:block"
            }`}
          >
            <SignalLineCard className="p-6 flex flex-col items-center justify-center">
              <div className="text-12 font-mono uppercase tracking-wider text-muted self-start mb-2">
                Scope Radar
              </div>
              <svg
                width="200"
                height="200"
                viewBox="0 0 200 200"
                role="img"
                aria-label="Target assessment radar"
              >
                <circle cx="100" cy="100" r="88" fill="none" stroke="var(--rx-border)" />
                <circle cx="100" cy="100" r="58" fill="none" stroke="var(--rx-border)" />
                <circle cx="100" cy="100" r="28" fill="none" stroke="var(--rx-border)" />
                {isActive && (
                  <g className="rx-radar-sweep">
                    <line
                      x1="100"
                      y1="100"
                      x2="100"
                      y2="12"
                      stroke="var(--rx-accent)"
                      strokeWidth="2"
                    />
                  </g>
                )}
                <circle cx="100" cy="100" r="5" fill="var(--rx-accent)" />
              </svg>
            </SignalLineCard>

            <SignalLineCard className="p-5 space-y-3">
              <div className="text-14 font-heading font-semibold flex items-center gap-2">
                <Activity className="w-4 h-4 text-accent" aria-hidden="true" />
                <span>Agent Decision Timeline</span>
              </div>
              {derived.timeline.length === 0 ? (
                <p className="text-13 text-muted">Waiting for VM poller to claim job…</p>
              ) : (
                <div className="space-y-2.5 max-h-80 overflow-y-auto pr-1">
                  {derived.timeline.map((item) => (
                    <div
                      key={item.id}
                      className={`p-3 rounded-md border text-13 space-y-1 ${
                        item.kind === "denied"
                          ? "border-sev-critical/50 bg-sev-critical/10"
                          : "border-border bg-surface-2"
                      }`}
                    >
                      <div className="flex items-center justify-between gap-2 font-medium">
                        <span className="inline-flex items-center gap-1.5">
                          {item.kind === "denied" && (
                            <ShieldBan className="w-4 h-4 text-sev-critical" aria-hidden="true" />
                          )}
                          <span>{item.title}</span>
                        </span>
                        {item.gate && (
                          <span className="text-12 font-mono text-sev-critical">{item.gate}</span>
                        )}
                      </div>
                      <p className="text-12 text-muted">{item.detail}</p>
                    </div>
                  ))}
                </div>
              )}
            </SignalLineCard>
          </div>

          {/* Right: Worker Lanes + Redacted Monospace Log */}
          <div className="lg:col-span-7 space-y-6">
            <SignalLineCard
              className={`p-5 space-y-3 ${
                mobileTab === "workers" ? "block" : "hidden lg:block"
              }`}
            >
              <div className="text-14 font-heading font-semibold flex items-center gap-2">
                <Cpu className="w-4 h-4 text-accent" aria-hidden="true" />
                <span>Worker Lanes</span>
              </div>
              {derived.workers.length === 0 ? (
                <p className="text-13 text-muted">Workers idle. Container lanes activate on claim.</p>
              ) : (
                <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                  {derived.workers.map((w) => (
                    <div
                      key={w.tool}
                      className="p-3 rounded-md bg-surface-2 border border-border space-y-2"
                    >
                      <div className="flex items-center justify-between">
                        <span className="font-mono text-13 font-medium">{w.tool}</span>
                        <span className="text-12 font-mono text-accent">{w.status}</span>
                      </div>
                      <div className="h-1.5 w-full bg-border rounded-pill overflow-hidden">
                        <div
                          className="h-full bg-accent"
                          style={{ width: w.status === "succeeded" ? "100%" : "60%" }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </SignalLineCard>

            <SignalLineCard
              className={`p-5 space-y-3 ${mobileTab === "log" ? "block" : "hidden lg:block"}`}
            >
              <div className="flex items-center justify-between">
                <div className="text-14 font-heading font-semibold flex items-center gap-2">
                  <Terminal className="w-4 h-4 text-accent" aria-hidden="true" />
                  <span>Redacted Output Stream</span>
                </div>
                <button
                  type="button"
                  onClick={() => logEndRef.current?.scrollIntoView({ behavior: "smooth" })}
                  className="text-12 font-mono text-accent inline-flex items-center gap-1 hover:underline"
                >
                  <ArrowDown className="w-3.5 h-3.5" aria-hidden="true" />
                  <span>Jump to latest</span>
                </button>
              </div>
              <div
                tabIndex={0}
                aria-label="Redacted scan output log"
                className="h-72 overflow-y-auto rounded-md bg-bg border border-border p-3 font-mono text-12 space-y-1"
              >
                {derived.logs.length === 0 ? (
                  <div className="text-muted">No redacted output lines emitted yet.</div>
                ) : (
                  derived.logs.map((line, i) => (
                    <div key={i} className="break-all text-text">
                      {line}
                    </div>
                  ))
                )}
                <div ref={logEndRef} />
              </div>
            </SignalLineCard>
          </div>
        </div>

        {/* Sticky Mobile Cancel Bar */}
        {isActive && (
          <div className="fixed bottom-0 inset-x-0 z-30 lg:hidden bg-surface/95 backdrop-blur border-t border-border p-3 flex items-center justify-between gap-3">
            <span className="text-12 font-mono text-muted flex items-center gap-1.5">
              <ShieldAlert className="w-4 h-4 text-accent" aria-hidden="true" />
              {derived.remainingPct}% budget left
            </span>
            <HoldButton
              label="Hold to Cancel"
              holdingLabel="Cancelling…"
              onConfirm={() => void handleCancel()}
            />
          </div>
        )}
      </div>
    </AppShell>
  );
}
