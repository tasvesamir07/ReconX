import { describe, it, expect } from "vitest";
import { render, screen } from "@testing-library/react";
import { SeverityStrip } from "@/components/assessments/severity-strip";
import type { Finding } from "@/types";

function makeFinding(overrides: Partial<Finding>): Finding {
  return {
    id: "f-1",
    scan_id: "s-1",
    finding_key: "test.finding",
    title: "Test Finding",
    category: "headers",
    severity: "medium",
    confidence: "confirmed",
    affected_asset: "https://example.com",
    evidence_ids: [],
    description: "desc",
    impact: "Moderate exposure",
    remediation: "fix",
    status: "open",
    created_at: new Date().toISOString(),
    ...overrides,
  };
}

describe("SeverityStrip", () => {
  it("counts vulnerabilities separately from inventory and highlights KEV findings", () => {
    const findings: Finding[] = [
      makeFinding({ id: "1", severity: "critical", is_kev: true }),
      makeFinding({ id: "2", severity: "high" }),
      makeFinding({ id: "3", severity: "informational", finding_class: "inventory" }),
    ];

    render(<SeverityStrip findings={findings} />);

    expect(screen.getByText("2")).toBeInTheDocument();
    expect(screen.getByText("1 known exploited")).toBeInTheDocument();
    expect(screen.getByText("+ 1 inventory")).toBeInTheDocument();
    expect(screen.getByText("1 Critical")).toBeInTheDocument();
    expect(screen.getByText("1 High")).toBeInTheDocument();
  });

  it("renders zero-findings bar when no risks exist", () => {
    render(<SeverityStrip findings={[]} />);
    expect(screen.getByTitle("Zero findings reported")).toBeInTheDocument();
  });
});
