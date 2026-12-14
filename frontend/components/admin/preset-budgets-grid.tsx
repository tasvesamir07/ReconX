"use client";

import { useEffect, useState } from "react";
import { Card } from "@/components/ui/card";
import { apiRequest } from "@/lib/api-client";
import { useToast } from "@/components/ui/toast";

interface PresetPolicy {
  budget_seconds: number;
  max_concurrency: number;
}

interface PresetBudgetsGridProps {
  policies: any;
  onSaved?: () => void | Promise<void>;
}

export function PresetBudgetsGrid({ policies, onSaved }: PresetBudgetsGridProps) {
  const { toast } = useToast();
  const [draft, setDraft] = useState<Record<string, PresetPolicy>>({});
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (policies?.presets) {
      setDraft(JSON.parse(JSON.stringify(policies.presets)));
    }
  }, [policies]);

  if (!policies || !policies.presets) return null;

  const update = (name: string, field: keyof PresetPolicy, value: number) => {
    setDraft((current) => ({
      ...current,
      [name]: { ...current[name], [field]: value },
    }));
  };

  const dirty = Object.entries(draft).some(([name, value]) => {
    const original = policies.presets[name];
    return (
      !original ||
      original.budget_seconds !== value.budget_seconds ||
      original.max_concurrency !== value.max_concurrency
    );
  });

  const handleSave = async () => {
    setSaving(true);
    try {
      await apiRequest("/admin/policies", {
        method: "PUT",
        body: JSON.stringify({ presets: draft }),
      });
      toast({
        title: "Policy Updated",
        description: "Runtime preset budgets applied. Changes reset on API restart.",
        variant: "success",
      });
      await onSaved?.();
    } catch (err: any) {
      toast({
        title: "Policy Update Failed",
        description: err?.message || "Could not apply preset budgets.",
        variant: "error",
      });
    } finally {
      setSaving(false);
    }
  };

  return (
    <Card className="p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h3 className="font-semibold text-ink text-base">Hard Scan Presets Configuration</h3>
        <button
          type="button"
          onClick={handleSave}
          disabled={!dirty || saving}
          className="h-9 px-4 rounded-lg bg-[#C6F432] text-[#0B0B0C] text-xs font-bold hover:bg-[#d4ff45] disabled:opacity-40 disabled:cursor-not-allowed transition-colors"
        >
          {saving ? "Applying…" : "Apply Changes"}
        </button>
      </div>
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        {Object.entries(policies.presets).map(([key]: any) => {
          const value = draft[key] ?? policies.presets[key];
          return (
            <div key={key} className="p-4 rounded-lg bg-canvas border border-line space-y-3">
              <div className="font-bold text-ink capitalize text-sm">{key} Preset</div>
              <label className="block text-xs text-muted">
                Budget (seconds)
                <input
                  type="number"
                  min={30}
                  max={3600}
                  value={value.budget_seconds}
                  onChange={(event) => update(key, "budget_seconds", Number(event.target.value))}
                  className="mt-1 w-full h-9 px-3 rounded-lg border border-line bg-surface text-ink font-mono text-sm focus:outline-none focus:border-[#C6F432]/60"
                />
              </label>
              <label className="block text-xs text-muted">
                Max concurrency
                <input
                  type="number"
                  min={1}
                  max={10}
                  value={value.max_concurrency}
                  onChange={(event) => update(key, "max_concurrency", Number(event.target.value))}
                  className="mt-1 w-full h-9 px-3 rounded-lg border border-line bg-surface text-ink font-mono text-sm focus:outline-none focus:border-[#C6F432]/60"
                />
              </label>
            </div>
          );
        })}
      </div>
      <p className="text-[11px] text-muted">
        Runtime overrides are validated, audit-logged and reset to compiled defaults when the API
        restarts.
      </p>
    </Card>
  );
}
