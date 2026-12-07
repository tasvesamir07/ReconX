"use client";

import type { LucideIcon } from "lucide-react";
import type { ReactNode } from "react";
import { useEffect, useState } from "react";
import { PremiumCard } from "@/components/ui/premium-card";
import { cn } from "@/lib/utils";

type StatTone = "accent" | "success" | "warning" | "danger" | "info" | "neutral";

const toneClasses: Record<StatTone, string> = {
  accent: "bg-[#C6F432]/10 text-[#C6F432] border border-[#C6F432]/30",
  success: "bg-emerald-500/10 text-emerald-400 border border-emerald-500/30",
  warning: "bg-amber-500/10 text-amber-400 border border-amber-500/30",
  danger: "bg-red-500/10 text-red-400 border border-red-500/30",
  info: "bg-sky-500/10 text-sky-400 border border-sky-500/30",
  neutral: "bg-white/5 text-zinc-300 border border-white/10",
};

interface AnimatedStatCardProps {
  label: string;
  value: number | string;
  hint?: string;
  icon?: LucideIcon;
  tone?: StatTone;
  badge?: ReactNode;
  className?: string;
  animate?: boolean;
  duration?: number;
}

export function AnimatedStatCard({
  label,
  value,
  hint,
  icon: Icon,
  tone = "neutral",
  badge,
  className,
  animate = true,
  duration = 1200,
}: AnimatedStatCardProps) {
  const [displayValue, setDisplayValue] = useState<number | string>(animate ? 0 : value);

  useEffect(() => {
    if (!animate || typeof value !== "number") {
      setDisplayValue(value);
      return;
    }

    const startTime = performance.now();
    const startValue = 0;

    const animateValue = (now: number) => {
      const elapsed = now - startTime;
      const progress = Math.min(elapsed / duration, 1);
      const ease = 1 - Math.pow(1 - progress, 3); // ease-out cubic
      const current = startValue + (value - startValue) * ease;
      setDisplayValue(Math.round(current));
      if (progress < 1) {
        requestAnimationFrame(animateValue);
      }
    };

    requestAnimationFrame(animateValue);
  }, [value, animate, duration]);

  return (
    <PremiumCard variant="interactive" className={cn("lift p-5 border border-line bg-surface", className)}>
      <div className="flex items-center justify-between gap-3">
        <p className="text-sm font-semibold text-muted whitespace-nowrap truncate">
          {label}
        </p>
        {Icon ? (
          <span className={cn("flex h-[40px] w-[40px] shrink-0 items-center justify-center rounded-xl", toneClasses[tone])}>
            <Icon className="h-[20px] w-[20px]" aria-hidden="true" />
          </span>
        ) : null}
      </div>
      <div className="mt-4 flex items-center justify-between gap-2">
        <p className="text-2xl sm:text-3xl font-semibold tabular-nums tracking-tight text-ink font-mono">
          {displayValue}
        </p>
        {badge}
      </div>
      {hint ? <p className="mt-1 text-xs leading-relaxed text-muted">{hint}</p> : null}
    </PremiumCard>
  );
}