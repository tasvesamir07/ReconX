import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import { render, screen, act } from "@testing-library/react";
import { AnimatedStatCard } from "@/components/ui/animated-stat-card";

describe("AnimatedStatCard", () => {
  beforeEach(() => {
    vi.useFakeTimers();
  });

  afterEach(() => {
    vi.useRealTimers();
  });

  it("renders static value immediately when animate is false", () => {
    render(<AnimatedStatCard label="Approved Assets" value={14} animate={false} />);
    expect(screen.getByText("Approved Assets")).toBeInTheDocument();
    expect(screen.getByText("14")).toBeInTheDocument();
  });

  it("renders string values directly", () => {
    render(<AnimatedStatCard label="Posture" value="A+" hint="Verified hygiene" />);
    expect(screen.getByText("A+")).toBeInTheDocument();
    expect(screen.getByText("Verified hygiene")).toBeInTheDocument();
  });

  it("counts up to the target numeric value over duration", () => {
    render(<AnimatedStatCard label="Total Scans" value={50} duration={1000} />);

    act(() => {
      vi.advanceTimersByTime(1200);
    });

    expect(screen.getByText("50")).toBeInTheDocument();
  });
});
