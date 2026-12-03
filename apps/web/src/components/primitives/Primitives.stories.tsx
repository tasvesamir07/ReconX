import type { Meta, StoryObj } from "@storybook/react";
import { Button, HoldButton } from "./Button";
import { SeverityBadge } from "./SeverityBadge";
import { SignalLineCard, Skeleton } from "./SignalLineCard";

const meta: Meta<typeof Button> = {
  title: "ReconX/Primitives",
  component: Button,
};

export default meta;
type Story = StoryObj<typeof Button>;

export const Buttons: Story = {
  render: () => (
    <div className="flex flex-wrap items-center gap-3 p-6 bg-bg text-text rounded-lg">
      <Button variant="primary">Launch Assessment</Button>
      <Button variant="secondary">View Evidence</Button>
      <Button variant="primary" loading>
        Submitting
      </Button>
      <Button variant="primary" success>
        Saved
      </Button>
      <HoldButton label="Cancel Scan" onConfirm={() => undefined} />
    </div>
  ),
};

export const Severities: Story = {
  render: () => (
    <div className="flex flex-wrap gap-2 p-6 bg-surface rounded-lg border border-border">
      <SeverityBadge severity="critical" />
      <SeverityBadge severity="high" />
      <SeverityBadge severity="medium" />
      <SeverityBadge severity="low" />
      <SeverityBadge severity="info" />
      <SeverityBadge severity="uncertain" />
    </div>
  ),
};

export const SignalCardAndSkeleton: Story = {
  render: () => (
    <SignalLineCard active className="w-80 p-4 space-y-3">
      <div className="text-14 font-heading font-semibold text-text">
        Active Telemetry Channel
      </div>
      <Skeleton className="h-3 w-3/4" />
      <Skeleton className="h-3 w-1/2" />
    </SignalLineCard>
  ),
};
