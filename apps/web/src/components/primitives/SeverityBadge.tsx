import React from "react";
import {
  AlertOctagon,
  AlertTriangle,
  HelpCircle,
  Info,
  ShieldAlert,
  ShieldCheck,
} from "lucide-react";

export type Severity = "critical" | "high" | "medium" | "low" | "info" | "uncertain";

const CONFIG: Record<
  Severity,
  { label: string; colorClass: string; Icon: React.ComponentType<{ className?: string }> }
> = {
  critical: {
    label: "Critical",
    colorClass: "text-sev-critical border-sev-critical/40 bg-sev-critical/10",
    Icon: AlertOctagon,
  },
  high: {
    label: "High",
    colorClass: "text-sev-high border-sev-high/40 bg-sev-high/10",
    Icon: ShieldAlert,
  },
  medium: {
    label: "Medium",
    colorClass: "text-sev-medium border-sev-medium/40 bg-sev-medium/10",
    Icon: AlertTriangle,
  },
  low: {
    label: "Low",
    colorClass: "text-sev-low border-sev-low/40 bg-sev-low/10",
    Icon: ShieldCheck,
  },
  info: {
    label: "Info",
    colorClass: "text-sev-info border-sev-info/40 bg-sev-info/10",
    Icon: Info,
  },
  uncertain: {
    label: "Uncertain",
    colorClass: "text-sev-uncertain border-sev-uncertain/40 bg-sev-uncertain/10",
    Icon: HelpCircle,
  },
};

/** Severity is never color alone: always icon + label. */
export function SeverityBadge({
  severity,
  className = "",
}: {
  severity: Severity;
  className?: string;
}) {
  const { label, colorClass, Icon } = CONFIG[severity];
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-0.5 rounded-pill border text-12 font-medium ${colorClass} ${className}`}
    >
      <Icon className="w-3.5 h-3.5 shrink-0" aria-hidden="true" />
      <span>{label}</span>
    </span>
  );
}
