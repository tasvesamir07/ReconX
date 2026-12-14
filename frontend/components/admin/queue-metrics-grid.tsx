"use client";

import { Activity, Clock, Layers, ShieldAlert } from "lucide-react";
import { StatCard } from "@/components/ui/stat-card";
import { Card } from "@/components/ui/card";

export interface QueueMetrics {
  status: string;
  jobs: {
    queued: number;
    running: number;
    completed: number;
    failed: number;
    cancelled: number;
    total: number;
  };
  oldest_queued_seconds: number | null;
  stale_leases: number;
  execution_mode: string;
  worker_concurrency_limit: number;
  lease_seconds: number;
  heartbeat_seconds: number;
  poll_interval_seconds: number;
}

interface QueueMetricsGridProps {
  queue: QueueMetrics | null;
}

export function QueueMetricsGrid({ queue }: QueueMetricsGridProps) {
  if (!queue) return null;

  const oldest =
    queue.oldest_queued_seconds === null
      ? "—"
      : queue.oldest_queued_seconds >= 60
        ? `${Math.floor(queue.oldest_queued_seconds / 60)}m ${Math.round(queue.oldest_queued_seconds % 60)}s`
        : `${Math.round(queue.oldest_queued_seconds)}s`;

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-5">
        <StatCard
          label="Queued Jobs"
          value={String(queue.jobs.queued)}
          hint={`Oldest wait: ${oldest}`}
          icon={Clock}
          tone={queue.jobs.queued > 0 ? "warning" : "success"}
        />
        <StatCard
          label="Running Jobs"
          value={String(queue.jobs.running)}
          hint={`Mode: ${queue.execution_mode}`}
          icon={Activity}
          tone="info"
        />
        <StatCard
          label="Completed / Failed"
          value={`${queue.jobs.completed} / ${queue.jobs.failed}`}
          hint={`${queue.jobs.cancelled} cancelled · ${queue.jobs.total} total`}
          icon={Layers}
          tone={queue.jobs.failed > 0 ? "warning" : "success"}
        />
        <StatCard
          label="Stale Leases"
          value={String(queue.stale_leases)}
          hint={`Lease ${queue.lease_seconds}s · heartbeat ${queue.heartbeat_seconds}s`}
          icon={ShieldAlert}
          tone={queue.stale_leases > 0 ? "danger" : "success"}
        />
      </div>

      <Card className="p-4 border-line bg-canvas/60">
        <p className="text-[11px] text-muted leading-relaxed">
          Durable PostgreSQL job queue: <span className="font-mono text-ink">{queue.execution_mode}</span>{" "}
          execution · concurrency limit{" "}
          <span className="font-mono text-ink">{queue.worker_concurrency_limit}</span> · poll interval{" "}
          <span className="font-mono text-ink">{queue.poll_interval_seconds}s</span>. Healthy
          workers renew a lease every heartbeat; jobs with expired leases are reclaimed
          automatically.
        </p>
      </Card>
    </div>
  );
}
