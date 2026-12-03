import React from "react";

export interface SignalLineCardProps extends React.HTMLAttributes<HTMLDivElement> {
  active?: boolean;
  children: React.ReactNode;
}

/** Instrument surface card with signature 2px animated accent signal line. */
export function SignalLineCard({
  active = false,
  className = "",
  children,
  ...rest
}: SignalLineCardProps) {
  return (
    <div
      className={`rounded-lg border border-border bg-surface rx-card-elevated overflow-hidden transition-[border-color,transform,box-shadow] duration-240 ease-rx-out ${className}`}
      {...rest}
    >
      <div className="rx-signal-line" data-active={active ? "true" : "false"} aria-hidden="true" />
      {children}
    </div>
  );
}

export function Skeleton({ className = "h-4 w-full" }: { className?: string }) {
  return <div className={`rx-skeleton rounded-sm ${className}`} aria-hidden="true" />;
}
