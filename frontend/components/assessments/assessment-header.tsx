"use client";

import { useState, useEffect } from "react";
import { Download, StopCircle, Trash2, Clock, Activity } from "lucide-react";
import { API_BASE_URL } from "@/lib/api-client";
import { Scan as ScanType } from "@/types";
import { formatDateTime } from "@/lib/utils";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { CopyButton } from "@/components/ui/copy-button";

interface AssessmentHeaderProps {
  scan: ScanType;
  budgetSeconds?: number;
  evidenceCount: number;
  isTerminal: boolean;
  canDelete?: boolean;
  onStopClick?: () => void;
  onCancelClick?: () => void;
  onDeleteClick?: () => void;
}

export function AssessmentHeader({
  scan,
  budgetSeconds = scan.budget_seconds_snapshot || 300,
  evidenceCount,
  isTerminal,
  canDelete = true,
  onStopClick,
  onCancelClick,
  onDeleteClick,
}: AssessmentHeaderProps) {
  const handleStop = onStopClick || onCancelClick;

  const [elapsed, setElapsed] = useState<number>(0);

  useEffect(() => {
    if (isTerminal || !scan.created_at) return;
    const startTime = new Date(scan.created_at).getTime();
    const updateElapsed = () => {
      const now = Date.now();
      setElapsed(Math.max(0, Math.floor((now - startTime) / 1000)));
    };
    updateElapsed();
    const timer = setInterval(updateElapsed, 1000);
    return () => clearInterval(timer);
  }, [isTerminal, scan.created_at]);

  const remaining = Math.max(0, budgetSeconds - elapsed);

  return (
    <Card className="p-5 sm:p-6 border border-white/10 bg-surface shadow-sm space-y-4">
      {/* 1. Header Top Controls Row: Status & Scopes on Left, Actions on Right */}
      <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 pb-3 border-b border-white/10">
        <div className="flex flex-wrap items-center gap-2">
          <span
            className={`inline-flex items-center space-x-1.5 px-3 py-1 rounded-full text-xs font-semibold ${
              scan.status === "completed"
                ? "bg-emerald-500/10 text-emerald-300 border border-emerald-500/30"
                : scan.status === "running"
                ? "bg-emerald-500/10 text-emerald-300 border border-emerald-500/30"
                : scan.status === "queued"
                ? "bg-amber-500/10 text-amber-300 border border-amber-500/30"
                : scan.status === "cancelled"
                ? "bg-white/5 text-zinc-300 border border-white/10"
                : "bg-rose-500/10 text-rose-300 border border-rose-500/30"
            }`}
          >
            <span
              className={`w-1.5 h-1.5 rounded-full ${
                scan.status === "completed"
                  ? "bg-emerald-400"
                  : scan.status === "running"
                  ? "bg-emerald-400 animate-pulse"
                  : scan.status === "queued"
                  ? "bg-amber-400 animate-pulse"
                  : "bg-slate-400"
              }`}
            />
            <span className="capitalize">{scan.status}</span>
          </span>

          {!isTerminal && (
            <span className="inline-flex items-center space-x-1.5 px-3 py-1 rounded-full text-xs font-semibold bg-emerald-500/10 text-emerald-300 border border-emerald-500/30 shadow-sm animate-pulse">
              <Activity className="w-[16px] h-[16px] text-emerald-400 animate-spin" />
              <span className="font-mono">
                ⏱️ {elapsed}s elapsed · {remaining}s left ({Math.round(((elapsed) / Math.max(1, budgetSeconds)) * 100)}%)
              </span>
            </span>
          )}

          <Badge variant="outline" className="font-mono text-xs bg-white/5 border-white/10 text-zinc-300 font-semibold px-2.5 py-0.5">
            Preset: {scan.preset} ({budgetSeconds}s)
          </Badge>

          {scan.resolved_ip && (
            <Badge variant="neutral" className="font-mono text-xs bg-white/5 border-white/10 text-zinc-300 font-semibold px-2.5 py-0.5">
              IP: {scan.resolved_ip}
            </Badge>
          )}
        </div>

        {/* Action Controls */}
        <div className="flex items-center space-x-2 shrink-0">
          {scan.status === "completed" && (
            <a
              href={`${API_BASE_URL}/scans/${scan.id}/report/download`}
              target="_blank"
              rel="noopener noreferrer"
              className="inline-flex items-center space-x-2 px-3.5 py-2 rounded-xl bg-[#C6F432] hover:bg-[#B5E327] text-[#0B0B0C] font-semibold text-xs transition shadow-[0_0_15px_rgba(198,244,50,0.25)]"
            >
              <Download className="w-[18px] h-[18px] shrink-0" />
              <span>Download PDF</span>
            </a>
          )}
          {!isTerminal && handleStop && (
            <Button variant="danger" size="sm" onClick={handleStop}>
              <StopCircle className="w-[18px] h-[18px] mr-1.5 shrink-0" />
              <span>Stop Assessment</span>
            </Button>
          )}
          {canDelete && onDeleteClick && (
            <button
              onClick={onDeleteClick}
              className="inline-flex items-center space-x-1.5 px-3 py-2 rounded-xl border border-rose-500/30 bg-rose-500/10 hover:bg-rose-500/20 text-rose-300 font-semibold text-xs transition shadow-sm"
              title="Permanently delete this assessment and all telemetry"
            >
              <Trash2 className="w-[16px] h-[16px]" />
              <span>Delete</span>
            </button>
          )}
        </div>
      </div>

      {/* 2. Target Scope Headline - Full Width with Fluid Typography & Zero Word-Splitting */}
      <div className="flex items-center space-x-3 min-w-0">
        <h1 className="text-lg sm:text-xl md:text-2xl font-bold font-mono text-white tracking-tight break-words select-all">
          {scan.target_url}
        </h1>
        <CopyButton value={scan.target_url} />
      </div>

      {/* 3. Non-Breaking Metadata Chips */}
      <div className="flex flex-wrap items-center gap-2 sm:gap-2.5 text-xs text-zinc-500 pt-0.5">
        <span className="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-lg bg-white/5 border border-white/10 font-medium text-zinc-400 whitespace-nowrap shrink-0">
          <span className="text-zinc-500">Initiated:</span>
          <strong className="text-zinc-200 font-mono font-semibold">{formatDateTime(scan.created_at)}</strong>
        </span>

        {!isTerminal ? (
          <span className="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-lg bg-emerald-500/10 border border-emerald-500/30 font-medium text-emerald-300 whitespace-nowrap shrink-0">
            <Clock className="w-[16px] h-[16px] text-emerald-400 animate-spin" />
            <span className="text-emerald-400">Live Timer:</span>
            <strong className="text-emerald-300 font-mono font-bold">{elapsed}s / {budgetSeconds}s</strong>
          </span>
        ) : (
          <span className="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-lg bg-white/5 border border-white/10 font-medium text-zinc-400 whitespace-nowrap shrink-0">
            <span className="text-zinc-500">Total Duration:</span>
            <strong className="text-zinc-200 font-mono font-semibold">
              {scan.finished_at && scan.created_at ? `${Math.max(1, Math.round((new Date(scan.finished_at).getTime() - new Date(scan.created_at).getTime()) / 1000))}s` : `${budgetSeconds}s budget`}
            </strong>
          </span>
        )}

        <span className="inline-flex items-center space-x-1.5 px-2.5 py-1 rounded-lg bg-white/5 border border-white/10 font-medium text-zinc-400 whitespace-nowrap shrink-0">
          <span className="text-zinc-500">Evidence Records:</span>
          <strong className="text-zinc-200 font-mono font-semibold">{evidenceCount}</strong>
        </span>
      </div>
    </Card>
  );
}
