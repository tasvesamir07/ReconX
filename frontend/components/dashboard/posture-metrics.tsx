"use client";

import { Activity, CheckCircle2, ShieldCheck, Hourglass } from "lucide-react";
import { AnimatedStatCard } from "@/components/ui/animated-stat-card";

export interface PostureMetricsProps {
  activeScans: number;
  completedScans: number;
  approvedAssetsCount: number;
  pendingScopesCount?: number;
  pendingAuthzCount?: number;
}

export function PostureMetrics({
  activeScans,
  completedScans,
  approvedAssetsCount,
  pendingScopesCount,
  pendingAuthzCount,
}: PostureMetricsProps) {
  const pending = pendingScopesCount ?? pendingAuthzCount ?? 0;
  const displayActive = activeScans ?? 0;
  const displayCompleted = completedScans ?? 0;
  const displayAssets = approvedAssetsCount ?? 0;
  const displayPending = pending ?? 0;

  return (
    <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-5">
      <AnimatedStatCard
        label="Active Assessments"
        value={displayActive}
        icon={Activity}
        tone="accent"
        badge={
          displayActive > 0 ? (
            <span className="inline-flex items-center space-x-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-[#C6F432]/10 text-[#C6F432] border border-[#C6F432]/30 whitespace-nowrap shrink-0">
              <span className="w-2 h-2 rounded-full bg-[#C6F432] animate-pulse" />
              <span>LIVE</span>
            </span>
          ) : (
            <span className="text-xs text-zinc-500 font-medium font-mono">Idle</span>
          )
        }
      />

      <AnimatedStatCard
        label="Completed Scans"
        value={displayCompleted}
        icon={CheckCircle2}
        tone="success"
        hint="Historical assessments"
      />

      <AnimatedStatCard
        label="Approved Assets"
        value={displayAssets}
        icon={ShieldCheck}
        tone="neutral"
        hint="Active LOA scopes"
      />

      <AnimatedStatCard
        label="Pending Scopes"
        value={displayPending}
        icon={Hourglass}
        tone="warning"
        badge={
          <span className="inline-flex items-center px-3 py-1 rounded-full text-xs font-semibold bg-amber-500/10 text-amber-400 border border-amber-500/30 whitespace-nowrap shrink-0">
            Awaiting review
          </span>
        }
      />
    </div>
  );
}
