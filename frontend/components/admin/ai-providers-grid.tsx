"use client";

import { Cpu, KeyRound } from "lucide-react";
import { Card } from "@/components/ui/card";

interface ProviderStatus {
  configured: boolean;
  model: string;
  key_preview: string;
  pool_size: number;
}

export interface AIProviderStatus {
  primary_provider: string;
  fallback_provider: string;
  planner: {
    request_timeout_seconds: number;
    max_retries: number;
  };
  providers: Record<string, ProviderStatus>;
}

interface AIProvidersGridProps {
  status: AIProviderStatus | null;
}

export function AIProvidersGrid({ status }: AIProvidersGridProps) {
  if (!status) return null;

  const providers = Object.entries(status.providers ?? {});

  return (
    <Card className="p-6 space-y-4">
      <div className="flex items-center space-x-2">
        <Cpu className="w-4 h-4 text-[#C6F432]" aria-hidden="true" />
        <h3 className="font-semibold text-ink text-base">AI Planner Providers</h3>
      </div>
      <p className="text-xs text-muted leading-relaxed">
        Primary <span className="font-mono text-ink">{status.primary_provider}</span> with
        deterministic fallback to{" "}
        <span className="font-mono text-ink">{status.fallback_provider}</span> · timeout{" "}
        {status.planner.request_timeout_seconds}s · retries {status.planner.max_retries}. Keys
        are masked and never returned in full.
      </p>

      <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
        {providers.map(([name, provider]) => (
          <div key={name} className="p-4 rounded-lg bg-canvas border border-line space-y-1.5">
            <div className="flex items-center justify-between">
              <span className="font-bold text-ink capitalize text-sm">{name}</span>
              <span
                className={`text-[10px] font-semibold uppercase tracking-wider px-2 py-0.5 rounded-full border ${
                  provider.configured
                    ? "text-emerald-400 bg-emerald-500/10 border-emerald-500/30"
                    : "text-amber-400 bg-amber-500/10 border-amber-500/30"
                }`}
              >
                {provider.configured ? "configured" : "unconfigured"}
              </span>
            </div>
            <div className="text-xs text-muted">
              Model: <span className="font-mono text-ink">{provider.model}</span>
            </div>
            <div className="text-xs text-muted flex items-center gap-1.5">
              <KeyRound className="w-[16px] h-[16px]" aria-hidden="true" />
              {provider.configured ? (
                <span className="font-mono text-ink">
                  {provider.key_preview || "configured"} · {provider.pool_size} key
                  {provider.pool_size === 1 ? "" : "s"}
                </span>
              ) : (
                <span>No API key in this environment</span>
              )}
            </div>
          </div>
        ))}
      </div>
    </Card>
  );
}
